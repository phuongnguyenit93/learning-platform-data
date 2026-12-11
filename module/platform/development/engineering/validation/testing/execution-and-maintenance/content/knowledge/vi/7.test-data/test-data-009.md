# Truy vết dữ liệu gây lỗi để tái hiện độc lập

Khi một test thất bại, nhóm thường cần nhiều hơn tên test và thông báo assertion. Để tái hiện lỗi một cách độc lập, kỹ sư cần biết chính xác dữ liệu nào đã đi qua test, dữ liệu đó đến từ đâu, được biến đổi ra sao, đã liên kết với những bản ghi nào và trạng thái của nó tại thời điểm lỗi là gì. Một fixture có cùng tên hoặc một seed giống lần chạy trước chưa chắc tạo lại được cùng trạng thái.

**Truy vết dữ liệu gây lỗi** là quá trình ghi lại nguồn gốc, định danh, phiên bản, biến đổi, quan hệ và trạng thái của dữ liệu liên quan đến một lần thực thi. Mục tiêu là tạo đủ bằng chứng để người khác có thể khôi phục hoặc tái tạo điều kiện dữ liệu, chạy lại kịch bản và kiểm tra kết quả mà không phải dựa vào trí nhớ của người báo lỗi.

Trong vận hành kiểm thử, khả năng này giúp phân biệt lỗi sản phẩm với dữ liệu không hợp lệ, tìm ra bước làm biến dạng dữ liệu, thu hẹp phạm vi tái hiện, giảm thời gian triage và chuyển lỗi đã phát hiện thành regression test có thể duy trì.

## 1. Truy vết dữ liệu là gì?

Truy vết dữ liệu (data lineage) mô tả đường đi của dữ liệu từ nguồn ban đầu đến nơi nó được sử dụng hoặc tạo ra trong hệ thống. Với một test run, đường đi có thể bao gồm:

1. Dữ liệu tham chiếu được nạp từ catalog hoặc database.
2. Fixture được chọn theo phiên bản.
3. Factory tạo thêm bản ghi và liên kết.
4. Test chuẩn hóa hoặc chuyển đổi input.
5. Request được gửi tới dịch vụ.
6. Dịch vụ đọc, ghi hoặc phát sinh dữ liệu.
7. Worker bất đồng bộ cập nhật trạng thái.
8. Test đọc kết quả và thực hiện assertion.

Mỗi bước có thể thay đổi giá trị, định dạng, trạng thái hoặc quan hệ. Nếu chỉ lưu payload cuối cùng, nhóm có thể biết hệ thống đã nhận gì nhưng chưa chắc biết vì sao payload có giá trị đó. Nếu chỉ lưu seed, nhóm có thể biết generator bắt đầu từ đâu nhưng không biết phiên bản generator, dữ liệu tham chiếu hoặc thứ tự thao tác.

Một dấu vết hữu ích trả lời được các câu hỏi:

- Dữ liệu nào có liên quan trực tiếp tới lỗi?
- Dữ liệu đến từ fixture, reference catalog, factory, người dùng giả lập hay hệ thống?
- Phiên bản hoặc revision nào đã được dùng?
- Dữ liệu được biến đổi qua những bước nào?
- Bản ghi nào tham chiếu hoặc phụ thuộc vào bản ghi nào?
- Giá trị quan sát tại ranh giới test và tại thời điểm lỗi là gì?
- Có thể tái tạo dữ liệu trong môi trường cô lập bằng cách nào?
- Bằng chứng nào chứng minh dữ liệu replay tương đương dữ liệu ban đầu?

### 1.1. Phân biệt data lineage với log

Log ghi lại sự kiện hoặc thông điệp tại thời điểm chạy. Data lineage liên kết các sự kiện đó với định danh và quan hệ dữ liệu.

Ví dụ, log có thể ghi “order created”, còn lineage cho biết order được tạo từ input fixture nào, customer ID nào, catalog revision nào, qua transformation nào và thuộc namespace nào. Hai loại bằng chứng bổ sung cho nhau:

| Loại bằng chứng | Trả lời câu hỏi |
|---|---|
| Log | Điều gì đã xảy ra và vào thời điểm nào? |
| Trace | Request hoặc công việc đi qua những dịch vụ nào? |
| Data lineage | Dữ liệu đến từ đâu, được biến đổi ra sao và liên kết với dữ liệu nào? |
| Snapshot | Trạng thái dữ liệu cụ thể tại một thời điểm là gì? |
| Test report | Test đã kiểm tra điều gì và kết quả Pass/Fail ra sao? |

Không nên xem một log lớn là thay thế cho lineage có cấu trúc. Cần có ID ổn định và metadata để nối các bằng chứng.

### 1.2. Phạm vi cần truy vết

Không phải mọi test đều cần chụp toàn bộ database. Phạm vi nên dựa trên dữ liệu có thể ảnh hưởng tới kết quả:

- Input trực tiếp của test.
- Reference data được input tham chiếu.
- Bản ghi được factory hoặc setup tạo.
- Trạng thái trước và sau thao tác.
- Output do hệ thống sinh.
- Dữ liệu bất đồng bộ hoặc phụ thuộc được đọc trong quá trình xử lý.
- Dữ liệu dùng chung có thể gây xung đột khi chạy song song.

Bắt đầu từ assertion thất bại và lần ngược những giá trị tham gia vào phép tính hoặc quyết định đó. Mở rộng phạm vi khi có bằng chứng cho thấy một dependency khác ảnh hưởng tới kết quả.

