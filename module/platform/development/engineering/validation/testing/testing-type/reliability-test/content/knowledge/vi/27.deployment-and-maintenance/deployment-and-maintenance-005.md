# Cùng tồn tại nhiều phiên bản ứng dụng trong giai đoạn chuyển tiếp

Khi triển khai theo rolling deployment, blue-green hoặc canary, phiên bản mới không thay thế toàn bộ phiên bản cũ trong cùng một thời điểm. Trong một khoảng chuyển tiếp, nhiều phiên bản ứng dụng có thể cùng nhận lưu lượng, đọc và ghi dữ liệu, xử lý thông điệp hoặc chạy tác vụ nền. Điều này giúp triển khai liên tục và giảm thời gian gián đoạn, nhưng tạo ra một trạng thái phân tán đặc biệt: các tiến trình khác phiên bản phải cùng hoạt động trên một hệ thống dữ liệu và giao tiếp chung.

Một bản phát hành chỉ đáng tin cậy khi phiên bản cũ và mới tương thích trong khoảng thời gian chúng cùng tồn tại, quá trình chuyển lưu lượng có thể quan sát và kiểm soát, và hệ thống có đường phục hồi rõ ràng nếu bản mới gây lỗi. Kiểm thử độ tin cậy vì vậy phải xem giai đoạn chuyển tiếp là một trạng thái vận hành thực sự, không chỉ kiểm thử riêng phiên bản trước và phiên bản sau.

Bài học này trình bày cách thiết kế tương thích giữa các phiên bản, quản lý thay đổi dữ liệu và giao thức, kiểm thử tải hỗn hợp, xử lý rollback và thu thập bằng chứng theo SLI/SLO, RTO/RPO trong module kiểm thử độ tin cậy và bảo trì triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao nhiều phiên bản có thể cùng hoạt động và nhận diện rủi ro trong giai đoạn chuyển tiếp.
- Xây dựng ma trận tương thích giữa phiên bản ứng dụng, schema dữ liệu, API và sự kiện.
- Thiết kế thay đổi theo hướng tương thích ngược và tương thích xuôi, đặc biệt với cơ sở dữ liệu dùng chung.
- Kiểm thử rolling, blue-green và canary khi phiên bản cũ và mới cùng nhận lưu lượng.
- Phát hiện lỗi do session, cache, background job, message consumer hoặc cấu hình khác phiên bản.
- Xác định điều kiện dừng rollout, rollback hoặc roll-forward dựa trên số liệu và bất biến nghiệp vụ.
- Đo tác động của triển khai hỗn hợp lên SLI/SLO và lưu bằng chứng kiểm thử phục hồi.

## 1. Vì sao nhiều phiên bản cùng tồn tại?

Trong triển khai thực tế, các instance không được thay thế đồng loạt. Một số instance cũ có thể tiếp tục phục vụ yêu cầu trong khi instance mới đã khởi động. Bộ cân bằng tải có thể phân phối request đến cả hai nhóm; hàng đợi có thể chứa thông điệp do phiên bản cũ phát ra nhưng phiên bản mới xử lý; tác vụ nền có thể vẫn chạy trong lúc một phần worker đã được nâng cấp.

Ví dụ, một dịch vụ Đơn hàng chuyển từ phiên bản V1 sang V2:

```text
Thời điểm A:  [V1] [V1] [V1] [V1]  ->  100% lưu lượng
Thời điểm B:  [V1] [V1] [V2] [V2]  ->  lưu lượng hỗn hợp
Thời điểm C:  [V1] [V2] [V2] [V2]  ->  V1 đang được rút dần
Thời điểm D:  [V2] [V2] [V2] [V2]  ->  100% lưu lượng
```

Ở thời điểm B và C, cả V1 lẫn V2 có thể cùng đọc hoặc ghi bảng dữ liệu, gọi API nội bộ và phát sự kiện. Nếu V2 đổi tên một trường hoặc thay đổi ý nghĩa của trạng thái mà V1 chưa hiểu, lỗi có thể chỉ xuất hiện trong giai đoạn hỗn hợp. Khi tất cả instance đã là V2, lỗi tương thích đó có thể biến mất khỏi các bài kiểm thử thông thường.

Các nguyên nhân phổ biến khiến giai đoạn chuyển tiếp kéo dài gồm:

