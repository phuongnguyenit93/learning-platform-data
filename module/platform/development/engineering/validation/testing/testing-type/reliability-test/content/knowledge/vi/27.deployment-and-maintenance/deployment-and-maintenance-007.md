# Rollback ứng dụng khi dữ liệu đã thay đổi

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), rollback ứng dụng sau một lần triển khai lỗi có vẻ đơn giản khi chỉ cần đưa binary hoặc container image về phiên bản trước. Tuy nhiên, trong thời gian phiên bản mới hoạt động, ứng dụng có thể đã thay đổi schema, ghi dữ liệu theo định dạng mới, phát event mới, cập nhật index hoặc thực hiện side effect với hệ thống ngoài. Khi đó, phiên bản cũ có thể không đọc được dữ liệu mới, diễn giải sai trạng thái hoặc ghi đè thông tin đã được tạo hợp lệ.

Bài học này hướng dẫn cách thiết kế và kiểm thử rollback ứng dụng khi dữ liệu đã thay đổi. Trọng tâm là phân biệt rollback code với rollback dữ liệu, xác định khả năng tương thích giữa các phiên bản ứng dụng và schema, quản lý migration thuận/nghịch, chọn thời điểm dừng ghi, bảo toàn dữ liệu mới, xử lý event và side effect, rồi xác minh hệ thống sau khi chuyển về phiên bản trước. Mục tiêu là khôi phục khả năng phục vụ mà không làm mất dữ liệu hợp lệ, tạo trạng thái không nhất quán hoặc khiến hai phiên bản ghi theo những quy tắc khác nhau.

Sau bài học, bạn có thể:

- Giải thích vì sao rollback ứng dụng không đồng nghĩa với rollback database.
- Đánh giá khả năng tương thích giữa phiên bản code, schema, dữ liệu và event.
- Thiết kế migration theo hướng expand-contract để giữ khả năng chạy nhiều phiên bản.
- Phân biệt rollback an toàn, rollback cần chuyển đổi dữ liệu và forward-fix.
- Xác định điều kiện cần dừng write, drain request hoặc pause consumer trước rollback.
- Lập kế hoạch bảo vệ dữ liệu được tạo trong thời gian phiên bản mới hoạt động.
- Kiểm thử rollback với migration, event, cache, index và side effect.
- Xác minh tính toàn vẹn, idempotency, SLI/SLO và thời gian phục hồi sau rollback.

## 1. Vì sao rollback phức tạp khi dữ liệu đã thay đổi?

Một bản phát hành thường thay đổi nhiều hơn mã nguồn. Phiên bản mới có thể:

- thêm, đổi tên, đổi kiểu hoặc xóa cột database;
- thay đổi constraint, index hoặc quan hệ giữa bảng;
- ghi dữ liệu theo format mới;
- thay đổi ý nghĩa của trạng thái nghiệp vụ;
- phát event có schema mới;
- tạo file hoặc object với cấu trúc mới;
- thay đổi key hoặc value trong cache;
- cập nhật search index hoặc read model;
- gửi lệnh đến hệ thống ngoài;
- chạy background job hoặc scheduler tạo side effect.

Nếu triển khai phiên bản mới rồi phát hiện lỗi, đưa binary về phiên bản cũ chỉ giải quyết một phần vấn đề. Phiên bản cũ có thể khởi động nhưng không hiểu schema mới. Nó có thể bỏ qua trường mới, ghi giá trị mặc định làm mất ý nghĩa dữ liệu, hoặc lỗi khi truy vấn một cột đã bị đổi tên.

Ví dụ, phiên bản V1 lưu trạng thái đơn hàng bằng PENDING và CONFIRMED. Phiên bản V2 mở rộng thành PENDING, CONFIRMED, PARTIALLY_FULFILLED và CANCEL_REQUESTED. Nếu V2 đã ghi các trạng thái mới, V1 có thể không hiểu chúng. Nếu V1 coi mọi giá trị không biết là PENDING, nó có thể kích hoạt xử lý sai. Nếu V1 từ chối dữ liệu mới, API có thể ngừng phục vụ.

Một ví dụ khác: V2 tách customer_name thành first_name và last_name, rồi ngừng ghi cột cũ. Khi rollback V1, code cũ cần customer_name nhưng cột đó có thể không còn được cập nhật. Đưa code cũ trở lại không tự khôi phục dữ liệu đã mất hoặc tái tạo giá trị theo cách đúng.

Vì vậy, rollback cần trả lời ba câu hỏi:

1. Phiên bản ứng dụng trước có thể chạy với schema và dữ liệu hiện tại không?
2. Dữ liệu được tạo bởi phiên bản mới có được giữ và diễn giải đúng không?
3. Các side effect đã xảy ra trong thời gian triển khai có thể được đối soát hoặc tiếp tục xử lý an toàn không?

## 2. Phân biệt rollback code, schema và dữ liệu

Không dùng từ rollback cho mọi hành động phục hồi. Mỗi lớp có phạm vi và rủi ro riêng.

| Loại thao tác | Nội dung | Rủi ro chính |
|---|---|---|
| Application rollback | Đưa binary, container image hoặc artifact về phiên bản trước | Code cũ không tương thích với schema hoặc dữ liệu hiện tại |
| Configuration rollback | Khôi phục config, feature flag hoặc routing | Cấu hình cũ không phù hợp với dữ liệu đã tạo bởi code mới |
| Schema rollback | Thay đổi cấu trúc database về dạng cũ | Có thể mất cột, constraint hoặc dữ liệu mới |
| Data rollback | Khôi phục snapshot hoặc đưa dữ liệu về một recovery point cũ | Mất giao dịch hợp lệ phát sinh sau snapshot |
| Event rollback/replay | Điều chỉnh offset, phát lại hoặc bù trừ event | Side effect trùng hoặc bỏ sót |
| External compensation | Hoàn tác hoặc điều chỉnh thao tác ở hệ thống ngoài | Không phải side effect nào cũng có thể đảo ngược |