## 2. Xác định định danh cho test và dữ liệu

Truy vết chỉ đáng tin khi các bản ghi có thể được phân biệt. Không dựa vào tên hiển thị hoặc timestamp đơn lẻ vì chúng có thể trùng hoặc thay đổi.

### 2.1. Liên kết run, attempt và test case

Một mô hình định danh thường dùng:

| Định danh | Mục đích | Ví dụ |
|---|---|---|
| Campaign ID | Nhóm các lần xác minh cùng mục tiêu. | release-2026.12 |
| Pipeline run ID | Một lần kích hoạt pipeline. | ci-8421 |
| Test run ID | Một tập test được thực thi. | test-run-8421-checkout |
| Attempt ID | Một lần thử cụ thể, kể cả retry. | attempt-02 |
| Test case ID | Định danh ổn định của test. | checkout-create-014 |
| Data record ID | Bản ghi nghiệp vụ hoặc fixture. | customer-qa-8421-14 |
| Dataset ID/revision | Bộ dữ liệu và phiên bản. | checkout-fixture-v4 |
| Namespace ID | Phạm vi dữ liệu cô lập. | qa-8421-attempt-02 |

Một test run có thể có nhiều attempt; một attempt có thể chạy nhiều test; một test có thể tạo nhiều bản ghi. Mối quan hệ cần được lưu rõ thay vì suy luận từ tên artifact.

### 2.2. Dùng ID ổn định và ID theo lần chạy

ID ổn định dùng để nhận diện loại fixture hoặc test case qua nhiều lần chạy. ID theo lần chạy dùng để nhận diện bản ghi cụ thể trong một attempt.

Ví dụ:

- **fixture_id=valid-checkout-order** mô tả mẫu dữ liệu.
- **fixture_revision=3** xác định phiên bản mẫu.
- **run_id=ci-8421** xác định lần chạy.
- **record_id=order-qa-8421-0007** xác định bản ghi được tạo trong lần chạy đó.

Không thay fixture ID bằng record ID. Một fixture có thể tạo ra nhiều record instance, và một record instance có thể được biến đổi sau khi test thực thi.

### 2.3. Correlation ID và trace ID

Với hệ thống nhiều dịch vụ, gắn correlation ID hoặc trace ID vào request và các sự kiện liên quan. ID này giúp nối test report, API gateway, service log, queue message và worker log.

Nếu mỗi dịch vụ sinh trace ID riêng, lưu quan hệ parent/child hoặc trace context để truy ngược. Không giả định mọi log có cùng request ID. Với xử lý bất đồng bộ, lưu message ID, correlation ID và ID của công việc gốc.

## 3. Ghi nhận nguồn gốc dữ liệu

Nguồn gốc cho biết dữ liệu được lấy từ đâu và được chuẩn bị bởi thành phần nào. Cần lưu cả nguồn logic lẫn revision cụ thể.

### 3.1. Các nguồn phổ biến

| Nguồn | Thông tin nên lưu |
|---|---|
| Fixture trong repository | Fixture ID, revision/commit, file hoặc artifact reference. |
| Reference catalog | Dataset ID, catalog revision, môi trường, thời điểm đồng bộ. |
| Seed script | Script revision, tham số, seed ID, kết quả xác minh. |
| Factory/builder | Factory name, version, input parameters, random seed. |
| Generator | Algorithm, library/runtime version, seed và generator config. |
| API hoặc dịch vụ ngoài | Endpoint identity, request correlation ID, response metadata, thời điểm. |
| Snapshot/database | Snapshot ID, schema revision, thời điểm tạo, nguồn và phạm vi. |
| Dữ liệu do hệ thống tạo | Service/version, thao tác tạo, record ID và timestamp. |

Ghi nguồn theo cách có thể truy cập lại. Ví dụ, tên file users.json chưa đủ nếu file có thể bị thay đổi. Cần thêm commit hoặc checksum. Tương tự, “catalog staging” chưa đủ nếu catalog có thể thay đổi trong cùng ngày.

### 3.2. Ghi phiên bản và fingerprint

Với artifact bất biến, có thể lưu revision hoặc checksum để xác định chính xác nội dung. Hash phù hợp để kiểm tra tính toàn vẹn và phát hiện nội dung thay đổi, nhưng không thay thế bản thân dữ liệu hoặc quyền truy cập tới nó.

Với dữ liệu nhạy cảm, không dùng hash đơn giản của giá trị có miền nhỏ để tạo cảm giác ẩn danh. Ví dụ, hash email hoặc số điện thoại dễ bị dò từ danh sách khả năng. Ưu tiên lưu dữ liệu tổng hợp, tham chiếu bảo mật hoặc fingerprint có kiểm soát theo chính sách.

### 3.3. Ghi trạng thái tại thời điểm sử dụng

Dữ liệu tham chiếu có thể được cập nhật sau khi test chạy. Vì vậy, lưu revision hoặc snapshot tại thời điểm test sử dụng dữ liệu, không chỉ revision mới nhất hiện tại.

Với dữ liệu mutable, ghi thời điểm đọc hoặc cập nhật và phiên bản bản ghi nếu hệ thống hỗ trợ optimistic version, event sequence hoặc audit revision. Điều này giúp phân biệt “giá trị hiện tại” với “giá trị mà test thực sự đã đọc”.