- Rolling deployment thay instance theo từng nhóm để duy trì khả năng phục vụ.
- Canary giữ một tỷ lệ lưu lượng nhỏ trên phiên bản mới trước khi mở rộng.
- Blue-green chuyển lưu lượng theo từng bước và vẫn giữ môi trường cũ sẵn sàng quay lại.
- Worker, scheduler hoặc consumer được triển khai ở lịch khác với API.
- Client di động, ứng dụng desktop hoặc đối tác bên ngoài nâng cấp chậm hơn backend.
- Nhiều vùng hoặc cluster được cập nhật theo thứ tự để giảm rủi ro diện rộng.

Do đó, “phiên bản đang chạy” không phải một giá trị duy nhất. Tại một thời điểm, hệ thống có thể có nhiều phiên bản ứng dụng, nhiều phiên bản schema và nhiều phiên bản giao thức cùng hoạt động.

## 2. Xác định phạm vi tương thích

Trước khi phát hành, hãy liệt kê các thành phần có thể giao tiếp hoặc chia sẻ trạng thái với nhau. Không chỉ kiểm tra hai binary ứng dụng. Một phiên bản có thể tương tác với:

- API gateway, service khác và client bên ngoài.
- Cơ sở dữ liệu, schema, index, view, stored procedure và dữ liệu đang tồn tại.
- Message broker, event schema, consumer và producer.
- Cache dùng chung, session store và distributed lock.
- Background worker, scheduler, cron job và tiến trình batch.
- Feature flag, cấu hình từ xa, secret và service discovery.
- Tác vụ vận hành như migration, reindex, cleanup và data backfill.

### 2.1. Ma trận phiên bản

Ma trận tương thích ghi rõ những cặp thành phần cần cùng hoạt động. Ví dụ:

| Thành phần | Phiên bản cũ | Phiên bản mới | Câu hỏi cần xác minh |
|---|---|---|---|
| API server | V1 | V2 | V1 và V2 có thể cùng nhận request từ client hiện tại không? |
| Database schema | S1 | S2 mở rộng | Cả V1 và V2 có đọc/ghi an toàn trên schema trong giai đoạn chuyển tiếp không? |
| Event producer | E1 | E2 | Consumer cũ có đọc được event mới không? |
| Event consumer | C1 | C2 | Consumer mới có xử lý được event đang tồn trong queue không? |
| Background worker | W1 | W2 | Hai worker có thể cùng xử lý một loại job mà không gây tác động trùng không? |
| Cache/session | K1 | K2 | Cấu trúc và ý nghĩa dữ liệu cache có tương thích không? |

Không nhất thiết mọi cặp phiên bản đều phải tương thích. Tuy nhiên, cần xác định chính xác cặp nào có thể cùng tồn tại theo chiến lược triển khai, và cặp nào phải được loại bỏ bằng một hàng rào điều phối. Ví dụ, nếu chỉ một phiên bản được phép chạy migration, cần khóa điều phối và kiểm tra điều kiện trước khi thực thi.

### 2.2. Tương thích ngược và tương thích xuôi

**Tương thích ngược (backward compatibility):** phiên bản mới có thể làm việc với dữ liệu hoặc giao thức được tạo bởi phiên bản cũ. Ví dụ, V2 đọc được bản ghi còn thiếu trường mới vì V1 chưa ghi trường đó.

**Tương thích xuôi (forward compatibility):** phiên bản cũ có thể tiếp tục hoạt động khi gặp dữ liệu hoặc giao thức được tạo bởi phiên bản mới. Ví dụ, V1 bỏ qua trường bổ sung mà nó không sử dụng thay vì từ chối toàn bộ thông điệp.

Trong giai đoạn rollout, thường cần cả hai chiều ở những ranh giới có thể xuất hiện dữ liệu từ cả hai phiên bản. Không giả định rằng một thư viện serialization hoặc một định dạng JSON tự động bảo đảm tương thích. Cần kiểm tra hành vi thực tế khi có trường mới, trường vắng mặt, giá trị enum mới, kiểu dữ liệu thay đổi hoặc trường được giữ nguyên tên nhưng đổi ý nghĩa.

### 2.3. Quy tắc thay đổi giao thức

Các thay đổi thường ít rủi ro hơn khi:

- Thêm trường tùy chọn có giá trị mặc định rõ ràng.
- Thêm endpoint hoặc event type mới trong khi vẫn duy trì hợp đồng cũ.
- Mở rộng enum theo cách client cũ có thể xử lý giá trị chưa biết.
- Duy trì ý nghĩa và đơn vị của trường hiện tại.
- Chỉ xóa hoặc đổi tên thành phần sau khi đã chứng minh không còn consumer cũ.

