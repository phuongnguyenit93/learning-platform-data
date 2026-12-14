# Phân biệt assertion thất bại, lỗi thiết lập và sự cố công cụ

**Chương:** Kết quả và báo lỗi  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt assertion failure với lỗi thiết lập, lỗi môi trường và sự cố của công cụ kiểm thử.
2. Hiểu ý nghĩa của các trạng thái PASS, FAIL, ERROR, BLOCKED, SKIPPED và INCONCLUSIVE.
3. Xác định test đã thực sự chạy đến bước kiểm tra hay dừng trước đó.
4. Dùng log, stack trace, report, artifact và thông tin môi trường để phân loại kết quả.
5. Tránh quy lỗi sản phẩm khi nguyên nhân nằm ở fixture, cấu hình, dependency hoặc test runner.
6. Tránh bỏ qua defect sản phẩm bằng cách gắn nhãn flaky hoặc infrastructure khi chưa có bằng chứng.
7. Thực hiện quy trình triage và tái hiện lỗi có hệ thống.
8. Ghi báo cáo rõ expected, actual, điều kiện chạy, phạm vi ảnh hưởng và giới hạn kết luận.
9. Quyết định khi nào cần sửa test, sửa môi trường, mở defect sản phẩm hoặc chạy lại có kiểm soát.

## 1. Vì sao cần phân biệt đúng loại thất bại?

Một pipeline kiểm thử báo màu đỏ không tự động có nghĩa sản phẩm có defect. Test có thể thất bại vì ứng dụng trả kết quả sai, nhưng cũng có thể chưa chạy được do database test không khởi động, credential hết hạn, dữ liệu chuẩn bị không thành công hoặc runner gặp sự cố.

Nếu mọi trường hợp đều được báo là “bug sản phẩm”, nhóm phát triển sẽ mất thời gian điều tra sai hướng. Ngược lại, nếu mọi lỗi khó tái hiện đều bị gọi là “lỗi môi trường”, defect thật có thể bị bỏ qua.

Ví dụ, test tạo đơn hàng mong đợi API trả 201 và lưu đơn ở trạng thái PENDING_PAYMENT. Pipeline báo test thất bại. Có ít nhất ba khả năng:

1. API trả 500 dù request hợp lệ và database hoạt động: có thể là defect sản phẩm.
2. Test không kết nối được database để tạo dữ liệu ban đầu: test chưa đi tới hành vi cần kiểm tra; đây là lỗi thiết lập hoặc môi trường.
3. Test runner bị crash trước khi ghi kết quả: đây là sự cố công cụ hoặc hạ tầng thực thi.

Ba tình huống đều có thể khiến job đỏ, nhưng cách xử lý khác nhau. Muốn kết luận đúng, trước hết phải xác định test đã chạy đến đâu và bằng chứng nào chứng minh nguyên nhân.

## 2. Các loại kết quả cần phân biệt

### 2.1. Assertion failure

Assertion failure xảy ra khi test đã thực thi hành vi cần kiểm tra, thu được actual result và actual không khớp expected.

Ví dụ:

- Expected HTTP 201 nhưng actual là 500.
- Expected tổng tiền là 250.000 nhưng actual là 240.000.
- Expected đơn giữ trạng thái PENDING_PAYMENT nhưng actual chuyển sang PAID.
- Expected không tạo session khi mật khẩu sai nhưng hệ thống lại tạo session.

Đây là bằng chứng trực tiếp cho thấy hành vi quan sát được không đáp ứng tiêu chí của test. Nguyên nhân có thể là defect sản phẩm, nhưng vẫn cần kiểm tra test data, expected, contract và môi trường để chắc chắn.

### 2.2. Setup error

Setup error xảy ra trước hoặc trong giai đoạn chuẩn bị test, khiến test không thể đi tới hành vi mục tiêu.

Ví dụ:

- Không tạo được tài khoản thử.
- Không seed được dữ liệu ban đầu.
- Thiếu biến môi trường bắt buộc.
- Không nạp được fixture.
- Không tạo được thư mục tạm.
- Không khởi tạo được database transaction.

Setup error có thể do code chuẩn bị test, cấu hình hoặc môi trường. Nó không tự chứng minh sản phẩm đang sai.

### 2.3. Environment error

Environment error là lỗi của môi trường mà test phụ thuộc:

- Database, broker hoặc service test không sẵn sàng.
- DNS, proxy hoặc firewall ngăn kết nối.
- Sandbox của nhà cung cấp bị gián đoạn.
- Credential test hết hạn hoặc thiếu quyền.
- Dung lượng đĩa hoặc bộ nhớ không đủ.
- Môi trường chạy sai phiên bản runtime hoặc cấu hình.