## 4. Truy vết các bước biến đổi dữ liệu

Nguồn ban đầu chỉ là điểm xuất phát. Nhiều lỗi xuất hiện trong quá trình chuẩn hóa, mapping, tính toán hoặc lưu trữ.

### 4.1. Mô tả transformation

Mỗi bước biến đổi quan trọng nên ghi:

- Transformation ID hoặc tên bước.
- Phiên bản logic hoặc code revision.
- Input record IDs hoặc artifact references.
- Output record IDs hoặc artifact references.
- Các trường có thay đổi và loại thay đổi.
- Thời điểm thực hiện và component thực hiện.
- Kết quả thành công/thất bại.
- Correlation ID hoặc trace reference.

Ví dụ, một request có thể được chuẩn hóa từ chuỗi "  vnd " thành mã tiền tệ "VND", sau đó mapping sang currency record ID. Nếu assertion tính tiền thất bại, dấu vết giúp xác định lỗi xuất hiện trước hay sau bước chuẩn hóa.

### 4.2. Không cần ghi mọi byte ở mọi bước

Thu thập quá nhiều dữ liệu làm artifact lớn, khó đọc và tăng rủi ro lộ thông tin. Hãy chọn điểm ghi nhận có giá trị chẩn đoán:

- Trước khi test gửi input.
- Sau bước chuẩn hóa hoặc validation quan trọng.
- Tại ranh giới gọi API hoặc publish event.
- Sau khi hệ thống tạo/cập nhật bản ghi.
- Trước assertion thất bại.
- Sau cleanup nếu trạng thái dọn dẹp ảnh hưởng tới replay.

Với transformation đơn giản và ổn định, có thể lưu code revision cùng input/output fingerprint. Với transformation quan trọng hoặc dễ gây lỗi, lưu bản dữ liệu đã làm sạch hoặc các trường cần thiết để tái tạo.

### 4.3. Theo dõi dữ liệu qua nhiều dịch vụ

Trong hệ thống phân tán, một dữ liệu có thể được sao chép hoặc chuyển thành nhiều dạng:

~~~text
Test fixture
    |
    v
API request
    |
    v
Order service
    |--------------------|
    v                    v
Order record          Payment event
    |                    |
    v                    v
Order database       Queue / worker
                         |
                         v
                    Payment record
                         |
                         v
                    Test assertion
~~~

Sơ đồ này cho thấy cùng một kịch bản có thể tạo nhiều record và event. Lưu quan hệ giữa chúng để khi một payment record sai, nhóm có thể lần về order và input gốc.

### 4.4. Ghi thứ tự và thời gian

Với dữ liệu bất đồng bộ, timestamp một mình có thể không đủ để xác định thứ tự vì đồng hồ các máy có thể lệch nhau. Khi có thể, lưu event sequence, offset, message ID, version hoặc logical ordering token.

Timestamp nên có timezone hoặc chuẩn UTC. Với khoảng thời gian trong cùng process, có thể lưu duration từ monotonic clock. Không suy luận thứ tự tuyệt đối giữa các dịch vụ chỉ từ timestamp nếu chưa biết độ lệch đồng hồ.

## 5. Ghi nhận quan hệ giữa các bản ghi

Lỗi thường không nằm trong một trường đơn lẻ mà trong quan hệ giữa nhiều bản ghi. Ví dụ order trỏ tới sai customer, payment gắn với order cũ hoặc một fixture dùng nhầm catalog entry.

### 5.1. Mô hình quan hệ

Với mỗi record cần điều tra, lưu các quan hệ quan trọng:

- Parent/child.
- Foreign key hoặc business key.
- Reference ID.
- Event/message ID.
- Record được tạo từ record nào.
- Record nào đã đọc hoặc cập nhật nó.
- Quan hệ phiên bản hoặc supersedes/retry-of.

Ví dụ:

~~~yaml
records:
  - record_id: "customer-qa-8421-14"
    type: "customer"
    source_fixture: "customer-valid-v3"

  - record_id: "order-qa-8421-007"
    type: "order"
    created_from_test: "checkout-create-014"
    relations:
      customer_id: "customer-qa-8421-14"
      product_id: "product-reference-P100"
      payment_event_id: "evt-qa-8421-991"
~~~

Đây là cấu trúc minh họa. Dùng ID tham chiếu thay vì sao chép toàn bộ bản ghi vào nhiều artifact.

### 5.2. Phân biệt business key và technical ID

Business key là mã có ý nghĩa nghiệp vụ, ví dụ SKU hoặc mã đơn hiển thị. Technical ID là định danh nội bộ do hệ thống cấp, ví dụ UUID hoặc database key.

Một business key có thể được tái sử dụng theo phạm vi hoặc thay đổi quy tắc. Technical ID có thể khác giữa môi trường replay. Khi cần tái lập, lưu cả hai nếu chúng có ý nghĩa, nhưng không dùng technical ID của môi trường gốc như điều kiện bắt buộc nếu môi trường replay sẽ sinh ID mới.

### 5.3. Ghi quan hệ ngay khi tạo

Đừng đợi đến lúc test thất bại mới cố truy vấn lại toàn bộ quan hệ. Một số bản ghi có thể đã bị cleanup, dữ liệu thay đổi hoặc log hết hạn. Khi factory hoặc setup tạo dữ liệu, ghi record ID và quan hệ vào run manifest hoặc lineage store ngay lúc đó.

## 6. Chụp trạng thái dữ liệu tại thời điểm lỗi