Application rollback thường là lựa chọn ít phá hủy dữ liệu nhất nếu phiên bản cũ tương thích với schema hiện tại. Schema rollback hoặc data restore cần đánh giá riêng vì có thể loại bỏ thông tin đã được người dùng tạo sau phát hành.

### 2.1 Khi nào chỉ cần rollback ứng dụng?

Có thể chỉ rollback code khi:

- schema mới vẫn tương thích ngược với phiên bản cũ;
- các cột và bảng mà phiên bản cũ cần vẫn tồn tại;
- dữ liệu mới không chứa giá trị khiến code cũ diễn giải sai;
- event và object được tạo trong thời gian V2 vẫn có thể được V1 đọc hoặc được xử lý độc lập;
- config và feature flag có thể đưa về trạng thái tương thích;
- background job không để lại side effect chưa được đối soát.

Đây là mục tiêu nên hướng đến trong thiết kế phát hành: cho phép quay về phiên bản trước mà không phải khôi phục database.

### 2.2 Khi nào rollback code không đủ?

Cần kế hoạch chuyển đổi hoặc phục hồi dữ liệu khi:

- V2 đã xóa hoặc ghi đè thông tin V1 cần;
- dữ liệu được mã hóa hoặc serialize bằng format V1 không đọc được;
- trạng thái nghiệp vụ mới không có ánh xạ an toàn về trạng thái cũ;
- V2 đã thực hiện giao dịch bên ngoài;
- event mới không tương thích với consumer cũ;
- migration đã thay đổi semantics của dữ liệu;
- code cũ có thể ghi đè dữ liệu mới khi tiếp tục hoạt động.

Trong các trường hợp này, có thể cần compatibility layer, data backfill, dual-read, forward-fix, compensation hoặc một kế hoạch restore riêng. Không nên chạy migration ngược một cách tự động chỉ vì deployment đã rollback.

## 3. Ma trận tương thích giữa ứng dụng và dữ liệu

Trước phát hành, cần biết các phiên bản có thể chạy với các schema version nào và cách chúng đọc/ghi dữ liệu.

Một ma trận tham khảo:

| Ứng dụng | Schema V1 | Schema V2 mở rộng | Schema V3 đã contract |
|---|---|---|---|
| App V1 | Hỗ trợ | Chỉ hỗ trợ nếu thay đổi tương thích ngược | Không hỗ trợ nếu cột/format cũ đã bị xóa |
| App V2 | Có thể hỗ trợ nếu code tương thích | Hỗ trợ | Có thể cần code đã nâng cấp |
| App V3 | Không nhất thiết hỗ trợ | Hỗ trợ | Hỗ trợ |

Ma trận thực tế phải dựa trên migration và hành vi code. Không suy ra khả năng tương thích chỉ từ việc ứng dụng khởi động thành công.

### 3.1 Các dạng tương thích

- **Backward compatible schema:** schema mới vẫn đáp ứng truy vấn và ghi của code cũ.
- **Forward compatible reader:** reader cũ có thể bỏ qua trường mới hoặc giá trị chưa biết theo quy tắc an toàn.
- **Backward compatible data format:** dữ liệu được ghi bởi phiên bản mới vẫn có thể được phiên bản cũ đọc.
- **Event compatibility:** producer mới phát event mà consumer cũ vẫn hiểu hoặc có thể bỏ qua trường mở rộng.
- **Configuration compatibility:** phiên bản cũ có thể khởi động với config hiện tại hoặc config đã được chuyển đổi.
- **Operational compatibility:** job, cache, index và background worker không tạo trạng thái mà phiên bản cũ không thể xử lý.

### 3.2 Compatibility contract

Với mỗi thay đổi, ghi:

- phiên bản đầu tiên tạo dữ liệu mới;
- phiên bản đầu tiên có thể đọc dữ liệu đó;
- phiên bản cuối cùng có thể ghi format cũ;
- phiên bản nào còn hỗ trợ schema hiện tại;
- cách xử lý giá trị enum chưa biết;
- cách xử lý trường nullable hoặc absent;
- thời điểm có thể xóa cột hoặc format cũ;
- điều kiện rollback không còn được hỗ trợ.

Đây là thông tin quan trọng cho quyết định go/no-go và thời hạn giữ khả năng rollback.

## 4. Thiết kế migration theo hướng expand-contract

Expand-contract là chiến lược thay đổi schema theo nhiều bước để code cũ và code mới có thể cùng tồn tại trong một khoảng thời gian. Cách này giảm nhu cầu rollback dữ liệu khi một lần phát hành gặp lỗi.

### 4.1 Giai đoạn Expand

Thêm cấu trúc mới mà không phá cấu trúc cũ:

- thêm cột nullable hoặc có default tương thích;
- thêm bảng mới;
- thêm index theo cách giảm lock;
- thêm trường event nhưng giữ trường cũ;
- mở rộng enum hoặc schema reader để chấp nhận giá trị mới;
- giữ cột cũ và chưa đổi cách đọc/ghi.

Ở giai đoạn này, phiên bản cũ vẫn phải hoạt động. Kiểm thử cả code cũ và code mới với schema đã expand.

### 4.2 Giai đoạn Migrate

Chuyển dữ liệu và ứng dụng từng bước:

1. triển khai code có thể đọc cả format cũ và mới;
2. bắt đầu ghi trường mới hoặc dual-write nếu cần;
3. backfill dữ liệu cũ sang cấu trúc mới theo batch;
4. xác minh số lượng, checksum và bất biến;
5. chuyển reader sang dữ liệu mới;
6. theo dõi sai lệch giữa cột cũ và cột mới;
7. giữ khả năng quay về reader cũ trong thời gian quan sát.

Dual-write cần được thiết kế cẩn thận vì hai lần ghi có thể không nguyên tử. Nếu ghi một nơi thành công và nơi kia thất bại, dữ liệu sẽ lệch. Cần outbox, transaction phù hợp hoặc cơ chế reconciliation.

### 4.3 Giai đoạn Contract

Chỉ xóa cấu trúc cũ sau khi:

- không còn instance code cũ;
- không còn job hoặc consumer đọc format cũ;
- backfill hoàn tất và được đối soát;
- không còn traffic hoặc client phụ thuộc trường cũ;
- rollback window cho phiên bản cũ đã kết thúc;
- có backup và recovery plan phù hợp;
- đã có phê duyệt cho thay đổi không tương thích.

Contract có thể gồm xóa cột cũ, bỏ dual-write, xóa adapter hoặc ngừng phát event schema cũ. Đây là bước làm giảm khả năng rollback về phiên bản cũ; cần được thực hiện như một thay đổi phát hành riêng.

### 4.4 Ví dụ đổi tên cột

Giả sử schema ban đầu có customer_name, phiên bản mới muốn dùng display_name.

**Expand:**

~~~sql
ALTER TABLE customer ADD COLUMN display_name VARCHAR(200);
~~~

Ứng dụng mới đọc display_name nếu có, nếu chưa có thì đọc customer_name. Khi ghi, có thể cập nhật cả hai trong giai đoạn chuyển tiếp theo một quy tắc nhất quán.

**Migrate:**

~~~sql
UPDATE customer
SET display_name = customer_name
WHERE display_name IS NULL;
~~~

Trong môi trường lớn, backfill nên chạy theo batch, có checkpoint và có thể resume. Sau đó so sánh số lượng bản ghi và giá trị giữa hai cột.

**Contract:**

Chỉ sau khi mọi reader đã chuyển sang display_name và rollback window kết thúc mới lên kế hoạch xóa customer_name bằng migration riêng. Không gộp bước xóa vào cùng release đầu tiên nếu vẫn cần khả năng rollback code.

SQL trên chỉ minh họa ý tưởng; cú pháp và chiến lược lock/backfill phải phù hợp database engine, kích thước bảng và tải thực tế.

## 5. Migration thuận và migration ngược

Migration thuận đưa schema hoặc dữ liệu sang trạng thái mới. Migration ngược cố gắng đưa chúng về trạng thái cũ. Không phải migration nào cũng có thể đảo ngược đầy đủ.

### 5.1 Migration có thể đảo ngược

Ví dụ, thêm một cột nullable thường có thể xóa cột nếu chưa có dữ liệu cần giữ và không có code phụ thuộc. Tuy nhiên, nếu V2 đã ghi dữ liệu có ý nghĩa vào cột mới, xóa cột sẽ làm mất dữ liệu.

Một migration được gọi là reversible chỉ khi có thể khôi phục cả cấu trúc lẫn ý nghĩa dữ liệu. Có thể chạy DROP COLUMN thành công không có nghĩa dữ liệu đã được khôi phục.

### 5.2 Migration mất thông tin

Các thay đổi sau thường không thể đảo ngược tự động:

- gộp nhiều trường thành một trường mà không lưu bản gốc;
- giảm độ chính xác số hoặc cắt chuỗi;
- xóa dữ liệu cũ;
- chuyển nhiều trạng thái thành một trạng thái chung;
- mã hóa dữ liệu rồi loại bỏ key cũ;
- thay đổi ID hoặc quan hệ mà không giữ mapping;
- aggregate dữ liệu khiến không thể tái tạo từng bản ghi ban đầu.

Với thay đổi mất thông tin, phải có backup, mapping hoặc bản sao dữ liệu cũ trước khi migration. Nếu không có, rollback schema có thể tạo cấu trúc cũ nhưng không thể khôi phục nội dung.

### 5.3 Migration ngược cần điều kiện

Trước khi chạy migration down, kiểm tra:

- code cũ có thực sự cần schema cũ không;
- cột/bảng mới có dữ liệu phát sinh không;
- dữ liệu mới có ánh xạ ngược một-một không;
- có record nào chứa enum hoặc trạng thái không tồn tại ở schema cũ;
- migration có thể chạy online không;
- có cần dừng write hoặc pause consumer không;
- backup/snapshot và restore point có sẵn không;
- thời gian chạy có nằm trong RTO không.

Nếu không thể ánh xạ dữ liệu mới về schema cũ mà không mất thông tin, không chạy migration ngược. Cân nhắc giữ schema mới và rollback code bằng compatibility layer hoặc triển khai forward-fix.

## 6. Chiến lược rollback an toàn

Có nhiều chiến lược tùy mức tương thích và tính chất lỗi.

### 6.1 Rollback code, giữ schema mới

Đây thường là phương án ưu tiên khi schema được thiết kế tương thích ngược. Đưa application artifact về phiên bản trước nhưng giữ các cột/bảng mới.

Điều kiện:

- phiên bản cũ bỏ qua trường mới hoặc có thể đọc schema mới;
- không có giá trị dữ liệu mới khiến code cũ xử lý sai;
- code cũ không xóa hoặc ghi đè dữ liệu mới;
- job và consumer mới được dừng hoặc vẫn tương thích;
- cấu hình tương thích với phiên bản cũ.