Môi trường có thể là một phần của hệ thống được kiểm tra. Nếu mục tiêu test là kiểm tra khả năng phục hồi khi database mất kết nối, việc database không sẵn sàng là điều kiện thử nghiệm có chủ đích. Nhưng nếu database test vô tình ngừng hoạt động trước khi test bắt đầu, đó là lỗi môi trường làm test bị chặn.

### 2.4. Tool hoặc runner failure

Tool failure xảy ra khi công cụ kiểm thử hoặc thành phần điều phối không hoạt động đúng:

- Test runner crash.
- Plugin hoặc adapter của framework lỗi.
- Browser automation mất kết nối với browser.
- Report generator không đọc được kết quả.
- Process bị kill bởi hệ điều hành hoặc CI worker.
- Công cụ không thu được screenshot hoặc trace do lỗi nội bộ.

Tool failure có thể khiến không có kết quả đáng tin cậy dù sản phẩm chưa được kiểm tra. Cần phân biệt lỗi của công cụ với lỗi ứng dụng mà công cụ đang quan sát.

### 2.5. Các trạng thái kết quả thường dùng

Tên trạng thái có thể khác giữa framework và tổ chức. Bảng dưới đây mô tả cách hiểu phổ biến; hãy ưu tiên quy ước chính thức của dự án.

| Trạng thái | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| PASS | Test thực thi và actual đáp ứng expected | Ghi nhận bằng chứng và tiếp tục |
| FAIL | Test thực thi nhưng assertion không đạt | Triage defect hoặc kiểm tra lại expected/test |
| ERROR | Test không hoàn tất do exception hoặc lỗi thực thi ngoài assertion | Xác định setup, environment, tool hay lỗi sản phẩm |
| BLOCKED | Không thể bắt đầu hoặc tiếp tục vì điều kiện phụ thuộc chưa sẵn sàng | Ghi blocker và người phụ trách |
| SKIPPED | Test được chủ động bỏ qua theo điều kiện hoặc cấu hình | Ghi lý do, bảo đảm không bỏ sót phạm vi |
| INCONCLUSIVE | Có chạy nhưng bằng chứng chưa đủ để kết luận | Bổ sung quan sát hoặc chạy lại trong điều kiện kiểm soát |

Không nên gộp ERROR, BLOCKED và FAIL thành một trạng thái nếu quy trình cần phân biệt nguyên nhân và trách nhiệm xử lý.

## 3. Assertion failure nói lên điều gì?

Assertion failure là dấu hiệu test đã so sánh kết quả với một tiêu chí. Để kết luận có defect, cần kiểm tra ba thành phần:

1. **Expected hợp lệ:** expected xuất phát từ requirement, acceptance criteria, business rule hoặc contract đúng phiên bản.
2. **Actual đáng tin:** kết quả được thu thập từ đúng build, môi trường và dữ liệu.
3. **Test đúng mục tiêu:** setup, hành động và assertion thực sự kiểm tra quy tắc đã nêu.

### 3.1. Ví dụ assertion failure có khả năng là defect

~~~text
Test: Từ chối hủy đơn khi đơn đã giao
Precondition: Đơn ORD-TEST-01 ở trạng thái SHIPPED
Action: Gửi yêu cầu hủy đơn với người dùng là chủ đơn
Expected: HTTP 409, code ORDER_NOT_CANCELLABLE
Actual: HTTP 200, trạng thái đơn chuyển CANCELLED
Evidence: Response body, database state, trace ID
~~~

Nếu requirement xác nhận đơn SHIPPED không thể hủy, đây là bằng chứng mạnh về defect nghiệp vụ.

### 3.2. Assertion failure có thể do test sai

Ví dụ, test mong đợi HTTP 400 trong khi API contract đã được cập nhật sang 422 cho lỗi validation. Sản phẩm có thể đang hoạt động đúng theo contract mới; test expectation đã lỗi thời.

Các nguyên nhân khác:

- Fixture không thiết lập đúng trạng thái.
- Test dùng nhầm tenant hoặc tài khoản.
- Dữ liệu bị một test khác thay đổi.
- Test so sánh chuỗi phụ thuộc locale.
- Assertion kiểm tra chi tiết implementation không thuộc contract.
- Test dùng thời gian hiện tại nhưng expected giả định một ngày cố định.

Vì vậy, FAIL là trạng thái của phép kiểm thử; defect là kết luận sau khi xác minh nguyên nhân và căn cứ.

## 4. Setup error: test chưa vào được hành vi mục tiêu

### 4.1. Các giai đoạn setup thường gặp

Một test có thể cần:

1. Đọc cấu hình.
2. Khởi tạo client hoặc browser.
3. Kết nối database, broker hoặc API.
4. Tạo user, order hoặc fixture.
5. Thiết lập trạng thái và quyền.
6. Chuẩn bị dữ liệu hoặc file.
7. Xác minh precondition.
8. Thực hiện action và assertion.