Một test thất bại có thể để lại dữ liệu khác với trạng thái ban đầu. Nếu chỉ lưu fixture trước khi chạy, nhóm có thể không biết hệ thống đã thay đổi điều gì.

### 6.1. Before/after snapshot

Với thao tác có rủi ro hoặc assertion quan trọng, ghi trạng thái cần thiết trước và sau:

| Thời điểm | Nội dung cần lưu |
|---|---|
| Before | Input đã chuẩn hóa, trạng thái bản ghi liên quan, reference revision. |
| Request boundary | Payload gửi đi, headers an toàn, correlation ID. |
| After response | Status, response body đã làm sạch, generated IDs. |
| After persistence | Các trường nghiệp vụ cần xác minh, version/updated_at. |
| At failure | Actual value, expected value, record versions và trace. |
| After cleanup | Cleanup result, record/namespace còn tồn tại hay không. |

Không phải mọi test đều cần snapshot database. Chọn trường và record liên quan đến assertion, đặc biệt với test tạo/cập nhật dữ liệu hoặc luồng bất đồng bộ.

### 6.2. Snapshot logic và snapshot vật lý

- **Snapshot logic:** bản trích xuất có cấu trúc của các record và quan hệ cần thiết, có thể làm sạch hoặc chuyển đổi.
- **Snapshot vật lý:** ảnh chụp database, volume hoặc storage tại một thời điểm.

Snapshot logic thường nhỏ, dễ kiểm tra và dễ chuyển môi trường. Snapshot vật lý có thể giữ trạng thái phức tạp nhưng lớn, nhạy cảm và phụ thuộc engine/version. Chọn loại phù hợp với mục tiêu replay và chính sách bảo mật.

### 6.3. Bảo toàn bằng chứng gốc

Sau khi lỗi xảy ra, không chỉnh sửa artifact gốc để “làm sạch” hoặc sửa dữ liệu rồi ghi đè. Tạo bản replay hoặc bản đã redaction riêng và liên kết nó với bản gốc. Ghi người hoặc quy trình tạo bản biến đổi, thời điểm và lý do.

Điều này giữ được chuỗi bằng chứng và giúp người khác phân biệt dữ liệu ban đầu với dữ liệu đã được chuẩn bị lại.

## 7. Tạo gói dữ liệu tối thiểu để tái hiện độc lập

Một lỗi dễ tái hiện hơn khi gói dữ liệu chỉ chứa phần cần thiết nhưng vẫn giữ đủ quan hệ và điều kiện để lỗi xuất hiện.

### 7.1. Vì sao cần tối thiểu hóa?

Một snapshot lớn có thể chứa hàng nghìn record không liên quan. Nó làm replay chậm, tăng rủi ro lộ dữ liệu và khiến người điều tra khó hiểu nguyên nhân.

Tối thiểu hóa giúp:

- Giảm thời gian khôi phục.
- Giảm phụ thuộc vào môi trường gốc.
- Dễ chia sẻ trong nhóm được phép truy cập.
- Giảm dữ liệu nhạy cảm.
- Tạo regression test nhỏ và dễ bảo trì.

### 7.2. Giữ nguyên tính toàn vẹn tham chiếu

Không xóa record chỉ vì nó không xuất hiện trực tiếp trong assertion. Một order có thể cần customer, product, tax rule, currency hoặc trạng thái catalog để được tạo hợp lệ. Khi tối thiểu hóa, giữ các record phụ thuộc theo quan hệ và những giá trị tham chiếu ảnh hưởng tới logic.

Một quy trình rút gọn:

1. Bắt đầu từ test ID, assertion thất bại và record bị ảnh hưởng.
2. Lần ngược các record đầu vào và reference được đọc.
3. Lần xuôi các record/event được tạo hoặc cập nhật.
4. Giữ các dependency cần thiết để tái tạo đường đi.
5. Loại bỏ record không liên quan bằng cách kiểm tra lại foreign key và business rules.
6. Chạy validation trên gói dữ liệu tối thiểu trước khi replay.

### 7.3. Thu nhỏ trường hợp lỗi

Với dữ liệu lớn hoặc property-based test, có thể giảm input từng bước để tìm trường hợp nhỏ nhất vẫn tái hiện lỗi. Quá trình này thường gọi là shrinking hoặc delta debugging.

Ví dụ, một payload có 50 item làm test thất bại. Có thể thử bỏ một nửa item, chạy lại và tiếp tục thu nhỏ cho đến khi xác định một tổ hợp nhỏ vẫn làm lỗi xuất hiện.

Khi thu nhỏ, giữ lại seed, generator version, quy tắc ràng buộc và lịch sử các bước giảm. Không chỉ lưu input cuối; lịch sử giúp hiểu vì sao dữ liệu tối thiểu vẫn đại diện cho lỗi ban đầu.

### 7.4. Xác nhận gói tối thiểu vẫn tái hiện lỗi

Một gói dữ liệu nhỏ hơn chỉ có giá trị khi nó vẫn tạo ra cùng failure signature hoặc cùng vi phạm hợp đồng. Sau khi tối thiểu hóa:

- Chạy lại nhiều lần nếu lỗi có tính không ổn định.
- So sánh assertion, exception hoặc output sai.
- Kiểm tra các dependency đã bị loại bỏ có ảnh hưởng không.
- Ghi rõ khác biệt so với snapshot gốc.
- Giữ liên kết tới artifact ban đầu.