### 6.2 Rollback code với compatibility adapter

Nếu code cũ cần một format cũ nhưng dữ liệu hiện tại đã chuyển đổi, có thể dùng adapter hoặc view để cung cấp giao diện tương thích. Adapter có thể chuyển đổi trường mới về format cũ trong lúc phiên bản cũ hoạt động.

Ví dụ, view có thể cung cấp customer_name bằng cách ghép first_name và last_name. Tuy nhiên, cần xác minh quy tắc chuẩn hóa, dấu cách, tên thiếu và dữ liệu quốc tế. Adapter chỉ an toàn khi mapping giữ được ngữ nghĩa cần thiết.

### 6.3 Forward-fix

Nếu schema hoặc dữ liệu đã thay đổi theo cách không thể đảo ngược an toàn, có thể giữ phiên bản mới hoặc triển khai một phiên bản sửa lỗi. Forward-fix thường phù hợp khi:

- migration đã mất khả năng đảo ngược;
- dữ liệu mới đã được tạo và không thể bỏ;
- phiên bản cũ không hiểu trạng thái mới;
- rollback code gây rủi ro dữ liệu lớn hơn việc sửa lỗi trên phiên bản mới.

Forward-fix vẫn cần kiểm soát traffic, migration và side effect. Không dùng từ này để bỏ qua đánh giá rủi ro; cần xác định thay đổi nhỏ nhất có thể khôi phục hành trình.

### 6.4 Restore dữ liệu từ backup

Restore snapshot có thể cần thiết khi dữ liệu bị hỏng hoặc migration đã gây hư hại. Nhưng restore thường đưa dữ liệu về một thời điểm cũ, có thể làm mất giao dịch hợp lệ sau snapshot.

Trước khi restore:

- xác định recovery point và lượng dữ liệu sẽ mất;
- lưu hoặc trích xuất dữ liệu phát sinh sau snapshot nếu có thể;
- xác định event cần replay;
- đối soát side effect bên ngoài;
- thông báo trạng thái và giới hạn phục hồi;
- kiểm tra RPO/RTO;
- xác nhận các thành phần khác có thể khôi phục về trạng thái tương thích.

Không restore toàn bộ database chỉ để rollback code nếu chỉ cần đưa application artifact về phiên bản trước.

## 7. Kiểm soát write và background processing trong lúc rollback

Khi nhiều phiên bản ứng dụng cùng hoạt động, chúng có thể ghi dữ liệu theo quy tắc khác nhau. Trước khi chuyển phiên bản, cần xác định cách kiểm soát write.

### 7.1 Dừng hoặc giới hạn ghi

Có thể cần:

- tạm dừng endpoint tạo hoặc cập nhật dữ liệu;
- chuyển một số hành trình sang read-only;
- drain request đang chạy;
- dừng scheduler tạo job mới;
- pause consumer hoặc worker;
- đợi transaction đang mở hoàn tất;
- lưu operation ID cho các request chưa rõ kết quả.

Không phải lúc nào cũng cần dừng toàn bộ hệ thống. Có thể chỉ giới hạn các route chịu ảnh hưởng, nhưng phải bảo đảm không còn writer dùng schema hoặc format mới theo cách phiên bản cũ không hiểu.

### 7.2 Drain request và transaction

Trước khi thay binary:

1. Ngừng nhận request mới cho phạm vi cần rollback.
2. Đợi request đang chạy hoàn tất trong deadline.
3. Xác định request timeout nhưng có thể đã commit.
4. Đợi transaction hoặc batch an toàn kết thúc.
5. Ghi lại operation chưa rõ và đưa vào reconciliation.
6. Xác minh không còn writer của phiên bản mới.
7. Chuyển routing sang phiên bản cũ theo chiến lược đã chọn.

Không kill process ngay nếu nó đang commit hoặc flush dữ liệu, trừ khi sự cố đòi hỏi dừng khẩn cấp và đã có recovery plan.

### 7.3 Pause consumer và scheduler

Consumer có thể đang đọc event mới hoặc ghi schema mới. Scheduler có thể tạo công việc định kỳ theo format mới. Trước rollback, kiểm tra:

- consumer group và offset;
- event chưa xử lý;
- job đang chạy;
- retry queue và dead-letter queue;
- outbox chưa publish;
- lease hoặc lock;
- side effect đã thực hiện.

Sau khi phiên bản cũ được khôi phục, chỉ resume consumer hoặc scheduler nếu chúng tương thích với event và dữ liệu hiện tại. Nếu không, giữ chúng paused và triển khai consumer tương thích.

## 8. Dữ liệu được tạo trong thời gian phiên bản mới hoạt động

Khoảng thời gian V2 đã phục vụ traffic trước khi rollback thường chứa dữ liệu quan trọng. Phải lập danh sách các thay đổi và quyết định giữ, chuyển đổi, đối soát hoặc loại bỏ theo quy tắc nghiệp vụ.

### 8.1 Phân loại dữ liệu mới

- Bản ghi mới có schema tương thích với V1.
- Bản ghi có trường mới nhưng V1 có thể bỏ qua.
- Bản ghi dùng enum hoặc trạng thái V1 không biết.
- Bản ghi đã được chuyển đổi mất thông tin.
- File/object mới có format hoặc metadata mới.
- Event mới được phát vào broker.
- Dữ liệu dẫn xuất mới trong cache/search/analytics.
- Giao dịch ngoài đã thực hiện.
- Job hoặc side effect đang chờ.