Nếu lỗi xuất hiện ở bước 1–7, test có thể chưa thực sự kiểm tra hành vi mục tiêu.

### 4.2. Ví dụ setup error

~~~text
Test: Cho phép tạo đơn khi giỏ hàng hợp lệ
Setup:
  - Tạo customer test
  - Tạo product test
  - Seed tồn kho
Actual:
  - Seed script trả lỗi unique constraint
  - Test dừng trước khi gọi Checkout API
Result: ERROR / BLOCKED tùy quy ước
~~~

Không nên báo “Checkout API không tạo được đơn” vì API chưa được gọi.

### 4.3. Kiểm tra setup có idempotent không

Setup có thể chạy nhiều lần trong CI hoặc khi retry. Nếu seed dữ liệu tạo bản ghi trùng, lần chạy sau có thể thất bại dù sản phẩm không thay đổi.

Một setup tốt nên:

- Dùng ID hoặc namespace riêng cho test run.
- Tạo dữ liệu theo cách có thể lặp an toàn.
- Xác minh precondition trước action.
- Dọn dữ liệu đúng phạm vi.
- Không xóa dữ liệu của test khác.
- Ghi rõ bước setup thất bại.

### 4.4. Setup error có thể chỉ ra defect của test harness

Nếu fixture builder tạo dữ liệu sai theo contract hoặc cleanup xóa nhầm bản ghi, đây là defect của mã kiểm thử/harness. Nó vẫn cần được sửa, nhưng không nên gán nhầm cho ứng dụng được kiểm tra.

## 5. Environment error: kiểm tra điều kiện chạy

### 5.1. Những thông tin môi trường cần thu thập

- Tên môi trường và endpoint.
- Build/version ứng dụng.
- Runtime và hệ điều hành.
- Phiên bản database, broker hoặc service phụ thuộc khi liên quan.
- Trạng thái health check.
- Network/DNS/proxy.
- Credential reference và quyền, không ghi secret.
- Feature flag và cấu hình liên quan.
- Thời điểm chạy, timezone và locale.
- Tài nguyên CPU, memory và disk nếu có dấu hiệu cạn tài nguyên.

### 5.2. Ví dụ environment error

~~~text
Test: Gửi yêu cầu thanh toán tới sandbox
Precondition: Payment sandbox phải truy cập được
Actual:
  - DNS lookup thất bại cho hostname sandbox
  - Không có HTTP response
  - Payment adapter chưa nhận response từ provider
Result: BLOCKED / ERROR
~~~

Test chưa chứng minh logic mapping response sai hoặc đúng. Cần khôi phục DNS/endpoint rồi chạy lại; nếu muốn kiểm tra xử lý DNS failure, phải thiết kế một test fault-injection riêng.

### 5.3. Phân biệt điều kiện thử có chủ đích và sự cố ngoài ý muốn

Mất kết nối có thể là:

- **Điều kiện thử:** test cố ý ngắt mạng để kiểm tra timeout/fallback.
- **Sự cố môi trường:** mạng CI bị mất trước khi test bắt đầu.

Cùng một hiện tượng kỹ thuật nhưng ý nghĩa khác nhau theo mục tiêu và thời điểm xảy ra. Test report cần ghi điều kiện đó được chủ động tạo hay phát sinh ngoài kế hoạch.

## 6. Tool failure và runner failure

### 6.1. Dấu hiệu thường gặp

- Không có test result nhưng process bị dừng bất thường.
- Runner không khởi tạo được browser hoặc driver.
- Framework báo lỗi plugin, reporter hoặc serializer.
- Worker bị kill vì hết memory.
- Test process mất kết nối với coordinator.
- Report cuối không khớp với log test execution.

### 6.2. Tool failure không loại trừ defect sản phẩm

Một tool failure có thể xảy ra đồng thời với một lỗi ứng dụng. Ví dụ browser automation crash sau khi trang bị treo. Cần giữ lại bằng chứng trước thời điểm crash và xác định liệu trang treo là hành vi sản phẩm hay do browser/driver.

### 6.3. Kiểm tra độc lập công cụ

Khi có thể:

- Chạy test nhỏ xác minh runner/browser hoạt động.
- Kiểm tra phiên bản browser và driver tương thích.
- Xem log process và exit code.
- So sánh kết quả trên worker khác hoặc môi trường ổn định.
- Kiểm tra reporter có bỏ sót kết quả hay không.

Không thay đổi nhiều phiên bản công cụ cùng lúc vì sẽ khó biết thay đổi nào ảnh hưởng.

### 6.4. Phân biệt test timeout và runner timeout

