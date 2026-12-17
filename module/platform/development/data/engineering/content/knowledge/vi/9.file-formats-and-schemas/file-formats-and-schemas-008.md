# Xử lý dữ liệu sai schema và chuyển vào vùng cách ly

Một dòng sai kiểu có thể làm cả lô không chạy được. Nhưng nếu pipeline âm thầm bỏ dòng đó hoặc đổi số tiền lỗi thành 0, tác vụ có thể báo thành công trong khi báo cáo thiếu hoặc sai dữ liệu. Vùng cách ly giúp tách dữ liệu chưa đủ điều kiện khỏi đường phục vụ, giữ bằng chứng và tạo đường xử lý lại có kiểm soát.

Cách ly không phải một thư mục để chuyển lỗi sang rồi quên. Nó là một phần của hợp đồng tiếp nhận, chất lượng, độ đầy đủ và vận hành. Cần biết tại sao dữ liệu bị chặn, tác động đến đầu ra nào, ai xử lý, khi nào được thử lại và làm thế nào để giải phóng mà không nhân sự kiện hay sửa mất bằng chứng nguồn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại lỗi đóng gói, phân tích cú pháp, schema, ngữ nghĩa và tham chiếu.
- Chọn đơn vị cách ly đúng: tệp, tài liệu, thực thể, phiên bản hay lô.
- Thiết kế metadata cách ly đủ để truy vết, đối soát và xử lý lại.
- Xác định điều kiện cho phép tiếp tục pipeline và điều kiện chặn công bố.
- Xây đường redrive có phiên bản, giữ raw và có tính lặp an toàn.
- Đo phần lỗi, tuổi hàng chờ và ảnh hưởng nghiệp vụ trong pipeline Spark, dbt, warehouse hoặc lakehouse cùng DataOps.

## 2. Cách ly bảo vệ những ranh giới nào?

Một luồng khái niệm:

```mermaid
flowchart LR
    S[Nguồn và phạm vi kỳ vọng] --> R[Tiếp nhận có metadata]
    R --> P[Phân tích cú pháp]
    P --> V[Kiểm tra schema và hợp đồng]
    V --> C[Dữ liệu đủ điều kiện]
    C --> B[Biến đổi và kiểm tra nghiệp vụ]
    B --> U[Đầu ra được công bố]
    P --> Q[(Vùng cách ly hạn chế)]
    V --> Q
    B --> Q
    Q --> D[Điều tra và quyết định xử lý]
    D --> X[Xử lý lại theo phiên bản quy tắc]
    X --> V
```

Không bắt buộc mỗi ô là một công cụ riêng. Điều cần rõ là dữ liệu nào đã được chấp nhận ở mỗi ranh giới và điều kiện nào còn chưa đạt.

### 2.1. Tiếp nhận thành công khác chấp nhận nghiệp vụ

Một payload có thể đã được lưu bền vững vào raw và nguồn đã được ghi nhận tiến độ, nhưng chưa được phép tham gia chỉ tiêu. Hai trạng thái phải được phân biệt.

Cách ly có thể giúp tiếp nhận tiếp tục khi gặp một bản ghi lỗi, nếu hệ thống đã giữ đủ dữ liệu và hợp đồng cho phép. Nó không tự cho phép báo cáo được gắn nhãn đầy đủ khi còn phần chưa xử lý.

### 2.2. Không phải mọi vấn đề nên gọi là sai schema

Một timestamp không đọc được là vấn đề khác với một timestamp đúng kiểu nhưng ở tương lai ngoài hợp đồng. Mã khách chưa có ở dimension cũng khác với payment_id sai định dạng.

Phân loại đúng giúp giao việc và chọn phản ứng: sửa parser, cập nhật schema được xác nhận, chờ tham chiếu hay xử lý chất lượng nguồn.

## 3. Phân loại lỗi theo tầng

| Tầng | Ví dụ | Đơn vị có thể bị ảnh hưởng |
|---|---|---|
| Đóng gói/truyền nhận | Tệp nén hỏng, encoding không đọc được, thiếu phần của bộ tệp | Tệp hoặc lô, có thể chưa xác định từng bản ghi |
| Cú pháp | JSON thiếu dấu ngoặc, CSV quote không đóng | Tài liệu hoặc nhiều dòng vật lý tùy đóng gói |
| Hình dạng/schema | Gốc phải là object nhưng là array, quantity là string thay number | Tài liệu hoặc thực thể theo hợp đồng |
| Phiên bản hợp đồng | schema_version chưa được hỗ trợ | Tập tài liệu/nguồn thuộc phiên bản đó |
| Phạm vi giá trị | Tiền âm khi không cho phép, số vượt giới hạn | Bản ghi hoặc thực thể |
| Ngữ nghĩa liên trường | SUCCEEDED nhưng không có paid_at, ngày kết thúc trước ngày bắt đầu | Bản ghi/thực thể |
| Danh tính/phiên bản | Cùng event ID và version nhưng nội dung khác nhau | Cả nhóm xung đột, không chỉ dòng cuối |
| Tham chiếu | Mã sản phẩm lạ, thiếu phiên bản khách lịch sử | Fact cần phân giải và đầu ra theo chiều |
| Phạm vi nghiệp vụ | Một nguồn chỉ được nhận VND nhưng gửi tiền tệ khác | Bản ghi hoặc phạm vi theo chính sách |
| Đầy đủ nguồn | Manifest thiếu tệp, mất một khoảng thay đổi | Cả phạm vi được cam kết, không chỉ các dòng đã đến |