Với từng nhóm, ghi nguồn, số lượng, thời gian, version và cách xử lý. Không giả định dữ liệu mới có thể bỏ đi vì nó được tạo trong một release ngắn.

### 8.2 Không xóa dữ liệu chỉ để code cũ chạy

Một cách xử lý nguy hiểm là xóa các record hoặc giá trị mới để phiên bản cũ không gặp lỗi. Điều này có thể làm mất giao dịch người dùng đã xác nhận.

Thay vào đó, hãy xem xét:

- giữ schema mới và dùng adapter;
- chuyển đổi có mapping và kiểm tra;
- đưa giá trị chưa hỗ trợ vào trạng thái cách ly;
- giữ các route liên quan ở chế độ hạn chế;
- triển khai code cũ đã được bổ sung khả năng đọc;
- forward-fix nếu không thể tương thích an toàn.

Nếu bắt buộc phải loại bỏ dữ liệu thử nghiệm, phải xác định chính xác phạm vi và bảo đảm không chứa dữ liệu nghiệp vụ thật.

### 8.3 Reconciliation

Reconciliation đối chiếu trạng thái giữa ứng dụng, database, broker và hệ thống ngoài. Nó đặc biệt cần thiết khi request timeout hoặc rollback xảy ra giữa nhiều bước.

Ví dụ với thanh toán:

- liệt kê operation ID được gửi trong thời gian V2;
- lấy external transaction ID;
- truy vấn trạng thái nhà cung cấp;
- so sánh với payment record nội bộ;
- xác định giao dịch đã thu tiền, chưa thu tiền hoặc chưa rõ;
- cập nhật trạng thái theo quy tắc và không tạo giao dịch mới nếu chưa xác minh.

Reconciliation phải idempotent, có audit và có thể resume. Không chỉ dựa vào log ứng dụng vì log có thể thiếu hoặc được ghi ở thời điểm khác với commit.

## 9. Event, message và schema compatibility

Rollback ứng dụng có thể làm consumer cũ nhận event được phát bởi producer mới. Đây là một dạng tương thích dữ liệu cần kiểm tra riêng.

### 9.1 Event schema evolution

Một event mới có thể:

- thêm trường optional;
- thêm enum value;
- đổi tên hoặc kiểu trường;
- thay đổi ý nghĩa của trường hiện có;
- thay đổi key partition;
- thay đổi thứ tự hoặc cách phát event;
- thay đổi version schema.

Thêm trường optional thường dễ tương thích hơn đổi ý nghĩa hoặc xóa trường. Consumer cũ cần bỏ qua trường không biết và xử lý enum mới theo quy tắc an toàn. Nếu enum mới ảnh hưởng nghiệp vụ, không thể mặc định coi nó như một trạng thái cũ.

### 9.2 Giữ consumer tương thích

Trước rollback producer/consumer, xác định:

- event schema version đã phát;
- event tồn trong broker và retry/DLQ;
- consumer cũ có thể deserialize không;
- giá trị enum mới được xử lý thế nào;
- offset đã commit đến đâu;
- event đã tạo side effect nào;
- replay có tạo side effect trùng không.

Nếu consumer cũ không hiểu event mới, giữ consumer dừng hoặc triển khai adapter/consumer tương thích. Không reset offset tùy tiện để né lỗi; việc đó có thể bỏ qua event hợp lệ.

### 9.3 Outbox, inbox và idempotency

Transactional outbox liên kết thay đổi database với event cần phát. Inbox hoặc deduplication record giúp consumer nhận diện event đã xử lý.

Trong rollback test, kiểm tra:

- outbox record được tạo bởi V2 vẫn được publisher cũ đọc;
- event ID không thay đổi khi retry;
- consumer cũ không áp dụng event hai lần;
- offset không tiến vượt trạng thái database đã commit;
- event chưa xử lý vẫn được giữ;
- event không tương thích được cách ly có bằng chứng.

## 10. Cache, search index và file format

Không chỉ database mới bị ảnh hưởng bởi rollback. Cache và dữ liệu dẫn xuất cũng có thể giữ format mới.

### 10.1 Cache key và value

V2 có thể đổi cache key, cấu trúc value hoặc cách tính TTL. V1 có thể parse value mới sai hoặc không tìm thấy key cũ.

Cách giảm rủi ro:

- version hóa cache namespace;
- giữ reader tương thích trong thời gian chuyển tiếp;
- invalidate cache mới khi rollback nếu có thể tái tạo an toàn;
- tránh để V1 ghi đè value mới theo format cũ;
- warm cache theo tải có kiểm soát;
- xác minh freshness và dữ liệu nguồn.

Không xóa cache một cách mù quáng nếu cache chứa trạng thái session, lock hoặc token không thể tái tạo.

### 10.2 Search index và read model

Nếu V2 đổi mapping hoặc document schema, V1 có thể không truy vấn được index mới. Có thể cần giữ index cũ, tạo index version mới và alias chuyển đổi, hoặc rebuild từ nguồn chính.

Khi rollback:

- xác định index alias đang trỏ đến đâu;
- kiểm tra document được ghi trong thời gian V2;
- xác minh V1 đọc được mapping hiện tại;
- rebuild hoặc chuyển alias về index tương thích nếu cần;
- không xóa index mới trước khi xác định dữ liệu có thể tái tạo.

### 10.3 File và object format

V2 có thể tạo file với format mới hoặc metadata mới. V1 cần parser tương thích hoặc adapter. Nếu không, file cần được chuyển đổi hoặc giữ nguyên và xử lý bằng service mới tương thích.

Kiểm tra checksum, version, encryption key, metadata và khả năng đọc. Không ghi đè object mới bằng bản cũ chỉ để phục hồi format.