- Test timeout: thời hạn của một test bị vượt quá.
- Runner/job timeout: toàn bộ process hoặc job bị CI dừng.
- Request timeout: một lời gọi tới dependency vượt thời hạn.

Ba loại timeout có thể có nguyên nhân và cách xử lý khác nhau. Báo cáo nên ghi timeout ở lớp nào và thời điểm nào.

## 7. Quy trình triage: từ kết quả đỏ đến nguyên nhân

Triage là quá trình phân loại, thu thập bằng chứng và quyết định bước xử lý. Không nên bắt đầu bằng việc đoán đội nào chịu trách nhiệm.

### 7.1. Quy trình đề xuất

~~~mermaid
flowchart TD
    A["Nhận kết quả test không đạt"] --> B["Test đã bắt đầu và chạy đến action chưa?"]
    B -->|Không| C["Kiểm tra setup, environment và runner"]
    C --> D["Phân loại setup/environment/tool failure"]
    B -->|Có| E["Assertion có được thực thi không?"]
    E -->|Không| C
    E -->|Có| F["Expected có căn cứ và đúng phiên bản không?"]
    F -->|Không| G["Sửa test/requirement mapping"]
    F -->|Có| H["Actual có được thu thập đáng tin không?"]
    H -->|Không| I["INCONCLUSIVE: bổ sung bằng chứng"]
    H -->|Có| J["Đối chiếu actual với expected và trạng thái"]
    J --> K["Xác minh defect hoặc phân loại nguyên nhân khác"]
~~~

### 7.2. Bước 1: Xác định điểm dừng

Đọc log và report để biết test dừng ở:

- Discovery/collection.
- Configuration.
- Setup/fixture.
- Browser/app startup.
- Action.
- Assertion.
- Teardown.
- Report generation.

Điểm dừng giúp khoanh vùng. Một lỗi teardown sau khi assertion đã PASS cần được ghi riêng, không tự động diễn giải thành assertion failure.

### 7.3. Bước 2: Kiểm tra expected

Xác nhận requirement, contract và phiên bản đang áp dụng. Nếu expected đã lỗi thời, cập nhật test sau khi có xác nhận từ chủ sở hữu nghiệp vụ hoặc kỹ thuật.

### 7.4. Bước 3: Thu actual và bằng chứng

Giữ:

- Request/response.
- Assertion message.
- Screenshot hoặc video khi phù hợp.
- Log, trace và correlation ID.
- Trạng thái dữ liệu trước/sau.
- Build, environment và cấu hình.
- Seed/input nếu test dùng dữ liệu ngẫu nhiên.

### 7.5. Bước 4: Tái hiện có kiểm soát

Chạy lại cùng build, input và cấu hình. Thay đổi một yếu tố mỗi lần nếu cần cô lập nguyên nhân. Ghi rõ lần chạy nào là lần gốc và lần nào là replay.

### 7.6. Bước 5: Phân loại và chuyển giao

Chọn một loại nguyên nhân chính, có thể ghi thêm yếu tố góp phần:

- Product defect.
- Test code/fixture defect.
- Setup/configuration error.
- Environment/dependency failure.
- Tool/runner failure.
- Requirement/expected mismatch.
- Inconclusive/insufficient evidence.

Giao đúng chủ sở hữu với bằng chứng, bước tái hiện và hành động tiếp theo.

## 8. Phân biệt flaky test với defect sản phẩm

Flaky test là test có kết quả không ổn định trong điều kiện được cho là tương đương. Flaky mô tả tính không ổn định của kết quả, không phải nguyên nhân gốc.

### 8.1. Các nguyên nhân thường gặp

- Race condition trong sản phẩm.
- Test phụ thuộc thời gian hoặc sleep cố định.
- Dữ liệu dùng chung giữa các test.
- Thứ tự chạy ảnh hưởng trạng thái.
- Network hoặc dịch vụ ngoài không ổn định.
- Selector UI không ổn định.
- Cleanup chưa hoàn tất.
- Random input không được lưu.

### 8.2. Cách điều tra

1. Giữ lại failure gốc.
2. Ghi build, worker, seed và input.
3. Replay với cùng điều kiện.
4. Chạy trên worker khác nếu cần so sánh.
5. Kiểm tra thứ tự và concurrency.
6. Phân biệt test harness với ứng dụng.
7. Không tự động retry vô hạn để làm job xanh.

### 8.3. Retry không phải cách sửa flaky

Retry có thể giúp xác định tính không ổn định hoặc giảm ảnh hưởng tạm thời trong pipeline, nhưng không loại bỏ nguyên nhân. Nếu retry được dùng, cần ghi số lần, kết quả từng lần và trạng thái cuối theo chính sách minh bạch.

### 8.4. Flaky có thể che giấu defect thật