Không chuyển lỗi hệ thống như hết bộ nhớ hoặc storage không truy cập được thành “dữ liệu sai schema” để bỏ qua. Đó có thể là lỗi hạ tầng/tài nguyên cần retry hoặc phục hồi, không phải lý do loại các bản ghi hợp lệ.

## 4. Chọn đơn vị cách ly

### 4.1. Một dòng vật lý không luôn là một bản ghi

CSV có thể có trường chứa newline. JSON có thể là một tài liệu nhiều dòng hoặc một mảng tài liệu. Một container nhị phân có thể có khối và cấu trúc phụ thuộc.

Nếu parser không xác định được ranh giới bản ghi, cách ly một dòng rồi đọc tiếp có thể tách sai các phần còn lại. Có thể cần chặn/cách ly cả tài liệu, khối hoặc tệp theo khả năng format và công cụ.

Không giả định parser luôn phục hồi được phần sau lỗi cú pháp. Cần kiểm chứng đúng loại đóng gói, compression và cấu hình.

### 4.2. Thực thể cha/con cần hợp đồng nhất quán

Một đơn có năm dòng hàng nhưng một dòng sai số lượng. Nếu bỏ dòng đó rồi công bố tổng bốn dòng như giá trị đơn đầy đủ, dữ liệu bị hiểu sai.

Có thể chọn:

- Chặn toàn đơn cho chỉ tiêu cần đầy đủ.
- Công bố phần hợp lệ với trạng thái một phần, nếu được nghiệp vụ cho phép.
- Tách đầu ra kiểm tra chi tiết khỏi đầu ra chính thức của đơn.

Quyết định phải nêu trong hợp đồng. Cách ly theo dòng con không tự chứng minh cha đủ điều kiện công bố.

### 4.3. Xung đột cần giữ đủ nhóm liên quan

Hai tài liệu có cùng khóa/phiên bản nhưng khác tiền không nên được giải quyết bằng “lấy dòng nhận cuối”. Giữ đủ provenance để xác định cả hai nội dung và nguồn quyết định đúng.

Nếu dữ liệu nguồn có phiên bản mới nhất bị lỗi, không tự chọn phiên bản cũ hợp lệ rồi gọi đó là trạng thái hiện hành chính xác. Có thể tiếp tục phục vụ một phiên bản trước theo chính sách, nhưng phải nói rõ độ mới và tình trạng cập nhật bị chặn.

### 4.4. Có lỗi phải chặn cả phạm vi

Nếu không biết tệp nguồn đã đủ, hoặc schema mới có thể đổi đơn vị tiền cho mọi dòng, chỉ bỏ vài bản ghi nhìn lạ có thể không đủ bảo vệ đầu ra.

Hợp đồng nên xác định lỗi nào chặn cả nguồn/lô/sản phẩm, lỗi nào cho phép tiến trình tiếp nhận tiếp tục và lỗi nào cho công bố tạm. Không chỉ dựa vào số lỗi ít hay nhiều; một lỗi đơn vị có thể ảnh hưởng rất lớn.

## 5. Thiết kế bản ghi cách ly có thể vận hành

### 5.1. Giữ danh tính tiếp nhận ngay cả khi payload chưa đọc được

Một JSON hỏng có thể không lấy được event_id. Cần định danh tiếp nhận ngoài payload, chẳng hạn một ingest ID, object key và phạm vi byte/bản ghi khi xác định được, hoặc vị trí nguồn tương ứng.

Không tự sinh payment_id nghiệp vụ rồi dùng nó như dữ kiện của nguồn. ID tiếp nhận phục vụ truy vết, không biến tài liệu sai thành một payment hợp lệ.

### 5.2. Metadata tham khảo

```text
quarantine_record_id hoặc khóa ổn định của trường hợp lỗi
ingest_id, source_system, source_object
batch_id hoặc source_position theo khả năng nguồn
raw_reference và payload_version/định danh tương ứng
event_id/business_key/source_version nếu đã đọc được đáng tin
schema_version được khai báo và phiên bản quy tắc kiểm tra
validation_stage, reason_codes, field_paths
first_seen_at, last_attempt_at, attempt_count
status, owner, due_at nếu có
resolution_type, resolved_at, replacement_reference nếu có
redrive_run_id và output_reference khi được giải phóng
```

Không phải mọi trường đều áp dụng. Cần ghi UNKNOWN/không có dữ kiện theo quy ước, không điền giá trị giả để đủ cột.

### 5.3. Tham chiếu raw hay sao chép payload?

Tham chiếu tới raw giảm một số bản sao và giúp giữ dữ kiện gốc. Nhưng raw phải còn trong thời hạn và có quyền phù hợp khi người xử lý cần dùng.

Sao chép payload có thể cần trong một số đường cách ly độc lập, nhưng làm tăng nơi lưu dữ liệu nhạy cảm, vòng đời và khả năng lệch với nguồn. Phải xác định bản nào là bằng chứng và quan hệ giữa chúng.