## 11. Chiến lược triển khai giảm rủi ro rollback

Cách tốt nhất để rollback an toàn là thiết kế phát hành sao cho phiên bản trước vẫn chạy được trong một cửa sổ thời gian.

### 11.1 Blue-green deployment

Hai môi trường được chuẩn bị song song. Traffic chuyển từ blue sang green sau khi kiểm tra. Nếu phát hiện lỗi, routing có thể chuyển lại blue.

Tuy nhiên, blue vẫn phải tương thích với database và dữ liệu do green tạo ra. Blue-green không tự giải quyết schema compatibility. Cần expand-contract và kiểm thử dữ liệu ghi bởi green trước khi coi rollback routing là an toàn.

### 11.2 Canary deployment

Chỉ một tỷ lệ traffic nhỏ đi vào phiên bản mới. Theo dõi SLI/SLO, error rate, latency, dữ liệu và side effect. Nếu có vấn đề, dừng tăng traffic hoặc chuyển traffic về phiên bản cũ.

Canary giảm phạm vi dữ liệu bị ảnh hưởng nhưng không loại bỏ rủi ro. Một số thao tác có thể không thể đảo ngược ngay cả khi chỉ một phần nhỏ người dùng được phục vụ.

### 11.3 Feature flag

Feature flag tách việc deploy code khỏi việc bật chức năng. Nếu một tính năng mới lỗi, có thể tắt flag mà không cần rollback toàn bộ binary.

Nhưng tắt flag không hoàn tác dữ liệu đã được ghi khi flag bật. Cần xác định:

- flag có dừng mọi đường ghi mới không;
- dữ liệu đã tạo có thể được code cũ đọc không;
- job hoặc event đã phát có tiếp tục không;
- flag có được kiểm tra ở cả API và worker không;
- giá trị flag có đồng bộ giữa các instance không.

### 11.4 Rolling deployment và mixed-version operation

Trong rolling deployment, V1 và V2 có thể chạy đồng thời. Schema và event phải tương thích với cả hai trong thời gian chuyển tiếp. Kiểm tra cả chiều V1 đọc dữ liệu V2 ghi và V2 đọc dữ liệu V1 ghi.

Không triển khai migration contract khi vẫn còn instance V1. Theo dõi số lượng instance, worker và consumer theo version trước khi xóa cấu trúc cũ.

## 12. Quy trình rollback có kiểm soát

Một quy trình tham khảo cần có gate và bằng chứng ở từng bước.

### Giai đoạn A — Xác định phạm vi

1. Xác nhận release và phiên bản đang gặp lỗi.
2. Xác định hành trình, tenant, region và thành phần bị ảnh hưởng.
3. Xác định migration đã chạy và schema hiện tại.
4. Xác định dữ liệu, event và side effect đã phát sinh từ khi V2 hoạt động.
5. Đánh giá phiên bản trước có tương thích với schema và dữ liệu hiện tại không.
6. Chọn application rollback, compatibility adapter, forward-fix hoặc data restore.
7. Xác định người phê duyệt và điều kiện dừng.

### Giai đoạn B — Bảo vệ trạng thái hiện tại

1. Lưu release ID, config version và migration version.
2. Ghi lại transaction ID và operation chưa rõ.
3. Xác nhận backup/restore point nếu cần.
4. Pause scheduler và consumer có thể tạo side effect không tương thích.
5. Drain request hoặc giới hạn write ở phạm vi bị ảnh hưởng.
6. Đối soát các transaction đang chạy hoặc timeout.
7. Xác minh không còn writer V2 ngoài phạm vi đã định.

### Giai đoạn C — Chuyển ứng dụng

1. Chuẩn bị artifact V1 đã xác minh checksum và nguồn phát hành.
2. Xác nhận config, secret và runtime tương thích với V1.
3. Chuyển traffic theo chiến lược đã chọn.
4. Khởi động V1 và kiểm tra readiness.
5. Chạy smoke test đọc trước, sau đó ghi bằng dữ liệu thử có thể đối soát.
6. Theo dõi lỗi schema, query, serialization và event consumer.
7. Chỉ mở write khi compatibility gate đạt.

### Giai đoạn D — Xử lý dữ liệu và tác vụ tồn

1. Giữ schema mới nếu nó còn tương thích.
2. Chạy adapter hoặc backfill nếu cần.
3. Đối soát giao dịch và side effect tạo trong thời gian V2.
4. Xác định event, job và message có thể resume.
5. Invalidate hoặc rebuild cache/index nếu cần.
6. Resume consumer theo từng nhóm và giới hạn concurrency.
7. Xác minh không có dữ liệu trùng, mất hoặc mồ côi.

### Giai đoạn E — Xác nhận phục hồi

1. Chạy end-to-end test cho hành trình ưu tiên.
2. Kiểm tra SLI/SLO và error budget.
3. Kiểm tra database constraints, index và business invariants.
4. Đối soát event và external transaction.
5. Theo dõi queue, retry và latency sau rollback.
6. Ghi nhận RTO thực tế và dữ liệu bị ảnh hưởng.
7. Giữ lại bằng chứng và quyết định xử lý phần còn lại.

Không xóa schema mới hoặc backup phục hồi ngay sau khi V1 hoạt động. Giữ chúng theo chính sách retention và thời gian quan sát để có thể điều tra hoặc chuyển tiếp nếu phát hiện vấn đề muộn.

## 13. Thiết kế kịch bản kiểm thử rollback