Nếu một race condition trong ứng dụng chỉ xảy ra khi tải cao, test có thể FAIL một lần trong mười lần. Không nên bỏ qua vì chín lần còn lại PASS. Cần giữ failure và tìm điều kiện kích hoạt.

## 9. Đọc test report và log có hệ thống

### 9.1. Đọc từ tổng quan đến chi tiết

1. Tổng số test và số trạng thái.
2. Test nào FAIL, ERROR, BLOCKED hoặc SKIPPED.
3. Thời điểm bắt đầu/kết thúc và thời lượng.
4. Failure message đầu tiên có liên quan.
5. Stack trace và vị trí test.
6. Setup/action/assertion đã chạy đến đâu.
7. Log và trace của ứng dụng.
8. Artifact như screenshot, HAR, video hoặc input record.

Không nên chỉ đọc dòng cuối cùng của job. Dòng cuối có thể là lỗi reporter hoặc teardown, trong khi nguyên nhân ban đầu xuất hiện sớm hơn.

### 9.2. Tìm lỗi gốc thay vì lỗi dây chuyền

Một lỗi kết nối database có thể tạo hàng loạt lỗi sau đó:

- Fixture không tạo được.
- API không tìm thấy dữ liệu.
- Assertion nhận 404.
- Teardown không xóa được bản ghi.

Lỗi đầu tiên có thể là nguyên nhân gốc; các lỗi sau là hậu quả. Hãy dựng lại chuỗi sự kiện và tránh mở nhiều defect sản phẩm từ cùng một sự cố môi trường.

### 9.3. Đối chiếu timestamp và correlation ID

Khi test gọi nhiều service, dùng correlation ID để nối log. So sánh thời điểm test action, request rời client, response và event xử lý. Đảm bảo timezone và clock skew được hiểu đúng.

## 10. Ví dụ phân loại qua các tình huống

| Tình huống | Test đã chạy tới đâu? | Phân loại ban đầu | Bằng chứng cần có |
|---|---|---|---|
| API trả 500 thay vì 201 cho request hợp lệ | Đã gọi API và assertion chạy | FAIL, có thể là product defect | Request, response, log, trace, expected |
| Không tạo được fixture vì thiếu biến môi trường | Dừng ở setup | ERROR/BLOCKED | Config key bị thiếu, setup log |
| Database test không truy cập được | Chưa tới action | BLOCKED/environment | Health check, connection error |
| Browser driver crash trước khi mở trang | Chưa chạy UI action | ERROR/tool failure | Driver log, version, exit code |
| API trả 422 nhưng test mong 400 theo contract cũ | Assertion chạy | FAIL do expected/test stale | Contract version và test history |
| Test chỉ fail khi chạy song song | Có thể đã chạy action | Flaky; cần điều tra | Worker, shared data, trace, lịch thực thi |
| Teardown không xóa được fixture sau khi test PASS | Assertion đã đạt, cleanup lỗi | ERROR sau test hoặc teardown failure | Assertion result và cleanup log riêng |
| Screenshot không được lưu dù API assertion PASS | Hành vi có thể đã đạt | Tool/artifact failure | Test result, screenshot tool log |
| Timeout khi test chủ động ngắt mạng | Đã thực hiện fault injection | PASS nếu expected timeout/fallback đạt | Fault setup, actual state, logs |

Phân loại ban đầu có thể thay đổi sau khi điều tra. Ghi rõ mức độ chắc chắn và điều còn chưa biết.

## 11. Ví dụ thực hành: điều tra test tạo đơn thất bại

### 11.1. Kết quả ban đầu

~~~text
Test ID: ORDER-CREATE-01
Name: Tạo đơn khi giỏ hàng hợp lệ và sản phẩm còn đủ hàng
Expected: HTTP 201, order status = PENDING_PAYMENT
Actual: Setup failed before request
Runner result: ERROR
~~~

### 11.2. Bằng chứng

~~~text
Setup step: seedProductInventory
Error: database connection refused
API request: not sent
Assertion: not executed
Database health check: unhealthy
~~~

### 11.3. Phân tích

Test không gửi request tạo đơn và không thực hiện assertion. Do đó chưa có bằng chứng về hành vi của Checkout API. Nguyên nhân trực tiếp là database test không sẵn sàng trong setup.

### 11.4. Hành động

1. Báo BLOCKED hoặc ERROR theo quy ước, phân loại environment/setup.
2. Chuyển cho người phụ trách môi trường kiểm tra database.
3. Giữ log và run ID.
4. Sau khi môi trường phục hồi, chạy lại test cùng build và fixture.
5. Nếu test sau đó gửi request và API trả kết quả sai, mở một điều tra mới dựa trên actual mới.

Không tạo defect “Checkout API không tạo đơn” từ lần chạy này vì API chưa được gọi.

## 12. Ví dụ thực hành: assertion failure thực sự