Không chỉ giữ một thông điệp lỗi “cast failed” mà mất vị trí đầu vào. Ngược lại, không cần in toàn bộ payload vào log chung để có thể tìm lại nó.

### 5.4. Mã lỗi cần ổn định, thông báo cần có ích

Ví dụ:

```text
PARSE_INVALID_JSON
SCHEMA_VERSION_UNSUPPORTED
FIELD_WRONG_TYPE
VALUE_OUT_OF_RANGE
CROSS_FIELD_INCONSISTENT
REFERENCE_NOT_READY
KEY_VERSION_CONFLICT
CURRENCY_OUT_OF_SCOPE
```

Mã giúp tổng hợp/định tuyến; thông báo và field path giúp điều tra. Đừng dùng chuỗi exception thay đổi theo thư viện làm danh mục lỗi nghiệp vụ duy nhất.

Một tài liệu có thể có nhiều lỗi. Có thể lưu nhiều reason code hoặc một lỗi chính cùng bảng chi tiết; tránh để ưu tiên hiển thị lỗi làm mất thông tin cần xử lý.

## 6. Trạng thái và quyền sở hữu của hàng cách ly

Một vòng đời khái niệm:

```text
OPEN
→ INVESTIGATING
→ WAITING_FOR_SOURCE hoặc WAITING_FOR_REFERENCE
→ READY_FOR_REDRIVE
→ REPROCESSED và xác minh đầu ra
```

Các nhánh khác có thể là:

```text
SUPERSEDED_BY_SOURCE_VERSION
ACCEPTED_EXCEPTION theo phạm vi có chủ sở hữu
OUT_OF_SCOPE theo quyết định đã ghi
EXPIRED/DELETED theo chính sách vòng đời
```

Tên trạng thái tùy hệ thống. “Đã đóng” phải nói được dữ liệu đã vào đầu ra, bị thay bởi bản mới, được xác nhận ngoài phạm vi hay đã hết thời hạn. Xóa bản ghi lỗi không đồng nghĩa lỗi nghiệp vụ đã được sửa.

### 6.1. Ai chịu trách nhiệm?

| Loại vấn đề | Trách nhiệm thường cần phối hợp |
|---|---|
| Parser/schema implementation | Kỹ sư dữ liệu và chủ sở hữu hợp đồng |
| Nguồn gửi dữ liệu sai | Nhóm nguồn và người sở hữu dữ kiện |
| Thiếu tham chiếu | Chủ sở hữu danh mục/dimension và pipeline liên quan |
| Quy tắc nghiệp vụ chưa rõ | Chủ sở hữu nghiệp vụ cùng nhóm dữ liệu |
| Quyền/vòng đời | Chủ sở hữu dữ liệu và nhóm nền tảng/quản trị phù hợp |
| Redrive và công bố | Nhóm vận hành pipeline và người chịu trách nhiệm sản phẩm |

Công cụ có thể phát hiện lỗi nhưng không tự quyết định ý nghĩa đúng của một mã hay số tiền. Một hàng chờ không có owner dễ trở thành dữ liệu bị bỏ quên.

### 6.2. Deadline theo hậu quả đầu ra

Tuổi hàng chờ cần so với độ mới, hạn báo cáo và khả năng đọc lại nguồn. Một nguồn chỉ giữ 7 ngày nhưng raw/cách ly cũng bị xóa trước khi điều tra xong có thể làm mất đường sửa.

Không kéo dài mọi payload vô hạn để tránh vấn đề đó. Cần thời hạn và quy trình xử lý phù hợp, cùng trạng thái ngoại lệ có căn cứ khi cần.

## 7. Tình huống xuyên suốt: tám lần tiếp nhận

Đây là dữ liệu học tập giả định. Đầu ra chỉ chấp nhận payment thuộc nguồn SHOP_A, tiền **VND nguyên không âm**. Schema 1 được hỗ trợ; schema 2 ban đầu chưa được xác nhận. Mỗi event_id định danh một payment, source_version tăng đáng tin theo payment.

### 7.1. Đầu vào lô B1

Manifest nguồn xác nhận có tám thông điệp trong lô. Nó xác nhận số thông điệp, không cung cấp tổng tiền đầy đủ hay một tập payment đã đọc được từ mọi payload.

| ingest_id | Nội dung nhận được | Quyết định ban đầu |
|---|---|---|
| I1 | E1 v1, schema 1, VND 100000 | Chấp nhận |
| I2 | E2 v1, schema 1, VND 200000 | Chấp nhận |
| I3 | E2 v1, cùng nội dung nghiệp vụ I2 | Gửi lại, không tạo payment thứ hai |
| I4 | E3 v1, schema 1, amount là string `bad` | Cách ly sai kiểu |
| I5 | E4 v1, schema 1, currency USD | Cách ly ngoài phạm vi tiền tệ |
| I6 | E5 v1, schema 2, amount 70000 theo trường nguồn | Cách ly phiên bản chưa hỗ trợ; chưa tự diễn giải tiền |
| I7 | E6 v1, schema 1, VND 50000, region vắng hợp lệ | Chấp nhận |
| I8 | JSON sai cú pháp, chưa lấy được event_id | Cách ly tài liệu, giữ ingest ID và raw reference |

Giả sử hợp đồng schema 1 cho phép region vắng mặt và không cần nó để tính tiền. I7 không phải lỗi chỉ vì có một trường optional thiếu.