Mỗi test cần nêu phiên bản trước/sau, migration, dữ liệu được tạo, side effect, tiêu chí tương thích và bằng chứng. Không chỉ kiểm tra deployment tool chuyển image về tag cũ.

| Kịch bản | Điều kiện | Kết quả cần xác minh |
|---|---|---|
| Rollback sau migration additive | V2 thêm cột nullable và giữ cột cũ | V1 khởi động và đọc/ghi đúng với schema mới |
| Rollback sau backfill | Dữ liệu đã được copy sang cột mới | V1 đọc dữ liệu không mất; hai cột không lệch |
| Rollback sau enum mới | V2 đã ghi trạng thái V1 không biết | V1 xử lý an toàn hoặc gate chặn rollback |
| Rollback sau destructive migration | Cột cũ đã bị xóa | Không giả định V1 chạy được; chọn adapter, forward-fix hoặc restore |
| Rollback sau event schema mới | Broker có event V2 | Consumer V1 đọc được hoặc event được giữ/convert an toàn |
| Rollback khi job đang chạy | Worker V2 tạo side effect một phần | Job được resume/reconcile không trùng |
| Rollback sau payment timeout | Provider có thể đã xử lý | External transaction được đối soát trước retry |
| Rollback cache/index | Value hoặc mapping đã đổi | V1 không đọc sai; cache/index được rebuild hoặc version hóa |
| Mixed-version deployment | V1 và V2 cùng chạy | Cả hai đọc/ghi dữ liệu tương thích |
| Rollback sau khi V2 ghi nhiều dữ liệu | Có dữ liệu người dùng hợp lệ | Không mất dữ liệu chỉ để đưa code về V1 |

### 13.1 Kiểm tra rollback sau additive migration

1. Deploy V1 và ghi dữ liệu baseline.
2. Chạy migration thêm cột mới nhưng giữ cột cũ.
3. Deploy V2 và ghi dữ liệu vào cả hai trường theo chính sách.
4. Kiểm tra backfill và consistency.
5. Tạo traffic đại diện.
6. Rollback code về V1 nhưng giữ schema.
7. Xác minh V1 đọc và ghi đúng.
8. So sánh dữ liệu trước và sau rollback.
9. Kiểm tra V2-created records không bị mất hoặc diễn giải sai.

### 13.2 Kiểm tra rollback khi dữ liệu mới không tương thích

1. Tạo schema/test fixture với enum hoặc format mới.
2. Cho V2 ghi một số record.
3. Xác minh V1 không hỗ trợ giá trị mới.
4. Chạy compatibility gate.
5. Xác minh hệ thống không tự động mở traffic V1 vào dữ liệu không tương thích.
6. Thử adapter hoặc forward-fix trong môi trường test.
7. Kiểm tra mapping không mất thông tin.
8. Đối soát dữ liệu và side effect.

Kết quả mong đợi có thể là rollback bị chặn có chủ đích. Một quy trình biết từ chối rollback nguy hiểm là hành vi đúng.

### 13.3 Kiểm tra mixed-version và rolling rollback

Trong quá trình chuyển traffic, có thể tồn tại V1 và V2 đồng thời. Kiểm thử:

- V1 đọc record V2 tạo;
- V2 đọc record V1 tạo;
- hai phiên bản cùng cập nhật một record;
- event phát từ cả hai phiên bản;
- worker và scheduler chỉ có một owner cho side effect;
- config và feature flag nhất quán;
- phiên bản cũ không xóa trường mới hoặc ghi giá trị mặc định làm mất dữ liệu.

## 14. Tiêu chí đạt và bằng chứng

Một rollback chỉ đạt khi ứng dụng phục vụ đúng với dữ liệu hiện tại và các side effect được kiểm soát.

### 14.1 Tiêu chí kỹ thuật

- Artifact cũ đúng checksum và version.
- Cấu hình, secrets và runtime tương thích.
- Database schema không bị thay đổi ngoài kế hoạch.
- V1 có thể đọc/ghi dữ liệu hiện tại theo compatibility contract.
- Migration không làm mất dữ liệu cần giữ.
- Consumer và worker xử lý event đúng schema/offset.
- Cache và index không cung cấp dữ liệu sai.
- Không có instance V2 hoặc writer ngoài ý muốn tiếp tục ghi.

### 14.2 Tiêu chí nghiệp vụ

- Giao dịch đã xác nhận trước rollback vẫn tồn tại.
- Dữ liệu tạo bởi V2 được giữ hoặc chuyển đổi đúng.
- Không có giao dịch hoặc side effect bị lặp.
- Trạng thái UNKNOWN được đối soát.
- Người dùng không nhìn thấy trạng thái thành công sai.
- Hành trình quan trọng đạt SLI/SLO sau rollback.
- Các tác vụ nền được tiếp tục hoặc cách ly theo chính sách.

### 14.3 Bằng chứng cần lưu

| Nhóm | Bằng chứng |
|---|---|
| Release | Release ID, artifact digest, config version, thời điểm deploy/rollback |
| Schema | Migration version, schema diff, compatibility matrix |
| Data | Record count, checksum, business invariant, mapping/backfill result |
| Runtime | Phiên bản instance, readiness, error rate, startup log |
| Traffic | Routing, canary percentage, write pause/drain timeline |
| Messaging | Event schema, offset, consumer group, replay/DLQ |
| Side effect | External transaction ID, idempotency key reference, reconciliation |
| Performance | p95/p99, throughput, queue, connection pool |
| Recovery | RTO, RPO, thời điểm SLI trở lại, quyết định gate |

Log cần có correlation ID hoặc operation ID để nối deployment, database transaction và external call. Không lưu credential, token hoặc payload nhạy cảm trong evidence.