### 12.1. Kết quả

~~~text
Test ID: ORDER-CANCEL-04
Precondition: order status = SHIPPED
Action: POST /orders/ORD-TEST-04/cancel
Expected: HTTP 409, code ORDER_NOT_CANCELLABLE
Actual: HTTP 200, status = CANCELLED
Assertion: failed
~~~

### 12.2. Xác minh

- Requirement hiện hành xác nhận đơn SHIPPED không thể hủy.
- Fixture đã xác minh trạng thái SHIPPED trước action.
- Request gửi tới đúng build và endpoint.
- Response và database đều cho thấy trạng thái CANCELLED.
- Không có feature flag nào cho phép ngoại lệ này.

### 12.3. Kết luận

Đây là bằng chứng đủ mạnh để mở defect sản phẩm: hệ thống cho phép chuyển trạng thái trái quy tắc. Báo cáo cần nêu tác động, điều kiện, actual, expected và dữ liệu liên quan.

## 13. Viết báo cáo theo đúng loại vấn đề

Không dùng một mẫu defect sản phẩm cho mọi lỗi test. Nội dung cần phù hợp với nguyên nhân.

### 13.1. Báo cáo assertion failure

~~~text
Title: Đơn đã giao vẫn có thể chuyển sang CANCELLED

Environment:
  - Build: <build-id>
  - Environment: <test-env>

Precondition:
  - Order status = SHIPPED
  - Requester là chủ đơn

Steps:
  1. Gửi yêu cầu hủy đơn.

Expected:
  - HTTP 409
  - Code ORDER_NOT_CANCELLABLE
  - Đơn giữ trạng thái SHIPPED

Actual:
  - HTTP 200
  - Đơn chuyển sang CANCELLED

Evidence:
  - Request/response đã mask
  - Order reference
  - Correlation ID
  - Log/trace

Impact:
  - Trạng thái đơn không tuân thủ quy tắc nghiệp vụ.
~~~

### 13.2. Báo cáo setup/environment error

~~~text
Title: Test tạo đơn bị chặn vì database test không sẵn sàng

Test:
  - ORDER-CREATE-01

Failure point:
  - seedProductInventory

Actual:
  - Connection refused
  - API request chưa được gửi
  - Assertion chưa được thực thi

Evidence:
  - Health check
  - Setup log
  - CI run ID

Next action:
  - Khôi phục database test và replay test.

Product conclusion:
  - Chưa có kết luận về Checkout API.
~~~

### 13.3. Báo cáo tool failure

~~~text
Title: Browser runner dừng trước khi hoàn tất UI test

Test:
  - COURSE-REGISTRATION-E2E-02

Failure point:
  - Browser startup

Actual:
  - Driver process exited unexpectedly
  - UI action chưa được thực hiện

Evidence:
  - Runner log
  - Browser/driver version
  - Process exit code

Next action:
  - Kiểm tra compatibility và runner worker.

Product conclusion:
  - Chưa có bằng chứng về hành vi giao diện.
~~~

## 14. Quyết định chạy lại như thế nào?

Chạy lại có thể hữu ích, nhưng cần mục tiêu rõ.

### 14.1. Khi nên chạy lại

- Môi trường đã được khôi phục.
- Credential hoặc cấu hình đã được sửa.
- Tool/runner đã được xác minh.
- Cần kiểm tra tính tái lập của failure.
- Có thay đổi test setup và cần xác nhận.

### 14.2. Khi không nên chỉ chạy lại để lấy PASS

- Assertion failure có bằng chứng rõ.
- Failure có thể gây mất dữ liệu hoặc side effect.
- Test có thể đã tạo giao dịch thật.
- Nguyên nhân chưa được lưu.
- Retry có thể làm thay đổi trạng thái khiến không tái hiện được lỗi ban đầu.

### 14.3. Ghi kết quả nhiều lần chạy

Nếu chạy lại:

- Giữ run ID của lần đầu.
- Ghi từng lần chạy và điều kiện.
- Không ghi đè failure report gốc.
- Nêu lý do retry.
- Phân biệt replay cùng input với chạy một input mới.
- Ghi kết quả cuối và mức độ chắc chắn.

### 14.4. Trạng thái cuối cần minh bạch

Một chính sách có thể cho phép test retry thành công nhưng vẫn ghi nhận flaky event. Không nên biến “PASS sau retry” thành “PASS ngay lần đầu”. Cần tuân thủ cách tính quality gate đã được thống nhất.

## 15. Tách lỗi sản phẩm, lỗi test và lỗi môi trường

Một kết quả có thể có nhiều yếu tố góp phần. Hãy phân biệt nguyên nhân trực tiếp và nguyên nhân gốc.