### 7.2. Đối soát lần xử lý đầu

```text
Lần nhận raw: 8
Lần nhận dẫn đến payment được chấp nhận: 3 — I1/I2/I7
Lần gửi lại đã nhận diện: 1 — I3
Lần nhận đang cách ly: 4 — I4/I5/I6/I8
Kiểm tra bảo toàn lần nhận: 3 + 1 + 4 = 8
```

Tập payment đủ điều kiện là E1/E2/E6, tổng **350000 VND**. Không cộng USD của E4 hoặc giả định amount của schema 2 có cùng đơn vị.

Không thể gọi 350000 là tổng tiền đầy đủ của mọi thông điệp: I8 chưa có danh tính/ngữ nghĩa, I4 chưa có số tiền hợp lệ, I5 ngoài phạm vi và I6 chưa được diễn giải theo hợp đồng đã xác nhận.

### 7.3. Trạng thái công bố

Giả sử báo cáo chính thức của kỳ cần xử lý mọi dữ kiện thuộc phạm vi đã được nguồn xác nhận và không còn lỗi ảnh hưởng. B1 chưa đủ căn cứ công bố chính thức.

Nếu có chính sách bản tạm, có thể hiển thị 350000 là phần đủ điều kiện, số thông điệp cách ly và nguồn/kỳ liên quan. Không gọi tỷ lệ `3 / 8` là độ đầy đủ payment: mẫu số 8 là thông điệp, có cả gửi lại và tài liệu chưa biết danh tính.

Tỷ lệ cách ly `4 / 8 = 50%` là phép đo theo lần nhận trong lô này, không phải tỷ lệ tiền hoặc tỷ lệ payment nghiệp vụ bị sai.

## 8. Giải quyết lỗi bằng bản nguồn mới và redrive

### 8.1. Nguồn hiệu chỉnh E3

Trong lô B2, nguồn gửi I9:

```text
E3, source_version 2, schema 1, currency VND, amount 150000
```

Hợp đồng xác nhận version 2 thay phiên bản 1 của cùng payment. I9 được chấp nhận, tổng phần đủ điều kiện tăng lên **500000**.

Không sửa payload I4 từ `bad` thành 150000 để làm raw trông sạch. Giữ I4 cùng lỗi cũ và đánh dấu quan hệ `SUPERSEDED_BY_SOURCE_VERSION` tới I9 theo metadata phù hợp.

E3 hiện hành là version 2. Không tiếp tục xem I4 như một payment hiện hành thiếu tiền cần cộng thêm sau này. Lịch sử lỗi có vòng đời riêng.

### 8.2. Xác nhận schema 2 rồi xử lý lại I6

Chủ sở hữu nguồn/hợp đồng xác nhận schema 2 của I6 biểu diễn VND nguyên và những trường cần thiết tương thích với mô hình đích trong phạm vi bài. Nhóm cập nhật parser/quy tắc có phiên bản và kiểm tra fixture trước khi redrive.

I6 được xử lý lại từ dữ kiện gốc, E5 v1 được chấp nhận với 70000. Tổng phần đủ điều kiện thành **570000**.

Việc thử lại cùng payload sau khi có quy tắc mới là redrive. Nó khác với nguồn gửi một phiên bản mới như I9. Cả hai cần provenance rõ để người vận hành biết dữ liệu đã được giải quyết bằng đường nào.

### 8.3. Những phần chưa giải quyết

- I5 vẫn ngoài phạm vi VND; không tự gán tỷ giá hoặc đổi ký hiệu USD thành VND.
- I8 vẫn chưa đọc được; không tự đoán event_id hoặc amount.
- I3 vẫn là gửi lại của E2, không phát sinh payment mới khi redrive các mục khác.

Raw sau B2 có **9 lần nhận**. Payment hiện hành đủ điều kiện gồm E1/E2/E3/E5/E6: **5 payment**, tổng **570000**.

Hàng cách ly ban đầu có bốn trường hợp: một được thay bởi nguồn mới, một được redrive thành công và hai còn mở. Không dùng “còn hai” để xóa lịch sử rằng từng có bốn trường hợp và những phiên bản quy tắc nào đã giải quyết chúng.

### 8.4. Chạy lại phải giữ kết quả

Redrive I6 lần nữa hoặc chạy lại B2 không được tạo E5/E3 hiện hành thứ hai. Tập khóa vẫn năm payment và tổng vẫn 570000 trong phạm vi đã mô tả.

Nếu một phiên bản mới hơn của E5 đã được áp dụng sau đó, redrive I6 cũ không được ghi đè nó. Cần quy tắc source_version và concurrency, không chỉ một cờ `processed=true` ở hàng cách ly.

## 9. Redrive cần một kế hoạch, không chỉ nút retry

### 9.1. Chọn tập dữ liệu có lý do

Một lần redrive nên có:

```text
redrive_run_id
query/phạm vi chọn quarantine record
lý do và loại giải quyết
phiên bản parser/schema/quy tắc
đầu vào raw hoặc bản nguồn thay thế
mốc/version đích trước xử lý khi cần
khóa và kỳ đầu ra có thể ảnh hưởng
điều kiện kiểm tra/công bố
chủ sở hữu và kết quả
```