Các thay đổi cần kiểm soát chặt gồm xóa trường, đổi kiểu, thu hẹp miền giá trị, thay đổi đơn vị, đổi ý nghĩa trạng thái, thay đổi thứ tự xử lý hoặc biến trường tùy chọn thành bắt buộc. Nếu cần thay đổi phá vỡ tương thích, hãy triển khai hợp đồng mới song song, chuyển consumer và producer theo kế hoạch, rồi mới loại bỏ hợp đồng cũ.

## 3. Thay đổi cơ sở dữ liệu khi phiên bản cũ và mới cùng chạy

Cơ sở dữ liệu dùng chung là một trong những nguồn rủi ro lớn nhất. Phiên bản mới có thể triển khai trước khi toàn bộ phiên bản cũ đã dừng; do đó schema trong giai đoạn chuyển tiếp phải phục vụ được cả hai.

### 3.1. Mô hình expand–migrate–contract

Một quy trình phổ biến gồm ba pha:

1. **Expand:** thêm cấu trúc mới theo cách không phá vỡ phiên bản hiện tại. Ví dụ, thêm cột mới cho phép null hoặc có default tương thích; tạo index theo cách giảm khóa bảng nếu hệ quản trị hỗ trợ.
2. **Migrate:** triển khai ứng dụng mới và chuyển dữ liệu dần. Có thể ghi song song trường cũ và trường mới, backfill dữ liệu theo lô, rồi xác minh kết quả.
3. **Contract:** chỉ sau khi mọi phiên bản cũ đã dừng và không còn consumer phụ thuộc, mới xóa cột cũ, constraint cũ hoặc API cũ.

Ví dụ đổi `customer_name` thành `display_name`:

```text
Pha 1 - Expand:
  Thêm display_name, giữ customer_name.
  V1 vẫn đọc/ghi customer_name.
  V2 có thể đọc display_name, fallback sang customer_name.

Pha 2 - Migrate:
  Backfill display_name từ customer_name.
  V2 ghi đồng bộ theo quy tắc đã xác định.
  Đối soát hai trường và chuyển dần các reader.

Pha 3 - Contract:
  Xác nhận không còn V1 hoặc job cũ phụ thuộc customer_name.
  Ngừng ghi trường cũ, sau đó mới xóa customer_name.
```

Không xóa trường cũ ngay khi V2 được triển khai. Một instance V1 còn sống, một worker cũ đang chạy hoặc một job được khởi động thủ công có thể vẫn cần trường đó.

### 3.2. Backfill dữ liệu an toàn

Backfill trên dữ liệu lớn có thể kéo dài lâu hơn thời gian rollout. Cần thiết kế job có thể tiếp tục sau khi bị dừng, xử lý theo lô, giới hạn tốc độ và có checkpoint. Job phải idempotent hoặc có cơ chế chống cập nhật trùng. Nếu dữ liệu nguồn thay đổi trong khi backfill, cần quy định cách xử lý cạnh tranh giữa luồng ghi trực tiếp và job chuyển đổi.

Ví dụ, nếu V1 tiếp tục cập nhật `customer_name` trong lúc job backfill `display_name`, một bản ghi có thể bị ghi đè bằng giá trị cũ. Các lựa chọn như dual-write, change data capture hoặc chạy backfill theo watermark cần được đánh giá theo khả năng nhất quán của hệ thống. Dù chọn cách nào, hãy xác định nguồn dữ liệu có thẩm quyền và cách đối soát cuối cùng.

### 3.3. Rollback schema và migration phá hủy

Không phải migration nào cũng có thể rollback an toàn. Thêm cột thường dễ giữ lại; xóa cột hoặc chuyển đổi dữ liệu mất thông tin có thể không đảo ngược. Trước khi chạy migration, hãy phân loại:

- Migration có thể đảo ngược mà không mất dữ liệu.
- Migration có thể giữ nguyên schema mới nhưng rollback ứng dụng về phiên bản cũ.
- Migration phá hủy hoặc biến đổi dữ liệu, cần backup/restore hoặc quy trình phục hồi riêng.

Trong giai đoạn V1/V2 cùng tồn tại, ưu tiên thay đổi schema theo hướng V1 vẫn hoạt động. Nếu V2 đã ghi dữ liệu mà V1 không hiểu, việc rollback ứng dụng có thể gây lỗi hoặc làm sai dữ liệu. Khi đó, roll-forward bằng bản vá tương thích hoặc chuyển sang chế độ chỉ đọc có thể an toàn hơn rollback ngay lập tức.