Nếu lỗi không còn xuất hiện, gói dữ liệu đã bị rút gọn quá mức hoặc một dependency chưa được nhận diện.

## 8. Quy trình replay độc lập

Replay là thực thi lại kịch bản trong một môi trường được kiểm soát bằng dữ liệu và cấu hình có thể tái tạo. Mục tiêu là xác minh lỗi có thể xuất hiện mà không phụ thuộc vào máy hoặc trạng thái cá nhân của người báo cáo.

### 8.1. Những thành phần cần khôi phục

Một replay package thường cần:

- Test case ID và test code revision.
- Dataset/fixture ID và revision.
- Input đã chuẩn hóa hoặc cách tái tạo input.
- Reference data revision.
- Data lineage và quan hệ record.
- Snapshot hoặc seed/setup procedure.
- Config snapshot và feature flags liên quan.
- Runtime, dependency và schema revision.
- Random seed và generator version nếu có.
- Hành vi phụ thuộc ngoài hoặc bản ghi response đã làm sạch.
- Lệnh chạy, test filter và artifact reference.

Không phải mọi trường hợp cần khôi phục toàn bộ môi trường. Nhưng mọi khác biệt không được khôi phục phải được ghi rõ để người đọc đánh giá độ tin cậy của replay.

### 8.2. Các bước thực hiện

1. **Chọn failure:** xác định run ID, attempt ID, test ID và assertion lỗi.
2. **Kiểm tra package:** xác nhận artifact còn đọc được, revision và checksum khớp.
3. **Chuẩn bị môi trường cô lập:** chọn schema, namespace hoặc database riêng.
4. **Khôi phục dữ liệu:** nạp reference, fixture và snapshot theo thứ tự phụ thuộc.
5. **Xác minh trước chạy:** kiểm tra record count, relations, versions và trạng thái.
6. **Khôi phục cấu hình:** áp dụng effective config, seed, timeout và concurrency phù hợp.
7. **Chạy test:** dùng đúng filter và ghi run/attempt ID replay mới.
8. **So sánh kết quả:** đối chiếu failure signature, actual values và trace.
9. **Lưu kết quả replay:** ghi PASS/FAIL, khác biệt và giới hạn của lần tái hiện.

### 8.3. Chạy đơn lẻ và chạy theo điều kiện gốc

Có thể cần hai kiểu replay:

- **Replay cô lập:** chạy một test với dữ liệu riêng và một worker để kiểm tra lỗi logic hoặc input.
- **Replay điều kiện gốc:** khôi phục worker count, shard, thứ tự, concurrency và dữ liệu chia sẻ để điều tra race condition hoặc nhiễm dữ liệu.

Nếu lỗi chỉ xuất hiện khi chạy song song, replay cô lập không đủ để kết luận lỗi đã biến mất. Nếu lỗi tái hiện khi chạy đơn lẻ, tập trung vào dữ liệu, logic và điều kiện môi trường trước khi điều tra race.

### 8.4. Phân biệt replay chính xác và replay tương đương

Replay chính xác cố gắng khôi phục cùng phiên bản, dữ liệu, cấu hình và thứ tự có liên quan. Replay tương đương dùng dữ liệu tổng hợp hoặc môi trường khác nhưng giữ các điều kiện nghiệp vụ cần thiết.

Ghi rõ mức replay đã đạt. Không gọi là tái hiện chính xác nếu endpoint bên ngoài, dữ liệu tham chiếu hoặc runtime đã thay đổi.

## 9. Xử lý phụ thuộc ngoài và dữ liệu bất đồng bộ

Một trong những nguyên nhân khiến replay thất bại là dữ liệu đến từ dịch vụ ngoài hoặc event được xử lý sau thời điểm test kết thúc.

### 9.1. Phụ thuộc ngoài

Với API đối tác, sandbox hoặc dịch vụ dùng chung, lưu:

- Danh tính endpoint và phiên bản API.
- Request metadata đã làm sạch.
- Response status và phần payload cần thiết.
- Thời điểm gọi và correlation ID.
- Rate limit hoặc retry-after nếu có.
- Trạng thái dịch vụ được biết tại thời điểm chạy.

Nếu phụ thuộc không ổn định hoặc không thể gọi lại trong replay, có thể dùng stub, mock hoặc record/replay fixture. Phải ghi rõ phần nào là response đã ghi lại và phần nào là dịch vụ thật.

Không thay response thật bằng mock mà không thông báo trong báo cáo. Một replay dùng stub có thể xác minh logic nội bộ, nhưng không chứng minh tích hợp thật vẫn hoạt động.

### 9.2. Queue và event

Với xử lý bất đồng bộ, cần lưu message ID, correlation ID, event type, schema version, sequence/offset và trạng thái xử lý. Nếu có retry hoặc dead-letter queue, ghi số lần thử và kết quả từng lần.

Một test có thể gửi event thành công nhưng worker xử lý thất bại sau đó. Chỉ lưu response HTTP của producer sẽ không đủ để tái hiện lỗi phía consumer.

### 9.3. Clock và thời gian

Nếu logic phụ thuộc thời gian, ghi timezone, thời điểm hiện tại được test sử dụng và cơ chế clock/fake clock. Ví dụ, test kiểm tra coupon hết hạn cần biết chính xác thời điểm đánh giá và timezone.