Không chọn toàn bộ hàng lỗi chỉ vì vừa có một bản code mới. Lỗi chưa được sửa sẽ tiếp tục tiêu thụ tài nguyên; một số nhóm có semantics khác có thể bị diễn giải sai.

### 9.2. Giữ nguyên dữ kiện và version quy tắc

Một lỗi parser có thể được sửa bằng code. Một số tiền nguồn sai cần nguồn có thẩm quyền hoặc quy trình điều chỉnh được xác định. Không dùng redrive như nơi sửa tay payload không có dấu vết.

Nếu có hiệu chỉnh thủ công hợp lệ, mô hình hóa căn cứ, phạm vi, người chịu trách nhiệm, phiên bản và quan hệ với nguồn; không âm thầm ghi đè raw.

### 9.3. Tính lặp an toàn và cập nhật hiện hành

Dùng khóa sự kiện/thực thể và phiên bản đúng, cùng cách ghi tương thích. Append mọi kết quả redrive vào fact đang được cộng sẽ tạo trùng nếu một mục đã thành công nhưng trạng thái hàng cách ly chưa kịp cập nhật.

Có thể cần staging, merge theo phiên bản, điều kiện commit, operation ID hoặc cơ chế đối soát phù hợp với nền tảng. Không mặc định run ID trong log đã tạo idempotency.

### 9.4. Dừng giữa các bước là tình huống cần thử

Ví dụ đầu ra E5 đã commit nhưng cập nhật trạng thái I6 thất bại. Lần sau vẫn thấy I6 OPEN. Nếu chỉ dựa vào trạng thái hàng cách ly để quyết định append, E5 có thể bị nhân.

Kế hoạch phục hồi cần xác minh hiệu ứng đích theo khóa/phiên bản hoặc metadata thao tác. Không suy timeout đồng nghĩa chưa có commit; cũng không đánh dấu RESOLVED trước khi đầu ra đủ điều kiện bền vững.

### 9.5. Phạm vi ngày cần tính lại

Một payload được redrive hôm nay có thể thuộc ngày nghiệp vụ cũ. Cần cập nhật fact, các phân vùng tổng hợp và nhóm liên quan theo thời gian nghiệp vụ, không chỉ ngày chạy lại.

Nếu gắn dimension lịch sử, lookup cần đúng thời điểm và danh tính. Có thành viên hiện tại không tự giải quyết một fact quá khứ thiếu phiên bản.

## 10. Checkpoint, tiến độ nguồn và poison record

### 10.1. Không để một bản ghi lỗi chặn vô hạn mà không quyết định

Một bản ghi luôn thất bại ở cùng bước có thể khiến pipeline retry liên tục và không tiến lên. Cần phân biệt lỗi tạm thời với dữ liệu không thể xử lý bằng quy tắc hiện tại.

Nếu hợp đồng cho phép, có thể lưu lỗi bền vững, ghi nhận trạng thái và tiến độ nguồn để phần còn lại tiếp tục, đồng thời giữ đường redrive. Nhưng chỉ được làm sau khi bảo đảm không mất dữ liệu khi lỗi giữa ghi cách ly và lưu checkpoint.

### 10.2. Tiến độ tiếp nhận không phải tiến độ sử dụng

Nguồn đã được đọc tới vị trí X không nghĩa mọi bản ghi tới X đã vào bảng nghiệp vụ. Cần hai lớp trạng thái hoặc bằng chứng đủ để biết phần nào còn cách ly/chờ.

Không báo “đã xử lý hết” chỉ từ checkpoint cao nhất. Với dữ liệu bị thiếu hoàn toàn trước tiếp nhận, cũng cần manifest/tập nguồn hoặc cơ chế đối soát; vùng cách ly không chứa những gì chưa bao giờ đến.

### 10.3. Phối hợp ghi lỗi và checkpoint

Hai tình huống rủi ro:

```text
Lưu checkpoint trước, ghi cách ly thất bại → có thể bỏ mất payload lỗi
Ghi cách ly trước, checkpoint thất bại → lần sau có thể nhận lại cùng lỗi
```

Cần cách ghi có khóa ổn định và khả năng phục hồi phù hợp để trạng thái thứ hai không tạo vô hạn bản sao còn trạng thái thứ nhất không làm mất dữ kiện. Giao dịch một bảng không tự bao phủ nguồn, raw, hàng cách ly và checkpoint ở hệ thống khác.

Không chuyển một bảo đảm “đúng một lần” của công cụ thành bảo đảm toàn chuỗi nếu chưa xác định các ranh giới này.

## 11. Thiết kế kiểm tra schema có kiểm soát

### 11.1. Tách cú pháp, kiểu và quy tắc

Parser thành công chỉ cho biết dữ liệu đọc được theo cú pháp/cấu trúc được hỗ trợ. Một số tiền âm, mã ngoài phạm vi hoặc trạng thái không nhất quán vẫn cần kiểm tra tiếp.

Đừng dùng một exception handler chung cho mọi lỗi rồi đặt mã `BAD_SCHEMA`. Giữ giai đoạn phát hiện và nguyên nhân để giảm thời gian điều tra.

### 11.2. Quy tắc theo phiên bản

Một trường optional ở schema 1 có thể bắt buộc ở schema 2; một cấu trúc array có thể thay đổi ý nghĩa. Cần chọn validator theo hợp đồng khai báo và phát hiện phiên bản không hỗ trợ.