| Nhóm | Ví dụ | Chủ sở hữu thường phù hợp |
|---|---|---|
| Product defect | Logic chuyển trạng thái sai | Nhóm phát triển sản phẩm |
| Test defect | Assertion sai, fixture builder sai | Nhóm kiểm thử hoặc tác giả test |
| Test data/setup defect | Seed script tạo dữ liệu không hợp lệ | Chủ sở hữu test harness/data |
| Environment issue | Database test down, DNS lỗi | Nhóm nền tảng/môi trường |
| Tool/runner issue | Browser driver crash, reporter lỗi | Chủ sở hữu CI/tooling |
| Requirement/contract issue | Expected không rõ hoặc đã đổi | Product/BA/API owner |
| Dependency issue | Sandbox provider lỗi | Chủ sở hữu tích hợp/đối tác |

Bảng chỉ gợi ý phân công. Trong một tổ chức, trách nhiệm cụ thể cần theo ownership đã thống nhất.

### 15.1. Một lỗi có thể có nguyên nhân liên kết

Ví dụ test fixture không tạo được user vì API seed đã thay đổi contract mà test harness chưa cập nhật. Nguyên nhân có thể liên quan cả API change và test maintenance. Ghi rõ chuỗi nguyên nhân thay vì chỉ chọn một nhãn chung.

### 15.2. Không quy trách nhiệm cá nhân

Mục tiêu triage là xác định hệ thống, test hoặc môi trường cần được sửa. Báo cáo nên mô tả bằng chứng và điều kiện, không suy đoán lỗi do năng lực hoặc bất cẩn của một cá nhân.

## 16. Anti-patterns khi phân loại kết quả

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Mọi job đỏ đều mở product bug | Triage sai nhóm | Xác định điểm dừng và assertion trước |
| Mọi lỗi không ổn định đều gắn flaky | Che giấu race/defect | Lưu failure và điều tra điều kiện |
| Gộp ERROR và FAIL | Mất thông tin test có chạy tới assertion không | Dùng trạng thái riêng |
| Chỉ đọc dòng cuối của CI | Bỏ lỡ nguyên nhân gốc | Đọc log theo timeline |
| Chạy lại nhiều lần rồi bỏ lần fail | Mất bằng chứng | Giữ mọi run và lý do retry |
| Không ghi build/environment | Không tái hiện được | Ghi metadata chạy |
| Sửa expected để làm test xanh | Có thể che defect | Xác minh requirement trước khi sửa |
| Tắt test đang fail mà không lý do | Mất coverage | Ghi owner, lý do, thời hạn và phạm vi |
| Gán lỗi setup cho API chưa được gọi | Kết luận không có bằng chứng | Ghi rõ action/assertion chưa chạy |
| Ghi secret trong report | Rò rỉ dữ liệu | Mask và tối thiểu hóa artifact |
| Đếm tất cả ERROR là defect | Méo số liệu chất lượng sản phẩm | Phân loại theo nguyên nhân |

## 17. Checklist triage một kết quả không đạt

### Xác định phạm vi thực thi

- [ ] Test có được discover và bắt đầu không?
- [ ] Setup/fixture có hoàn tất không?
- [ ] Action mục tiêu đã được gửi/thực hiện chưa?
- [ ] Assertion có chạy không?
- [ ] Teardown/reporting có phát sinh lỗi riêng không?

### Xác minh expected và actual

- [ ] Expected dựa trên requirement/contract đúng phiên bản.
- [ ] Dữ liệu và precondition đúng.
- [ ] Actual được thu từ đúng build và môi trường.
- [ ] Trạng thái dữ liệu trước/sau đã được kiểm tra khi cần.
- [ ] Bằng chứng có correlation ID, request hoặc artifact phù hợp.

### Phân loại

- [ ] Assertion failure.
- [ ] Test/setup error.
- [ ] Environment/dependency error.
- [ ] Tool/runner failure.
- [ ] Requirement/expected mismatch.
- [ ] Flaky hoặc concurrency issue cần điều tra.
- [ ] Inconclusive vì thiếu bằng chứng.

### Báo cáo và follow-up

- [ ] Ghi expected, actual và failure point.
- [ ] Giữ run ID và bằng chứng gốc.
- [ ] Không ghi secret hoặc dữ liệu nhạy cảm.
- [ ] Chuyển đúng chủ sở hữu.
- [ ] Nếu retry, ghi mọi lần chạy và lý do.
- [ ] Không tuyên bố defect khi test chưa thực hiện hành vi mục tiêu.

## 18. Bài tập vận dụng

### Bài tập 1 — Phân loại lỗi trước assertion

**Tình huống:** Test đăng nhập không thể tạo user fixture vì API seed trả 503. Test chưa gửi request login.

Hãy chọn trạng thái và nêu kết luận.

**Gợi ý đáp án:**