Khi có thể, inject clock hoặc cố định thời gian trong test. Tránh để test phụ thuộc vào thời gian thực hoặc chạy sát ranh giới ngày/tháng mà không kiểm soát.

## 10. Bảo mật khi lưu và chia sẻ dữ liệu gây lỗi

Gói replay có thể chứa dữ liệu nhạy cảm, token, thông tin tài khoản, payload nghiệp vụ hoặc trạng thái nội bộ. Khả năng tái hiện không phải lý do để lưu mọi dữ liệu nguyên trạng.

### 10.1. Thu thập tối thiểu và redaction

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã làm sạch. Loại bỏ hoặc thay thế:

- Password, API key, token, cookie và session secret.
- Thông tin thanh toán hoặc credential.
- Email, số điện thoại, địa chỉ và định danh cá nhân thật.
- Header hoặc payload chứa bí mật.
- Trường không liên quan đến failure signature.

Nếu cần giữ quan hệ giữa các bản ghi, dùng token thay thế ổn định trong phạm vi gói replay để customer ID đã ẩn danh vẫn liên kết được với order tương ứng. Không dùng một mapping công khai có thể đảo ngược dữ liệu thật.

### 10.2. Giữ tính hữu ích sau redaction

Redaction quá mạnh có thể làm lỗi biến mất. Ví dụ, thay mọi email bằng cùng một chuỗi có thể tạo va chạm uniqueness; thay mọi số tiền bằng 0 có thể thay đổi nhánh nghiệp vụ.

Khi làm sạch dữ liệu:

- Giữ kiểu dữ liệu, định dạng và độ dài có ý nghĩa.
- Giữ quan hệ và tính duy nhất cần thiết.
- Giữ giá trị biên hoặc thuộc tính gây lỗi.
- Thay bí mật bằng giá trị tổng hợp hợp lệ.
- Xác minh gói đã làm sạch vẫn tái hiện failure signature.

Ghi phiên bản quy trình redaction và những trường đã biến đổi.

### 10.3. Quyền truy cập và retention

Gói replay cần có owner, lý do, phạm vi truy cập và thời hạn lưu. Artifact có thể được giữ lâu hơn nếu liên quan đến defect nghiêm trọng hoặc regression lâu dài, nhưng cần tuân thủ chính sách dữ liệu.

Không gửi dữ liệu gây lỗi qua kênh không được phép. Dùng kho artifact có phân quyền và liên kết tới gói replay thay vì đính kèm payload nhạy cảm vào ticket hoặc log công khai.

### 10.4. Toàn vẹn bằng chứng

Lưu checksum, kích thước, content type, thời điểm tạo và nguồn của artifact. Khi gói được chuyển sang môi trường replay, xác minh checksum để biết file không bị thay đổi ngoài dự kiến.

Nếu cần chỉnh sửa package, tạo revision mới, giữ bản gốc và ghi thay đổi. Không ghi đè dữ liệu gốc sau khi đã được dùng làm bằng chứng cho defect.

## 11. Liên kết data lineage với defect và test report

Một defect có thể tồn tại lâu qua nhiều lần chuyển giao. Liên kết dữ liệu có cấu trúc giúp người sửa lỗi không phải dựng lại ngữ cảnh từ đầu.

### 11.1. Nội dung defect nên có

Một defect liên quan đến dữ liệu nên ghi:

- Mô tả hành vi sai và tiêu chí bị vi phạm.
- Test case ID, run ID và attempt ID.
- Dataset/fixture ID và revision.
- Reference revision.
- Input hoặc replay package reference.
- Record IDs và quan hệ quan trọng.
- Các transformation liên quan.
- Expected và actual đã làm sạch.
- Environment/config/runtime revision.
- Log, trace, snapshot và checksum.
- Các bước replay và kết quả từng lần thử.

Nếu test chưa thực thi vì data preflight thất bại, ghi rõ trạng thái đó. Đừng mở defect sản phẩm với mô tả rằng test case thất bại nếu dữ liệu chưa qua điều kiện chuẩn bị.

### 11.2. Liên kết từ test report

Test report nên cung cấp các liên kết có thể truy cập:

- Data manifest.
- Fixture hoặc seed artifact.
- Input snapshot đã làm sạch.
- Lineage record.
- Log/trace.
- Defect ID.
- Replay result.

Mỗi liên kết cần ổn định theo chính sách lưu trữ. Nếu URL tạm thời hết hạn, báo cáo vẫn nên giữ artifact ID hoặc đường dẫn tra cứu.

### 11.3. Dùng failure signature

Failure signature giúp so sánh lần lỗi gốc với replay. Nó có thể gồm test ID, assertion ID, exception type, error code, trường actual sai và component liên quan.

Không nên chỉ dùng hash toàn bộ log vì timestamp và request ID có thể khác giữa các lần chạy. Tạo signature từ các thuộc tính ổn định và giữ log đầy đủ để điều tra sâu.

## 12. Manifest truy vết dữ liệu cho một lần chạy

Một manifest tập hợp định danh, nguồn, quan hệ và artifact cần thiết. Ví dụ:

~~~yaml
schema_version: "1.0"

run:
  run_id: "ci-8421"
  attempt_id: "attempt-02"
  test_case_id: "checkout-create-014"
  commit: "<commit-sha>"
  environment: "staging"
  started_at: "2026-12-11T03:20:00Z"