Không tự thử lần lượt mọi schema rồi nhận schema nào parse được nếu điều đó có thể diễn giải sai payload. Cách suy đoán, nếu được dùng ở một ranh giới cụ thể, phải có quy tắc và giới hạn được xác nhận.

### 11.3. Chuyển kiểu an toàn phải giữ chỉ báo lỗi

Nếu engine có hàm trả NULL khi cast thất bại, giữ cờ trạng thái. NULL nguồn hợp lệ, trường thiếu và cast lỗi có thể cần phản ứng khác nhau.

Không bảo vệ cast nguy hiểm chỉ bằng giả định WHERE luôn thực hiện trước biểu thức. Dùng cơ chế chuyển an toàn hoặc biểu thức được engine hỗ trợ với semantics rõ, rồi kiểm chứng trên fixture đúng môi trường.

### 11.4. Nhiều lỗi cần cách ưu tiên nhưng không được che

Có thể kiểm tra cấu trúc trước để tránh những phép tính không an toàn, sau đó kiểm tra đầy đủ những điều có thể đánh giá. Một bản ghi lỗi kiểu amount có thể chưa kiểm tra được phạm vi tiền; cần ghi “chưa đánh giá” thay vì báo phạm vi hợp lệ.

Khi một lỗi được sửa, redrive chạy lại các điều kiện cần thiết, không chỉ tắt cờ lỗi cũ. Một lỗi trước đó có thể từng che một lỗi khác.

## 12. Bảo mật, lưu giữ và dọn vùng cách ly

### 12.1. Payload lỗi có thể nhạy cảm như nguồn

Dữ liệu lỗi có thể chứa thông tin cá nhân, token hoặc trường mới chưa được phép thu thập. Không mở quyền rộng cho mọi kỹ sư chỉ vì mục tiêu điều tra.

Danh tính vận hành thường chỉ cần metadata/mã lỗi; quyền đọc payload chi tiết có thể theo phạm vi riêng. Mã hóa khi lưu/truyền không thay thế quyền đọc hoặc xuất.

### 12.2. Thời hạn theo mục đích xử lý

Cần biết giữ đến khi nào, mốc tính từ lúc nhận hay từ lúc giải quyết, ngoại lệ nào được phép và điều gì còn cần cho kiểm toán/đối soát.

Một hàng lỗi hết hạn có thể được xóa theo chính sách, nhưng trạng thái nghiệp vụ phải phản ánh nó chưa được đưa vào đầu ra. Không để biểu đồ lỗi giảm vì xóa quá hạn rồi kết luận chất lượng nguồn đã cải thiện.

Raw, bản sao payload, log, bảng kết quả kiểm tra và backup cần vòng đời phối hợp. Backfill/redrive sau yêu cầu xóa không được tự đưa dữ liệu bị loại theo quyết định còn hiệu lực trở lại đường phục vụ.

### 12.3. Dữ liệu thực hành và sự cố

Dùng dữ liệu tổng hợp để tái hiện lỗi khi đủ mục tiêu. Nếu cần một mẫu nguồn thật trong phạm vi được phép, giữ tối thiểu trường và quyền cần thiết.

Không dán payload hạn chế vào mô tả lỗi công khai hoặc notebook được chia sẻ rộng. Có thể dùng raw reference và mã lỗi để người có quyền tìm lại.

## 13. Phối hợp Spark, dbt, điều phối và DataOps

### 13.1. Spark: chế độ parser không thay hợp đồng

Spark có các khả năng đọc dữ liệu và xử lý bản ghi không hợp lệ tùy nguồn, phiên bản và cấu hình. Cần kiểm chứng trường nào bị chuyển NULL, đơn vị lỗi nào được giữ và những trường hợp nào làm cả tác vụ thất bại.

Schema inference từ mẫu không đủ cho vận hành nếu nguồn có biến thể hiếm. Định nghĩa schema/hợp đồng rõ, ghi trạng thái parse/schema và đối soát count trước/sau.

Một đường ghi dữ liệu đúng và một đường ghi cách ly có thể không thuộc cùng transaction. Cần thiết kế khóa/commit/checkpoint và thử lỗi giữa hai đường thay vì coi hai lệnh ghi thành công riêng lẻ là đủ.

### 13.2. dbt: kiểm tra mô hình khác phân tích cú pháp nguồn

Trên engine được hỗ trợ, dbt có thể tổ chức mô hình và các kiểm tra khóa, quan hệ, điều kiện hoặc đối soát. Dữ liệu sai cú pháp có thể cần được giữ/cách ly trước khi engine tạo được bảng nguồn.

Kết quả kiểm tra ghi ra các dòng vi phạm cũng là một vùng dữ liệu cần quyền và vòng đời. Không tự mở quyền payload vì nó được tạo bởi kiểm tra.

Một kiểm tra sau khi bảng đã phục vụ có thể phát hiện lỗi, nhưng chưa chắc ngăn người dùng sử dụng lỗi trước đó. Với đầu ra quan trọng, đặt cổng kiểm tra/công bố phù hợp.

### 13.3. Lakehouse: cách ly không bỏ qua giao thức bảng