ERROR hoặc BLOCKED tùy quy ước. Đây là setup/dependency/environment failure. Không có bằng chứng về chức năng đăng nhập vì request login chưa được gửi. Lưu response seed, health status và run ID; khôi phục dependency rồi chạy lại.

### Bài tập 2 — Assertion hay expected lỗi thời?

**Tình huống:** Test mong 400 cho validation error. API trả 422 và response body có code INVALID_QUANTITY. Contract mới được phê duyệt dùng 422.

Đây có phải product defect không?

**Gợi ý đáp án:**

Chưa có bằng chứng product defect. Expected của test đã lỗi thời so với contract hiện hành. Cập nhật test sau khi xác minh phiên bản contract và giữ assertion cho error code, schema và hậu điều kiện.

### Bài tập 3 — Runner crash sau action

**Tình huống:** Browser runner crash sau khi nhấn nút thanh toán nhưng trước khi lưu screenshot. Không biết request đã tới server hay chưa.

Hãy nêu cách xử lý.

**Gợi ý đáp án:**

Không kết luận ngay product PASS hoặc FAIL. Tìm correlation ID, server log, payment sandbox transaction và browser/network trace. Phân loại tool failure và trạng thái nghiệp vụ chưa xác định; nếu không đủ bằng chứng, ghi INCONCLUSIVE. Không retry mù nếu có thể tạo giao dịch trùng.

### Bài tập 4 — Test fail một lần trong nhiều lần chạy

**Tình huống:** Test chuyển trạng thái đơn chỉ fail khi chạy song song với test hoàn tiền.

Hãy liệt kê các giả thuyết cần kiểm tra.

**Gợi ý đáp án:**

- Hai test dùng chung order hoặc fixture.
- Cleanup của một test tác động test kia.
- Có race condition trong state transition.
- Isolation/transaction chưa đúng.
- Event xử lý bất đồng bộ đến sai thứ tự.
- Test dùng global state hoặc clock chung.

Lưu worker, thứ tự sự kiện, dữ liệu, trace và run ID; thử chạy cô lập để so sánh nhưng không xem kết quả PASS đơn lẻ là bằng chứng xóa bỏ defect.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Assertion failure khác setup error ở điểm nào?  
**Đáp án:** Assertion failure xảy ra sau khi test thực hiện hành vi và so sánh actual với expected; setup error khiến test không chuẩn bị được điều kiện để đi tới hành vi mục tiêu.

**Câu 2.** Job CI màu đỏ có luôn chứng minh sản phẩm có defect không?  
**Đáp án:** Không. Có thể là lỗi test, môi trường, dependency, tool hoặc reporter.

**Câu 3.** Vì sao cần ghi rõ test đã gửi request hay chưa?  
**Đáp án:** Để không kết luận về API hoặc chức năng khi hành vi mục tiêu thực tế chưa được thực hiện.

**Câu 4.** Flaky là nguyên nhân gốc hay mô tả hiện tượng?  
**Đáp án:** Flaky mô tả kết quả không ổn định; nguyên nhân có thể là race condition, dữ liệu dùng chung, môi trường hoặc test harness.

**Câu 5.** Khi nào nên ghi INCONCLUSIVE?  
**Đáp án:** Khi đã có một phần bằng chứng nhưng chưa đủ để kết luận, ví dụ không xác định được giao dịch đã xử lý sau timeout.

**Câu 6.** Vì sao không nên chỉ đọc dòng cuối của CI log?  
**Đáp án:** Lỗi cuối có thể là hậu quả của một lỗi sớm hơn; cần theo timeline để tìm nguyên nhân đầu tiên.

**Câu 7.** Retry thành công có xóa failure ban đầu không?  
**Đáp án:** Không. Cần giữ lần chạy gốc, ghi lý do retry và điều tra tính không ổn định.

## Ghi nhớ

Một kết quả kiểm thử không đạt có thể là assertion failure, setup error, environment/dependency failure hoặc tool/runner failure. Điểm khác biệt quan trọng là test đã thực hiện hành vi mục tiêu và assertion có được chạy hay chưa. FAIL mô tả kết quả của test; defect là kết luận cần được xác minh bằng requirement, actual và bằng chứng.

Hãy triage theo timeline: xác định điểm dừng, kiểm tra precondition, xác minh expected, thu actual, đối chiếu trạng thái và replay có kiểm soát. Giữ log, trace, run ID và artifact; phân biệt lỗi gốc với lỗi dây chuyền. Không quy lỗi sản phẩm khi API chưa được gọi, cũng không bỏ qua failure chỉ vì lần chạy sau PASS. Báo cáo chính xác loại vấn đề, mức độ chắc chắn, giới hạn kết luận và hành động tiếp theo để nhóm xử lý đúng nguyên nhân.