## 4. API, sự kiện và message queue

### 4.1. API giữa các dịch vụ

Nếu service A có V1 và V2, service B có thể chưa được nâng cấp. Kiểm thử phải bao phủ cả A-V1 gọi B-V2 và A-V2 gọi B-V1 nếu hai tổ hợp đó có thể xuất hiện trong quá trình rollout.

Các điểm cần kiểm tra:

- Request mới có trường mà server cũ không biết hay không.
- Response mới có trường hoặc enum mà client cũ không xử lý được hay không.
- Mã lỗi, timeout, retry và semantics của thao tác có thay đổi không.
- Thứ tự gọi hoặc yêu cầu xác thực có thay đổi không.
- Phiên bản API có được định tuyến đúng khi một số instance chưa cập nhật không.

Một client cũ có thể bỏ qua trường bổ sung, nhưng không nên bỏ qua một thay đổi ý nghĩa. Ví dụ, trường `amount` đổi từ đơn vị đồng sang đơn vị nghìn đồng có thể vẫn hợp lệ về kiểu số nhưng gây sai dữ liệu nghiêm trọng. Kiểm thử hợp đồng cần xác minh cả kiểu lẫn semantics, đơn vị, miền giá trị và quy tắc làm tròn.

### 4.2. Event và message queue

Thông điệp có thể tồn tại lâu hơn vòng đời của một phiên bản ứng dụng. Một event được phát bởi producer cũ có thể đến consumer mới sau nhiều giờ; event mới có thể được consumer cũ nhận trong lúc rollout. Vì vậy, kiểm thử cần dùng cả message mới, message cũ và message nằm tồn trong queue trước khi phát hành.

Các nguyên tắc hữu ích:

- Gắn schema version hoặc event type version khi cần thay đổi hợp đồng.
- Giữ consumer có khả năng đọc các phiên bản event còn tồn tại trong thời hạn lưu queue.
- Không tái sử dụng cùng một tên trường cho ý nghĩa khác.
- Bảo đảm consumer xử lý idempotent khi thông điệp được phát lại.
- Quy định hành vi với trường mới, enum mới và trường bị thiếu.
- Theo dõi dead-letter queue và lỗi deserialize theo phiên bản producer/consumer.

Khi thay đổi event, hãy kiểm thử producer V1 với consumer V2 và producer V2 với consumer V1 trong những tổ hợp được phép. Nếu một tổ hợp không được hỗ trợ, triển khai rào chắn như tách topic, định tuyến theo schema hoặc dừng consumer cũ trước khi phát event mới.

### 4.3. Tác vụ nền và lịch chạy

Hai phiên bản worker có thể cùng lấy một job từ queue hoặc cùng khởi động một tác vụ định kỳ. Cần xác minh cơ chế lease, lock, leader election và idempotency. Nếu một worker cũ tiếp tục chạy sau khi V2 đã triển khai, nó không được ghi đè trạng thái mới hoặc lặp tác động bên ngoài.

Đối với scheduler, kiểm tra rằng chỉ có số lượng scheduler được phép thực thi mỗi tác vụ. Đối với worker, kiểm tra việc nâng cấp giữa chừng: job đang chạy có thể hoàn tất bằng phiên bản cũ, bị chuyển giao cho worker mới hoặc được đưa về queue. Quy tắc phải rõ ràng và có thể quan sát.

## 5. Session, cache và cấu hình dùng chung

### 5.1. Session và token

Trong rolling deployment, request đầu tiên của một người dùng có thể đến V1 và request tiếp theo đến V2. Nếu cấu trúc session thay đổi không tương thích, người dùng có thể bị đăng xuất, mất giỏ hàng hoặc gặp lỗi xác thực. Nếu session được mã hóa hoặc ký, hai phiên bản cần hiểu cùng định dạng và xử lý đúng key rotation.

Kiểm thử cần tạo session bằng V1 rồi đọc bằng V2, và ngược lại nếu tổ hợp đó được hỗ trợ. Kiểm tra session thiếu trường mới, token cũ còn hạn, thời điểm hết hạn và cách xử lý khi phiên bản không đọc được session. Không để fallback âm thầm biến lỗi xác thực thành quyền truy cập quá mức.

### 5.2. Cache và distributed lock

Cache dùng chung có thể chứa giá trị do phiên bản cũ tạo ra. Nếu V2 đổi cấu trúc, hãy dùng versioned cache key hoặc chiến lược chuyển đổi tương thích. Xác định thời gian TTL tối đa để biết khi nào dữ liệu cũ đã tự hết hạn. Xóa cache toàn bộ có thể gây cache stampede; cần kiểm thử tải tăng đột biến sau khi invalidate.