data_sources:
  - source_id: "checkout-fixture"
    type: "fixture"
    revision: "v4"
    content_sha256: "<fixture-sha256>"

  - source_id: "commerce-catalog"
    type: "reference-data"
    revision: "2026.12.2"
    schema_revision: "catalog-v8"

generators:
  - generator_id: "customer-factory"
    version: "v5"
    random_seed: 481516
    algorithm: "PCG64"

records:
  - record_id: "customer-qa-8421-14"
    type: "customer"
    source_id: "customer-factory"
    namespace: "qa-8421-attempt-02"

  - record_id: "order-qa-8421-007"
    type: "order"
    source_id: "checkout-create-014"
    relations:
      customer_id: "customer-qa-8421-14"
      product_id: "product-reference-P100"

transformations:
  - transformation_id: "normalize-checkout-request"
    revision: "<code-revision>"
    input_ref: "<input-artifact-id>"
    output_ref: "<normalized-input-artifact-id>"

failure:
  status: "failed"
  assertion_id: "checkout-total-equals-expected"
  expected: "<redacted-expected>"
  actual: "<redacted-actual>"
  failure_signature: "<stable-signature>"

artifacts:
  data_manifest_uri: "<manifest-uri>"
  input_snapshot_uri: "<input-uri>"
  lineage_uri: "<lineage-uri>"
  logs_uri: "<logs-uri>"
  trace_uri: "<trace-uri>"
  replay_package_uri: "<replay-package-uri>"
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Tên trường và cấu trúc nên phù hợp với hệ thống quản lý test. Manifest cần tránh chứa secret hoặc dữ liệu cá nhân thật.

### 12.1. Kiểm tra manifest trước khi công bố

Trước khi đánh dấu package sẵn sàng cho replay, xác minh:

- Run, attempt và test ID có giá trị.
- Các nguồn có revision hoặc checksum.
- Record ID không bị trùng trong phạm vi cần duy nhất.
- Quan hệ tham chiếu trỏ tới record tồn tại.
- Transformation có input/output reference.
- Artifact có thể đọc và checksum khớp.
- Secret đã được loại bỏ hoặc thay thế.
- Lệnh replay và môi trường mục tiêu được ghi rõ.

## 13. Ví dụ thực tế: truy vết lỗi tính tổng đơn hàng

Giả sử một test tạo đơn hàng thất bại vì tổng tiền thực tế thấp hơn expected 10.000 VND.

**Dữ liệu ban đầu:** Test dùng fixture checkout-valid-order-v3, customer do factory tạo, sản phẩm P-100 từ catalog revision 2026.12.2, currency VND và mã giảm giá SAVE10.

**Input:** Manifest ghi payload đã chuẩn hóa gồm product ID, quantity, promotion code và customer ID. Request có correlation ID được liên kết với test case và attempt.

**Biến đổi:** Order service đọc giá sản phẩm và tax category từ reference catalog, áp dụng quy tắc giảm giá, rồi lưu order. Trace cho thấy promotion service trả về mức giảm khác với expected.

**Dữ liệu phát sinh:** Hệ thống tạo order ID và payment intent ID. Lineage liên kết chúng với input, customer, product reference và promotion evaluation.

**Phân tích:** Nhóm phát hiện fixture tham chiếu tới promotion code đã được cập nhật mức giảm trong staging nhưng test oracle vẫn dùng mức cũ. Đây là sai khác giữa reference data và expected rule, chưa đủ cơ sở kết luận lỗi tính tiền của sản phẩm.

**Tái hiện độc lập:** Nhóm tạo replay package gồm fixture revision, catalog/promotion revision, input, record relations và config. Trong môi trường cô lập, nhóm nạp đúng revision cũ để tái hiện lần chạy ban đầu. Sau đó chạy lại với revision mới để xác minh expected value theo chính sách hiện hành.

**Khắc phục:** Nếu test cần kiểm tra mức giảm cũ, giữ catalog fixture riêng có version. Nếu test cần xác minh chính sách mới, cập nhật expected value theo specification đã review và bổ sung trường hợp regression phù hợp.

Ví dụ này cho thấy việc lưu mỗi payload là chưa đủ. Lỗi phụ thuộc vào reference data mà dịch vụ đã đọc, và chỉ lineage mới làm rõ được quan hệ đó.

## 14. Những giới hạn thường gặp khi tái hiện độc lập

Không phải lỗi nào cũng có thể tái tạo hoàn toàn. Cần ghi nhận giới hạn thay vì tuyên bố replay chính xác khi điều kiện gốc không còn.

### 14.1. Dữ liệu phụ thuộc đã thay đổi

Catalog, tỷ giá, trạng thái tài khoản, dữ liệu bên thứ ba hoặc feature flag có thể đã đổi. Nếu không có snapshot hoặc revision, chỉ có thể replay theo điều kiện tương đương.

### 14.2. Dữ liệu đã bị cleanup

Namespace hoặc record có thể đã bị xóa trước khi nhóm thu thập đủ bằng chứng. Vì vậy, failure capture cần diễn ra trước cleanup hoặc có cơ chế giữ dữ liệu thất bại theo retention có kiểm soát.

### 14.3. Hành vi không xác định

Race condition, event ordering, clock drift hoặc scheduler có thể khiến lỗi không xuất hiện ở mọi lần chạy. Lưu worker assignment, event sequence, concurrency và thời điểm có thể giúp tái tạo xác suất hoặc điều kiện gây lỗi, nhưng không bảo đảm replay luôn thất bại.