Vùng lỗi có thể dùng tệp hoặc bảng theo nhu cầu. Nếu dùng bảng có transaction/snapshot, ghi và dọn qua cơ chế tương thích; không sửa trực tiếp tệp để đánh dấu một record đã giải quyết.

Nhiều engine cần thống nhất kiểu, null, phiên bản và khả năng đọc/ghi. Đọc được cùng tệp dạng cột không tự tạo cùng semantics hoặc cùng quyền.

### 13.4. Điều phối và DataOps

Bộ điều phối có thể định tuyến lỗi, giới hạn retry, chạy redrive và kiểm tra đầu ra. Cần truyền run/scope, phiên bản quy tắc và trạng thái kỳ dữ liệu, không chỉ tên job.

DataOps quản lý schema, code, cấu hình validator, mã lỗi, ngưỡng và bằng chứng triển khai. Thay quy tắc để chấp nhận dữ liệu phải có ý nghĩa được xác nhận; không nới validator chỉ để giảm số lỗi.

Lineage nên nối đầu ra được giải phóng về raw/source version, redrive run và quy tắc đã dùng. Khi một validator sai, có thể tìm phạm vi cần xử lý lại thay vì quét toàn lake theo phỏng đoán.

## 14. Chỉ số và cổng công bố

| Chỉ số | Câu hỏi trả lời |
|---|---|
| Lần nhận theo nguồn/lô | Đã nhận đúng phạm vi vật lý kỳ vọng chưa? |
| Accepted/duplicate/quarantined theo lần nhận | Mọi lần nhận đã có trạng thái được giải thích chưa? |
| Thực thể/phiên bản hiện hành đủ điều kiện | Có bao nhiêu dữ kiện nghiệp vụ có thể dùng? |
| Lỗi theo reason/schema/field | Nguồn hoặc thay đổi nào gây vấn đề? |
| Tuổi OPEN p95/max và số quá hạn | Vấn đề nào bị bỏ quên hoặc không thể giải quyết kịp? |
| Redrive thành công/thất bại và tái lỗi | Quy tắc sửa có thật sự giải quyết nguyên nhân không? |
| Kỳ/nguồn/chỉ tiêu bị ảnh hưởng | Người dùng nào đang nhận dữ liệu một phần? |
| Tiền đã biết bị cách ly | Quy mô tiền có thể đo được; không gán tiền unknown bằng 0 |
| Tỷ lệ công bố đạt hợp đồng | Đầu ra dùng được đúng hạn và mức chất lượng không? |

Mỗi chỉ số cần grain và mẫu số. Không cộng số thông điệp với số payment, không coi mọi hàng cách ly là một payment độc lập, không lấy tổng phần tiền đọc được để ước lượng chắc chắn tổng thật.

Cổng công bố nên gắn các điều kiện cụ thể: nguồn đủ, không lỗi nghiêm trọng chưa giải quyết, tỷ lệ/phạm vi tạm được phép, tổng đối soát và quyền/trạng thái hiển thị. Một thông báo cảnh báo không thay cổng khi hợp đồng cần chặn dữ liệu sai.

## 15. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| JSON hỏng trước event_id | Vẫn truy được bằng ingest ID/raw, không bịa khóa nghiệp vụ |
| CSV có newline trong trường lỗi | Không tách sai các dòng tiếp theo như bản ghi độc lập |
| Trường optional thiếu | Không cách ly sai dữ liệu hợp lệ |
| Cast lỗi trả NULL | Giữ khác biệt với null hợp lệ và không default ngầm |
| Một dòng hàng sai trong đơn | Không công bố tổng đơn thiếu dưới nhãn đầy đủ |
| Cùng event/version khác nội dung | Giữ xung đột, không chọn ngẫu nhiên |
| Bản nguồn mới thay bản lỗi | Hiện hành đúng, lịch sử lỗi còn giải thích được |
| Redrive cùng payload hai lần | Không nhân fact hoặc ghi đè version mới hơn |
| Đích đã commit, trạng thái lỗi chưa cập nhật | Phục hồi xác minh hiệu ứng, không append lặp |
| Checkpoint ghi sai thứ tự | Không mất payload lỗi, có đường nhận lại an toàn |
| Bản ghi lỗi đến muộn | Cập nhật đúng kỳ nghiệp vụ khi giải phóng |
| Hết hạn payload/redrive | Tôn trọng vòng đời và không báo đã sửa chỉ vì lỗi không còn lưu |

Mỗi ca cần dữ liệu đầu vào, trạng thái trước, kỳ vọng và cách khởi tạo lại. Dùng môi trường có phạm vi rõ; không thử xóa/sửa trên dữ liệu phục vụ ngoài kế hoạch được phép.

## 16. Bài tập tự kiểm tra

### Bài 1: Chọn đúng đơn vị lỗi

Một CSV cho phép newline trong trường được quote. Parser gặp quote không đóng và không chắc ranh giới bản ghi tiếp theo. Nhóm định bỏ một dòng vật lý rồi đọc tiếp như không có gì.

Vì sao chưa đủ an toàn? Cần xác minh khả năng phục hồi của parser và chọn đơn vị cách ly nào trước khi công bố?

### Bài 2: Tính trạng thái B1

Dùng tám lần nhận của bài. Có bao nhiêu lần nhận accepted, duplicate và quarantined? Tập payment đủ điều kiện và tổng tiền là gì?