Distributed lock và lease cũng là hợp đồng giữa các phiên bản. Nếu V2 đổi cách tạo lock key hoặc đơn vị thời gian lease, V1 và V2 có thể không còn loại trừ lẫn nhau. Kiểm thử tranh chấp trên cùng tài nguyên và xác minh chỉ một tiến trình được phép thực hiện thao tác độc quyền.

### 5.3. Cấu hình và feature flag

Hai phiên bản có thể hiểu khác nhau về cùng một cấu hình. Cần kiểm tra schema cấu hình, giá trị mặc định, kiểu dữ liệu, tên flag và thời điểm flag được đọc. Một flag bật tính năng mới trước khi mọi instance tương thích có thể khiến request đi vào phiên bản chưa hỗ trợ.

Feature flag nên có chủ sở hữu, điều kiện bật/tắt, phạm vi đối tượng và kế hoạch loại bỏ. Khi tắt flag để phục hồi, xác minh rằng cả hai phiên bản đều quay về hành vi an toàn và không để lại dữ liệu ở trạng thái mà phiên bản cũ không hiểu.

## 6. Thiết kế rollout và đường phục hồi

### 6.1. Rolling deployment

Rolling deployment thay instance theo từng đợt. Ở mỗi đợt, cần xác minh health check, readiness, kết nối phụ thuộc và tỷ lệ lỗi trước khi tiếp tục. Cấu hình `maxUnavailable` và `maxSurge` ảnh hưởng đến số instance còn phục vụ và số phiên bản cùng tồn tại.

Kiểm thử phải bao phủ các thời điểm: trước khi thay instance đầu tiên, khi chỉ một số instance là V2, khi V1 đang drain, và sau khi toàn bộ instance chuyển sang V2. Xác minh graceful shutdown để request đang xử lý không bị cắt đột ngột, và readiness không cho instance mới nhận lưu lượng trước khi nó sẵn sàng.

### 6.2. Blue-green deployment

Blue-green duy trì hai môi trường và chuyển lưu lượng từ môi trường cũ sang môi trường mới. Cần kiểm tra cả việc chuyển traffic và khả năng quay lại. Nếu hai môi trường dùng chung database, schema phải tương thích với cả hai trong suốt thời gian green được xác minh và blue còn là phương án rollback.

Nếu môi trường green đã ghi dữ liệu mà blue không đọc được, chuyển traffic về blue có thể gây lỗi. Trước khi cutover, cần xác định dữ liệu nào green được phép ghi, cách đồng bộ và điều kiện rollback. Có thể hạn chế thao tác ghi trong giai đoạn xác minh hoặc dùng thay đổi schema theo expand–migrate–contract.

### 6.3. Canary deployment

Canary chuyển một tỷ lệ nhỏ lưu lượng sang phiên bản mới, sau đó tăng dần khi các chỉ số đạt điều kiện. Không chỉ so sánh tỷ lệ HTTP 5xx tổng thể; hãy phân tách theo phiên bản, endpoint, nhóm người dùng, vùng và loại giao dịch.

Định nghĩa trước các ngưỡng dừng, ví dụ tỷ lệ lỗi, p95/p99 latency, tỷ lệ giao dịch thành công, số lỗi deserialize hoặc sai lệch dữ liệu. Ngưỡng phải dựa trên baseline và SLO của dịch vụ. Canary cần đủ thời gian và lưu lượng để quan sát các tác vụ nền hoặc luồng ít phổ biến; một khoảng thử quá ngắn có thể bỏ sót lỗi theo chu kỳ.

### 6.4. Điều kiện rollback hoặc roll-forward

Trước khi rollout, ghi rõ:

- Điều kiện tiếp tục mở rộng phiên bản mới.
- Điều kiện dừng rollout và giữ nguyên tỷ lệ hiện tại.
- Điều kiện rollback về phiên bản cũ.
- Điều kiện phải roll-forward bằng bản vá tương thích.
- Trạng thái dữ liệu và schema cho phép từng lựa chọn.
- Người có quyền quyết định và cách thông báo.

Rollback không chỉ là đưa image cũ trở lại. Cần kiểm tra migration, dữ liệu đã ghi, event đã phát, cache, session và job đang chạy. Nếu V2 đã tạo dữ liệu mà V1 không thể đọc, rollback có thể làm sự cố lan rộng. Trong trường hợp đó, giữ V2 ở chế độ an toàn, tắt feature flag gây lỗi và triển khai bản vá có thể là hướng phục hồi phù hợp hơn.