### 14.4. Phụ thuộc bên ngoài không còn khả dụng

Sandbox có thể hết hạn, API đối tác thay đổi hoặc response không còn được lưu. Có thể dùng recorded response hoặc stub để kiểm tra logic nội bộ, nhưng cần ghi rõ giới hạn tích hợp.

### 14.5. Runtime hoặc schema đã thay đổi

Phiên bản framework, database engine, serializer hoặc schema khác có thể làm dữ liệu replay thay đổi. Lưu version và dùng môi trường tương thích khi có thể. Nếu không thể, ghi lại khác biệt và xem replay là kiểm tra tương đương.

## 15. Quy trình vận hành và phân công trách nhiệm

Truy vết dữ liệu cần được tích hợp vào test framework và pipeline để không phụ thuộc vào thao tác thủ công sau khi có lỗi.

### 15.1. Trước khi chạy

- Gán run ID, attempt ID, test ID và namespace.
- Xác định fixture, reference revision và generator version.
- Ghi config snapshot và runtime version.
- Xác minh dữ liệu đầu vào và quan hệ.
- Bảo đảm artifact destination và quyền truy cập sẵn sàng.

### 15.2. Trong khi chạy

- Ghi record IDs khi setup/factory tạo dữ liệu.
- Ghi reference IDs và revision khi được đọc.
- Gắn correlation ID vào request/event.
- Thu thập transformation metadata tại ranh giới quan trọng.
- Ghi actual/expected đã làm sạch khi assertion thất bại.
- Giữ nguyên kết quả của từng attempt và retry.

### 15.3. Sau khi chạy

- Tạo lineage manifest và kiểm tra quan hệ.
- Đóng gói dữ liệu tối thiểu nếu có lỗi cần replay.
- Xác minh artifact, checksum và quyền truy cập.
- Cleanup theo namespace và retention.
- Liên kết package với defect và test report.
- Cập nhật regression test hoặc fixture revision khi lỗi đã được xử lý.

### 15.4. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Test author | Xác định input, expected result, test ID và dữ liệu cần truy vết. |
| Test data owner | Duy trì fixture, reference revision, generator và data contract. |
| Developer/service owner | Giải thích transformation, record relations và output do dịch vụ tạo. |
| QA/test operations | Đảm bảo lineage, replay package, report và quy trình triage. |
| Platform/CI owner | Duy trì artifact storage, run IDs, permissions và retention. |
| Defect owner | Xác nhận failure signature, tái hiện lỗi và ghi kết quả xác minh. |

Một nhóm có thể gộp nhiều vai trò, nhưng trách nhiệm phải được xác định để package không bị bỏ quên sau khi test thất bại.

## 16. Checklist truy vết và replay

### Khi thiết kế test

- [ ] Test có ID ổn định và mục tiêu/assertion rõ.
- [ ] Nguồn dữ liệu và vai trò reference/input/generated được xác định.
- [ ] Fixture, catalog và generator có revision.
- [ ] Quan hệ giữa các record quan trọng được mô tả.
- [ ] Dữ liệu nhạy cảm và chính sách lưu giữ đã được xem xét.

### Khi thực thi

- [ ] Run ID, attempt ID, test ID và namespace được ghi.
- [ ] Input thực tế sau chuẩn hóa được lưu hoặc tham chiếu.
- [ ] Reference revision và generator metadata được ghi.
- [ ] Record IDs và transformation links được thu thập.
- [ ] Correlation ID, trace và event sequence được liên kết.
- [ ] Expected/actual của assertion được lưu an toàn.

### Khi có lỗi

- [ ] Failure signature và record liên quan được xác định.
- [ ] Before/after state cần thiết được giữ trước cleanup.
- [ ] Gói dữ liệu tối thiểu vẫn giữ referential integrity.
- [ ] Artifact gốc được bảo toàn.
- [ ] Redaction không làm thay đổi điều kiện gây lỗi.
- [ ] Replay package có lệnh chạy và revision cần thiết.

### Khi replay và đóng defect

- [ ] Môi trường replay được cô lập.
- [ ] Data package, checksum và quan hệ được xác minh.
- [ ] Replay mode được ghi rõ: chính xác hay tương đương.
- [ ] Kết quả được so sánh bằng failure signature.
- [ ] Giới hạn hoặc khác biệt không thể khôi phục được ghi lại.
- [ ] Defect và regression test liên kết tới package phù hợp.
- [ ] Dữ liệu và artifact được cleanup theo retention.

## Kết luận

Truy vết dữ liệu gây lỗi cần ghi lại nguồn gốc, revision, định danh, biến đổi, quan hệ và trạng thái dữ liệu tại những điểm có ý nghĩa trong test run. Khi dữ liệu được liên kết với run ID, attempt ID, test case, log và trace, nhóm có thể lần từ assertion thất bại về đúng input và dependency đã tạo ra nó.

Một replay package tốt chứa dữ liệu tối thiểu nhưng vẫn giữ tính toàn vẹn quan hệ, phiên bản và điều kiện cần thiết để tái hiện. Package phải được bảo vệ, kiểm tra checksum, ghi rõ mức độ replay và lưu theo retention. Khi quy trình này được tự động hóa trong test framework và CI/CD, việc điều tra không còn phụ thuộc vào người đã chạy test; kỹ sư khác có thể khôi phục ngữ cảnh, kiểm tra giả thuyết và biến lỗi đã phát hiện thành regression test có thể duy trì.