Vì sao 3/8 không phải độ đầy đủ payment và 50% cách ly không phải 50% số tiền?

### Bài 3: Bản nguồn mới và redrive

Sau I9, E3 version 2 = 150000 được chấp nhận. Sau đó I6 được redrive theo schema 2 đã xác nhận, E5 = 70000 được chấp nhận.

Raw có bao nhiêu lần nhận? Hiện hành đủ điều kiện có bao nhiêu payment, tổng bao nhiêu? Trạng thái I4/I6/I5/I8 khác nhau thế nào?

### Bài 4: Retry sau trạng thái chưa rõ

E5 đã được commit vào fact nhưng cập nhật trạng thái I6 lỗi. Lần redrive sau vẫn thấy I6 OPEN.

Nếu append lại, điều gì có thể sai? Cần khóa, phiên bản và bằng chứng commit nào để phục hồi? Vì sao chỉ dùng cờ OPEN/RESOLVED chưa đủ?

### Bài 5: Cách ly và độ đầy đủ

Pipeline chuyển mọi dòng lỗi sang vùng cách ly, rồi kiểm tra không có lỗi trên những dòng còn lại và báo 100% đầy đủ.

Đang thiếu mẫu số và trạng thái nào? Hãy mô tả cách công bố tạm hoặc chặn đầu ra mà vẫn cho phép tiếp nhận phần hợp lệ nếu hợp đồng cho phép.

### Bài 6: Xóa hàng lỗi quá hạn

Một payload lỗi bị xóa theo chính sách lưu giữ trước khi được sửa. Dashboard thấy số lỗi OPEN giảm.

Có được kết luận chất lượng cải thiện không? Cần ghi trạng thái kết thúc và ảnh hưởng nghiệp vụ nào? Backfill từ một bản raw cũ phải tôn trọng điều gì?

## 17. Gợi ý tự đối chiếu

**Bài 1:** Dòng vật lý không luôn là một record; bỏ một dòng có thể làm parser lệch toàn phần sau. Cần hiểu dialect/đóng gói, cách parser xác định ranh giới và khả năng thu hồi lỗi. Có thể phải cách ly/chặn cả tài liệu/tệp hoặc phạm vi đáng tin, đối soát số bản ghi trước khi coi phần còn lại đủ điều kiện.

**Bài 2:** Có ba accepted, một duplicate và bốn quarantined; tổng là tám lần nhận. Payment đủ điều kiện E1/E2/E6, tổng 350000 VND. Mẫu số tám là thông điệp có gửi lại/tài liệu chưa đọc được, không phải tập payment duy nhất. Phần lỗi có tiền chưa biết/ngoài phạm vi nên tỷ lệ count không thành tỷ lệ tiền.

**Bài 3:** Raw có chín lần nhận. Năm payment E1/E2/E3/E5/E6, tổng 570000. I4 được nguồn version 2 thay thế, I6 redrive thành công bằng quy tắc mới, I5 còn ngoài phạm vi tiền tệ, I8 còn lỗi cú pháp. Không sửa raw I4 hoặc tính nó như một payment hiện hành còn thiếu sau khi version 2 hợp lệ đã được áp dụng.

**Bài 4:** Có thể nhân E5 và làm tăng tổng. Xác minh theo danh tính nguồn/event, source_version, nội dung và metadata operation/commit có hỗ trợ; dùng cách ghi lặp an toàn và cập nhật trạng thái sau khi đủ bằng chứng. Trạng thái hàng cách ly có thể chưa đồng bộ với hiệu ứng đích, nên không tự là nguồn duy nhất quyết định append.

**Bài 5:** Thiếu tập kỳ vọng từ nguồn và phần cách ly/chờ/không đến. Kiểm tra trên accepted chỉ nói về tập đã chấp nhận. Báo phần đủ điều kiện cùng phần chưa xử lý, giữ tổng tạm đúng nhãn nếu được phép; chặn công bố chính thức khi chưa đạt. Tiếp nhận tiếp tục cần bảo vệ raw/cách ly/checkpoint để không làm mất dữ liệu lỗi.

**Bài 6:** Không. Số OPEN giảm do vòng đời, chưa chứng minh dữ kiện đã vào đầu ra đúng. Ghi EXPIRED/DELETED hoặc trạng thái tương đương, phạm vi chưa giải quyết và ảnh hưởng lên độ đầy đủ. Backfill/redrive phải tôn trọng quyết định xóa/giới hạn còn hiệu lực, không đưa dữ liệu bị loại trở lại đường phục vụ trái chính sách.

## 18. Ghi nhớ

Vùng cách ly giữ dữ liệu chưa đủ điều kiện cùng nguyên nhân, danh tính và đường xử lý lại. Nó bảo vệ đầu ra khi được gắn với grain, độ đầy đủ, quyền, vòng đời và điều kiện công bố rõ ràng.

Phân biệt lỗi cú pháp/schema với ngữ nghĩa, tham chiếu và hạ tầng; giữ raw có kiểm soát; redrive theo quy tắc có phiên bản và cơ chế lặp an toàn. Khi Spark, dbt, điều phối và DataOps cùng theo dõi cả dữ liệu được nhận lẫn phần còn chờ, warehouse hoặc lakehouse mới tránh việc tác vụ thành công nhưng số liệu bị thiếu âm thầm.