## 15. Đo RTO, RPO và tác động dữ liệu

RTO của rollback không chỉ là thời gian chuyển binary. Cần tính từ khi phát hiện vấn đề đến khi hành trình nghiệp vụ đạt lại điều kiện phục vụ.

Các mốc nên đo:

- phát hiện lỗi release;
- quyết định rollback;
- dừng hoặc giới hạn write;
- drain request và pause worker;
- chuyển traffic;
- phiên bản cũ ready;
- compatibility test đạt;
- consumer/job resume;
- reconciliation hoàn tất;
- SLI/SLO trở lại mục tiêu.

RPO cần xem dữ liệu nào đã được ghi trong thời gian phiên bản mới hoạt động và dữ liệu nào được bảo toàn. Nếu chỉ rollback code và giữ schema/data, RPO có thể không bị ảnh hưởng. Nếu restore snapshot, cần xác định mọi giao dịch phát sinh sau snapshot và khả năng replay/đối soát.

Một báo cáo cần phân biệt:

- dữ liệu bị mất;
- dữ liệu cần backfill;
- dữ liệu cần chuyển đổi;
- giao dịch cần đối soát;
- event cần replay;
- side effect không thể đảo ngược;
- dữ liệu đã giữ nguyên và được xác minh.

Không ghi RPO bằng 0 chỉ vì database vẫn chạy. Cần chứng minh mọi giao dịch được xác nhận nằm trong trạng thái phục hồi.

## 16. Sai lầm thường gặp

- **Rollback binary rồi giả định hệ thống đã phục hồi:** schema và dữ liệu có thể không tương thích. Kiểm tra compatibility trước khi mở traffic.
- **Chạy migration down ngay sau rollback:** có thể xóa dữ liệu mới. Đánh giá nội dung và mapping trước.
- **Xem migration thêm cột luôn an toàn:** default, constraint, lock và cách code cũ ghi có thể gây lỗi. Kiểm thử trên schema thực tế.
- **Xóa enum hoặc record mới để V1 chạy:** có thể mất trạng thái nghiệp vụ hợp lệ. Dùng adapter, mapping hoặc forward-fix.
- **Bỏ qua event đã phát:** consumer cũ có thể không hiểu event mới. Kiểm tra schema, offset và replay.
- **Không dừng writer V2:** V1 và V2 ghi theo quy tắc khác nhau, làm dữ liệu lệch sau chuyển traffic.
- **Không drain request:** transaction đang chạy có thể commit sau khi rollback bắt đầu. Theo dõi request và operation chưa rõ.
- **Tắt feature flag và coi như đã hoàn tác dữ liệu:** flag không đảo ngược side effect đã xảy ra.
- **Retry giao dịch chưa rõ:** có thể tạo thanh toán hoặc đơn hàng trùng. Reconcile theo external reference.
- **Khôi phục snapshot để rollback code:** có thể làm mất dữ liệu hợp lệ sau snapshot. Chỉ restore khi có lý do dữ liệu và kế hoạch replay.
- **Bỏ qua cache/index/file format:** code cũ có thể đọc dữ liệu dẫn xuất sai hoặc không đọc được.
- **Chỉ kiểm tra startup:** ứng dụng có thể chạy nhưng query hoặc nghiệp vụ vẫn sai. Chạy end-to-end và invariant checks.
- **Không giữ bằng chứng:** khó biết dữ liệu nào đã thay đổi và rollback có làm mất thông tin không. Lưu migration, timeline và reconciliation result.

## 17. Checklist hoàn tất

Trước khi kết luận rollback ứng dụng khi dữ liệu đã thay đổi là an toàn, hãy xác nhận:

- [ ] Đã xác định release, migration và phạm vi dữ liệu bị ảnh hưởng.
- [ ] Có ma trận tương thích giữa phiên bản ứng dụng và schema/data version.
- [ ] Đã phân biệt rollback code, config, schema, data và event.
- [ ] Migration được thiết kế expand-contract nếu cần hỗ trợ nhiều phiên bản.
- [ ] Migration không thể đảo ngược đã được nhận diện và có kế hoạch dữ liệu.
- [ ] Đã quyết định giữ schema mới, dùng adapter, forward-fix hay restore có căn cứ.
- [ ] Request, transaction, consumer, worker và scheduler được drain/pause phù hợp.
- [ ] Writer V2 đã dừng trước khi V1 nhận write.
- [ ] Dữ liệu phát sinh trong thời gian V2 được giữ hoặc đối soát.
- [ ] Event schema, offset, outbox/inbox và idempotency được kiểm tra.
- [ ] Cache, search index và object format tương thích hoặc được rebuild.
- [ ] External side effect được đối soát trước khi retry.
- [ ] V1 qua readiness, compatibility test và end-to-end test.
- [ ] Constraint, index, checksum và business invariants hợp lệ.
- [ ] SLI/SLO, RTO và RPO được đo sau rollback.
- [ ] Báo cáo lưu artifact, migration, timeline, dữ liệu và quyết định xử lý.

## Kết luận

Rollback ứng dụng sau khi dữ liệu đã thay đổi là bài toán tương thích và bảo toàn trạng thái, không chỉ là đưa binary về phiên bản trước. Thiết kế expand-contract, giữ schema tương thích trong rollback window, kiểm soát writer và background processing, rồi đối soát event và side effect giúp giảm nguy cơ mất dữ liệu. Khi rollback code được kiểm tra với dữ liệu hiện tại, các transaction chưa rõ được xử lý, và hành trình nghiệp vụ vượt qua recovery gate, nhóm mới có thể xác nhận hệ thống đã phục hồi an toàn.