## 7. Kiểm thử giai đoạn nhiều phiên bản cùng tồn tại

Kiểm thử nên chạy trên cấu hình gần với production: cùng cơ chế định tuyến, database migration, queue retention, cache, feature flag và tỷ lệ instance. Không chỉ chạy hai bộ test riêng biệt cho V1 và V2.

### 7.1. Ma trận kiểm thử tương thích

| Producer/Writer | Consumer/Reader | Dữ liệu hoặc giao thức | Kết quả cần xác minh |
|---|---|---|---|
| V1 | V2 | Bản ghi schema cũ | V2 đọc đúng và áp dụng default có chủ đích |
| V2 | V1 | Bản ghi schema mở rộng | V1 tiếp tục hoạt động trong giới hạn tương thích đã cam kết |
| Event E1 | Consumer C2 | Message tồn trước rollout | C2 xử lý được hoặc từ chối có kiểm soát và có cảnh báo |
| Event E2 | Consumer C1 | Message mới | C1 đọc được hoặc hàng rào triển khai ngăn tổ hợp không hỗ trợ |
| Session V1 | Request V2 | Session còn hiệu lực | Người dùng không mất trạng thái và quyền không bị mở rộng |
| Cache V1 | Reader V2 | Giá trị cache cũ | V2 đọc được, chuyển đổi an toàn hoặc bỏ qua có kiểm soát |
| Worker W1 | Worker W2 | Cùng một loại job | Không xử lý trùng hoặc ghi đè trạng thái |
| Scheduler cũ | Scheduler mới | Lịch chạy chung | Không chạy tác vụ độc quyền nhiều lần |

Ma trận cần được điều chỉnh theo những tổ hợp thực tế có thể xuất hiện. Với mỗi ô, ghi rõ `supported`, `blocked by design` hoặc `not applicable`; không để trạng thái mơ hồ.

### 7.2. Kịch bản fault injection

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh |
|---|---|---|
| V1 và V2 ghi cùng bảng | Tạo request đồng thời qua hai phiên bản | Không mất cập nhật, không vi phạm constraint hoặc ghi đè sai |
| V2 ghi trường mới | Ghi dữ liệu mới trong khi V1 còn hoạt động | V1 đọc được hoặc tổ hợp bị chặn trước khi phát sinh dữ liệu không tương thích |
| V1 đọc event mới | Đưa event schema mới vào queue cũ | Consumer xử lý theo hợp đồng hoặc từ chối có kiểm soát; không âm thầm mất message |
| Worker khởi động lại giữa job | Dừng worker sau khi nhận job, trước khi hoàn tất | Lease hết hạn đúng, job được tiếp tục an toàn và tác động idempotent |
| Cache chứa định dạng cũ | Nạp cache V1 rồi chuyển traffic sang V2 | V2 đọc hoặc bỏ qua cache an toàn, không tạo tải đột biến vượt ngưỡng |
| Session được tạo bởi phiên bản khác | Tạo session V1 rồi gửi request tới V2 | Session hợp lệ được duy trì; session không hợp lệ bị xử lý an toàn |
| Rollback sau khi V2 ghi dữ liệu | Cho V2 ghi bản ghi mới rồi chuyển traffic về V1 trong môi trường thử | V1 không đọc sai dữ liệu; nếu không hỗ trợ, runbook ngăn rollback và chỉ rõ roll-forward |
| Migration đang chạy khi deploy | Ngắt tiến trình ở checkpoint | Migration tiếp tục hoặc dừng an toàn, không để schema ở trạng thái không xác định |
| Tỷ lệ lỗi tăng ở canary | Tiêm lỗi vào một endpoint của V2 | Canary tự dừng hoặc cảnh báo theo ngưỡng, lưu lượng không tiếp tục tăng |
| Phiên bản cũ không drain | Giữ request dài hoặc worker cũ đang xử lý | Quy trình drain có timeout và xử lý job đang chạy đúng cách |
| Cấu hình khác nhau giữa phiên bản | Cấp cấu hình không tương thích cho V1/V2 | Readiness hoặc kiểm tra cấu hình phát hiện trước khi nhận traffic |

### 7.3. Ví dụ: đổi schema trong rolling deployment

Giả sử V1 chỉ dùng `customer_name`; V2 chuyển sang `display_name`. Cả hai phiên bản cùng ghi vào database trong khoảng triển khai.

1. Triển khai migration expand để thêm `display_name` theo cách V1 vẫn chạy được.
2. Chạy kiểm thử V1 trên schema mới; xác minh insert, update, query và báo cáo cũ không lỗi.
3. Triển khai V2 với logic đọc `display_name`, fallback có kiểm soát sang `customer_name` khi dữ liệu chưa backfill.
4. Trong lúc V1 và V2 cùng chạy, tạo cập nhật từ cả hai phiên bản trên cùng tập dữ liệu; xác minh quy tắc dual-write hoặc nguồn dữ liệu có thẩm quyền.
5. Chạy backfill theo lô, dừng và khởi động lại job giữa chừng; xác minh checkpoint và idempotency.
6. Đối soát số bản ghi, giá trị và các trường hợp cập nhật đồng thời. Theo dõi tỷ lệ fallback để biết còn bao nhiêu dữ liệu chưa chuyển.
7. Chờ đến khi không còn V1, worker cũ hoặc client phụ thuộc trường cũ; xác minh qua inventory và telemetry.
8. Chỉ sau đó mới thực hiện contract để ngừng ghi và xóa trường cũ theo kế hoạch được phê duyệt.

Tiêu chí đạt gồm: cả hai phiên bản hoạt động trong giai đoạn hỗn hợp, không mất cập nhật, dữ liệu sau backfill nhất quán, rollback ứng dụng vẫn có đường an toàn và migration contract không chạy trước khi hết phụ thuộc cũ.

## 8. Quan sát và đo SLI/SLO trong rollout

Trong giai đoạn hỗn hợp, số liệu tổng hợp có thể che khuất lỗi chỉ xảy ra trên một phiên bản. Telemetry cần có chiều `service`, `version`, `deployment_id`, `region` và các chiều nghiệp vụ phù hợp. Tránh đưa ID người dùng hoặc dữ liệu nhạy cảm vào metric label có cardinality cao.

Các SLI hữu ích gồm:

- Tỷ lệ request thành công theo phiên bản và endpoint.
- p50, p95, p99 latency theo phiên bản.
- Tỷ lệ lỗi giao tiếp giữa các cặp phiên bản dịch vụ.
- Tỷ lệ deserialize lỗi, message retry, dead-letter và queue lag.
- Tỷ lệ giao dịch nghiệp vụ hoàn tất và số sai lệch đối soát.
- Tỷ lệ worker hoàn thành job, job bị xử lý lại và job quá hạn.
- Tỷ lệ session/cache fallback hoặc lỗi tương thích.
- Thời gian drain phiên bản cũ và thời gian hoàn tất backfill.

SLO nên được định nghĩa ở cấp dịch vụ và nghiệp vụ, sau đó phân tích theo phiên bản để tìm nguyên nhân. Ví dụ, nếu SLO request thành công là 99,9%, một canary có tỷ lệ lỗi cao hơn baseline có thể cần dừng dù tỷ lệ tổng thể vẫn chưa vượt ngưỡng do phần lớn traffic vẫn ở V1.

Không chỉ quan sát lỗi kỹ thuật. Một phiên bản có thể trả HTTP 200 nhưng ghi sai trạng thái đơn, tính sai giá hoặc phát event thiếu trường. Hãy kết hợp metric kỹ thuật với đối soát dữ liệu, synthetic transaction và kiểm tra bất biến nghiệp vụ.

## 9. RTO, RPO và bằng chứng phục hồi khi triển khai thất bại

Trong triển khai hỗn hợp, RTO và RPO phụ thuộc vào cách khôi phục ứng dụng và dữ liệu sau khi phát hành gây lỗi.

**RTO:** đo từ thời điểm kích hoạt quy trình phục hồi hoặc xác định rollout phải dừng đến khi dịch vụ đạt lại mức hoạt động đã định nghĩa. Ghi riêng thời gian phát hiện, quyết định, drain/đổi traffic, khởi động phiên bản ổn định, xử lý migration và xác minh nghiệp vụ. Điểm kết thúc phải bao gồm health check và giao dịch kiểm chứng, không chỉ là lúc deployment controller báo hoàn tất.

**RPO:** đo lượng dữ liệu hoặc giao dịch có nguy cơ mất khi quay lại phiên bản cũ hoặc khôi phục dữ liệu. Nếu V2 đã ghi dữ liệu theo schema mới, cần xác minh V1 có thể đọc dữ liệu đó. Nếu không, đánh giá khả năng chuyển đổi ngược hoặc khôi phục từ backup và log. Không được giả định rollback binary sẽ tự đưa database về trạng thái trước triển khai.

Bằng chứng phục hồi nên bao gồm:

- Phiên bản và image digest của từng instance trước, trong và sau rollout.
- Lịch sử migration, schema version và kết quả backfill/đối soát.
- Tỷ lệ traffic theo phiên bản, sự kiện chuyển traffic và thời điểm drain.
- Queue lag, message retry, dead-letter và trạng thái worker.
- Log quyết định rollback/roll-forward, người phê duyệt và lý do.
- Thời điểm giao dịch cuối cùng được xác nhận và dữ liệu sau phục hồi.
- Kết quả synthetic transaction, health check và bất biến nghiệp vụ.
- RTO/RPO thực tế so với mục tiêu và các ngoại lệ được chấp thuận.

Một lần diễn tập đạt yêu cầu khi dịch vụ trở lại mức hoạt động đã định nghĩa trong RTO, dữ liệu đáp ứng RPO, các phiên bản còn hoạt động tương thích với schema và giao thức hiện tại, và không có sai lệch nghiệp vụ chưa được giải quyết.

## 10. Lỗi thường gặp trong giai đoạn chuyển tiếp

- **Chỉ kiểm thử phiên bản mới sau khi rollout hoàn tất:** bỏ sót lỗi chỉ xuất hiện khi V1 và V2 cùng hoạt động.
- **Xóa cột ngay khi V2 đã chạy:** instance cũ hoặc worker cũ vẫn có thể truy cập cột đó.
- **Coi rollback là đổi image:** schema, dữ liệu, event, cache và session có thể đã thay đổi.
- **Không kiểm tra message tồn trong queue:** consumer mới có thể gặp event cũ sau khi rollout kết thúc.
- **Không gắn telemetry với version:** lỗi của canary bị chìm trong số liệu tổng hợp.
- **Bật feature flag trước khi mọi instance tương thích:** request có thể đến instance chưa hỗ trợ tính năng.
- **Backfill không idempotent:** job chạy lại có thể ghi đè dữ liệu mới hoặc tạo bản ghi trùng.
- **Không drain worker cũ:** hai phiên bản cùng thực hiện tác vụ độc quyền.
- **Dừng rollout theo cảm tính:** không có ngưỡng dựa trên SLO, baseline và bất biến dữ liệu.
- **Không kiểm thử phiên bản client cũ:** backend đã nâng cấp nhưng client ngoài hệ thống vẫn gửi hợp đồng cũ.

## 11. Quy trình thực hành trước, trong và sau rollout

Trước khi phát hành:

1. Liệt kê mọi phiên bản và thành phần có thể cùng tồn tại, bao gồm client, worker, scheduler và consumer.
2. Lập ma trận tương thích giữa API, event, schema, session, cache và cấu hình.
3. Phân loại migration theo khả năng rollback và thiết kế expand–migrate–contract.
4. Xác định ngưỡng canary, điều kiện dừng, rollback/roll-forward và người quyết định.
5. Chạy kiểm thử hợp đồng, dữ liệu cũ/mới, tải hỗn hợp, concurrency và fault injection.

Trong khi phát hành:

1. Triển khai theo từng đợt và xác minh readiness trước khi mở rộng.
2. Theo dõi SLI theo phiên bản, cặp dịch vụ, endpoint và giao dịch nghiệp vụ.
3. Kiểm tra queue lag, worker cũ, session/cache fallback và tiến độ backfill.
4. Dừng rollout khi vượt ngưỡng hoặc phát hiện vi phạm bất biến; ghi lại quyết định và bằng chứng.

Sau khi phát hành:

1. Xác nhận không còn instance, worker, client hoặc job cũ trước khi contract schema/giao thức.
2. Đối soát dữ liệu và theo dõi tỷ lệ fallback về trường hoặc event cũ.
3. Xóa feature flag và compatibility code theo kế hoạch có kiểm soát.
4. Lưu báo cáo RTO/RPO, lỗi phát hiện, kết quả phục hồi và bài học cho lần triển khai tiếp theo.

Nhiều phiên bản cùng tồn tại là trạng thái bình thường của một quy trình triển khai liên tục. Hệ thống đáng tin cậy khi từng phiên bản có thể cùng làm việc trong phạm vi tương thích đã xác định, dữ liệu và giao thức được chuyển đổi theo từng bước, lỗi được phát hiện theo đúng phiên bản, và nhóm vận hành có thể dừng hoặc phục hồi triển khai mà không làm mất tính nhất quán nghiệp vụ.
