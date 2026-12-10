# Quản lý phiên bản mô hình và khả năng truy vết test được sinh

Trong kiểm thử theo mô hình (Model-Based Testing - MBT), test case được tạo từ mô hình mô tả hành vi hệ thống, chẳng hạn máy trạng thái, luồng nghiệp vụ, bảng quyết định hoặc mô hình tham số có ràng buộc. Khi yêu cầu thay đổi, mô hình và bộ test sinh ra cũng có thể thay đổi. Nếu không quản lý phiên bản và nguồn gốc của từng test, nhóm khó trả lời: test được sinh từ mô hình nào, dựa trên yêu cầu phiên bản nào, dùng công cụ và cấu hình nào, test nào bị ảnh hưởng sau khi mô hình đổi, và kết quả chạy có còn đại diện cho bản sản phẩm đang đánh giá hay không.

Quản lý phiên bản mô hình và truy vết test sinh tự động là một phần của thiết kế kiểm thử. Mục tiêu là tái lập quá trình sinh test, giải thích vì sao một test tồn tại, xác định phần yêu cầu được kiểm tra và đánh giá tác động của thay đổi.

Trong **VALIDATION_TESTING_TEST_DESIGN**, test case cần có đầu vào, kết quả kỳ vọng và liên kết rõ với yêu cầu hoặc quy tắc nghiệp vụ. Với MBT, chuỗi truy vết cần đi xa hơn: từ yêu cầu đến phần tử mô hình, từ phần tử mô hình đến test được sinh, rồi đến lần thực thi và lỗi phát hiện được.

## 1. Những phiên bản cần quản lý

Một test sinh tự động không chỉ phụ thuộc vào tệp mô hình. Kết quả có thể thay đổi khi yêu cầu, mô hình, thuật toán sinh, cấu hình bao phủ, dữ liệu hoặc phiên bản hệ thống thay đổi.

| Thành phần | Nội dung được quản lý | Vì sao cần phiên bản |
|---|---|---|
| Yêu cầu và quy tắc nghiệp vụ | User story, requirement, constraint, tiêu chí chấp nhận | Xác định baseline yêu cầu mà mô hình phản ánh |
| Mô hình MBT | Trạng thái, sự kiện, transition, guard, action, decision rule, tham số và ràng buộc | Xác định hành vi được mô tả và thay đổi giữa các lần sửa |
| Schema mô hình | Cấu trúc tệp, ngôn ngữ mô hình và phiên bản cú pháp | Biết cách đọc và diễn giải mô hình |
| Công cụ sinh test | Phiên bản generator, thư viện, plugin và runtime | Tái lập thuật toán và định dạng test đầu ra |
| Cấu hình sinh | Tiêu chí coverage, giới hạn đường đi, seed, constraint và bộ lọc | Cùng mô hình có thể sinh suite khác theo cấu hình |
| Test suite được sinh | Danh sách test, bước thực hiện, dữ liệu và expected result | Có baseline cụ thể để review và thực thi |
| Dữ liệu / fixture | Phiên bản schema dữ liệu, fixture, seed hoặc quy tắc tạo dữ liệu | Tái lập điều kiện đầu vào của test |
| Sản phẩm được kiểm thử (AUT) | Build, commit, package hoặc release | Gắn kết quả với đúng bản sản phẩm |
| Môi trường thực thi | Cấu hình môi trường, dịch vụ giả lập, trình duyệt và nền tảng | Giải thích khác biệt giữa các lần chạy |

Nếu chỉ lưu phiên bản mô hình mà không lưu phiên bản generator và cấu hình, cùng một mô hình vẫn có thể tạo ra test suite khác. Nếu chỉ lưu test suite mà không lưu baseline yêu cầu và sản phẩm, kết quả thực thi sẽ thiếu ngữ cảnh.

## 2. Quản lý phiên bản mô hình MBT

Mô hình nên được lưu trong hệ thống quản lý phiên bản cùng mã nguồn hoặc tài liệu kỹ thuật có kiểm soát. Mỗi thay đổi cần có người thực hiện, thời điểm, lý do, liên kết yêu cầu và mô tả tác động dự kiến.

### 2.1. Định danh ổn định cho mô hình và phần tử mô hình

Đặt một định danh ổn định cho mô hình, ví dụ `ORDER_LIFECYCLE`. Các phần tử có thể truy vết cũng cần ID riêng:

- Trạng thái: `ST_ORDER_PENDING_PAYMENT`.
- Sự kiện: `EV_PAYMENT_FAILED`.
- Chuyển trạng thái: `TR_PENDING_TO_FAILED`.
- Điều kiện bảo vệ: `GD_PAYMENT_CALLBACK_VALID`.
- Quy tắc quyết định: `DR_REFUND_ELIGIBILITY`.
- Tham số hoặc constraint: `PM_CUSTOMER_TIER`, `CN_EXPRESS_URBAN_ONLY`.

ID ổn định giúp giữ liên kết khi tên hiển thị hoặc vị trí phần tử thay đổi. Không nên dùng số dòng, thứ tự trong mảng hoặc tên tệp làm định danh duy nhất, vì chúng dễ thay đổi khi mô hình được sắp xếp lại. Nếu một phần tử bị thay thế về ý nghĩa, hãy tạo ID mới hoặc ghi rõ quan hệ thay thế; không tái sử dụng ID cũ cho hành vi khác.

### 2.2. Quy ước phiên bản

Nhóm có thể dùng phiên bản dạng `MAJOR.MINOR.PATCH`, miễn là định nghĩa rõ ý nghĩa trong dự án. Một quy ước tham khảo:

| Thành phần | Dạng thay đổi | Ví dụ |
|---|---|---|
| MAJOR | Thay đổi không tương thích về cấu trúc hoặc ý nghĩa mô hình; nhiều liên kết hoặc test cũ cần đánh giá lại | Đổi cách diễn giải trạng thái thanh toán hoặc thay schema mô hình |
| MINOR | Bổ sung hành vi, trạng thái, transition hoặc quy tắc mới nhưng giữ tương thích theo quy ước nhóm | Thêm nhánh `PaymentReviewRequired` |
| PATCH | Sửa lỗi mô tả hoặc điều kiện mà không chủ đích mở rộng phạm vi hành vi | Sửa nhãn hoặc điều kiện bị viết sai sau khi được xác nhận |

Đây là quy ước quản trị, không phải bảo đảm rằng mọi thay đổi PATCH đều không ảnh hưởng test. Sửa một guard có thể làm thay đổi đường đi và suite dù số phiên bản chỉ tăng PATCH. Vì vậy, cần so sánh mô hình và đầu ra generator sau mọi thay đổi; nhãn phiên bản không thay thế phân tích tác động.

### 2.3. Baseline và bản phát hành mô hình

Baseline là phiên bản mô hình được xác nhận làm mốc cho một mục tiêu, ví dụ kiểm thử hồi quy của release hoặc đánh giá một yêu cầu. Baseline nên ghi:

- ID và phiên bản mô hình.
- Phiên bản hoặc snapshot của yêu cầu được mô hình hóa.
- Người review và trạng thái phê duyệt.
- Ngày hiệu lực hoặc release áp dụng.
- Commit hoặc checksum của tệp mô hình.
- Phạm vi hành vi và giới hạn đã biết.

Không sửa trực tiếp baseline đã dùng để phát hành hoặc báo cáo. Khi cần thay đổi, tạo phiên bản mới và giữ lại baseline cũ để có thể tái dựng kết quả trước đó. Có thể đánh dấu baseline cũ là superseded, nhưng không xóa lịch sử hoặc làm mất liên kết tới lần thực thi đã hoàn tất.

## 3. Quản lý thay đổi mô hình

Mọi thay đổi mô hình cần được xem như thay đổi đối với nguồn sinh test. Một thay đổi nhỏ trong guard hoặc constraint có thể thêm, xóa hoặc thay đổi nhiều đường đi.

### 3.1. Ghi nhận thay đổi có ngữ cảnh

Một commit hoặc change request cho mô hình nên nêu:

1. ID phần tử được thêm, sửa hoặc xóa.
2. Yêu cầu hoặc quy tắc nghiệp vụ làm cơ sở.
3. Hành vi trước và sau thay đổi.
4. Lý do và giả định được xác nhận.
5. Trạng thái, transition, nhánh quyết định hoặc constraint có thể bị ảnh hưởng.
6. Test sinh dự kiến cần thêm, sửa hoặc loại bỏ.
7. Người review và kết quả review.

Ví dụ, thay đổi `GD_RETRY_ALLOWED` từ `retryCount < 2` thành `retryCount <= 2` không chỉ là sửa một biểu thức. Nó cho phép thêm một lần thử lại tại giới hạn, làm thay đổi đường đi, số yêu cầu thanh toán có thể phát sinh và test về giới hạn vòng lặp. Change record cần liên kết với yêu cầu xác nhận số lần thử tối đa.

### 3.2. So sánh mô hình

Diff văn bản cho biết dòng nào thay đổi, nhưng chưa chắc diễn tả được ý nghĩa hành vi. Khi có thể, hãy tạo diff theo phần tử mô hình:

| Loại thay đổi | Ví dụ | Câu hỏi tác động |
|---|---|---|
| Thêm trạng thái | Thêm `REFUND_PENDING` | Có thêm đường đi hoặc trạng thái cần coverage không? |
| Xóa trạng thái | Loại `LEGACY_REVIEW` | Test nào còn tham chiếu? Dữ liệu cũ được xử lý thế nào? |
| Thêm/xóa transition | Thêm `FAILED → RETRY_PENDING` | Có cần test transition, transition-pair và invalid transition không? |
| Sửa guard | Đổi giới hạn retry hoặc điều kiện quyền | Test ở hai phía điều kiện có thay đổi không? |
| Sửa action/effect | Thêm ghi audit hoặc gửi thông báo | Cần kiểm tra side effect, số lần phát sinh và thứ tự không? |
| Sửa constraint tham số | Mở thêm currency hoặc vùng giao hàng | Positive/negative combinations và coverage denominator thay đổi ra sao? |
| Sửa expected result | Đổi mã lỗi hoặc quy tắc tính phí | Test nào cần cập nhật oracle và ai phê duyệt? |

Diff theo ID phần tử cho phép xác định liên kết bị ảnh hưởng mà không phụ thuộc vị trí trong tệp. Nếu công cụ không hỗ trợ semantic diff, duy trì change log có cấu trúc cùng danh sách ID thay đổi.

### 3.3. Phân tích tác động

Sau khi xác định phần tử thay đổi, lần theo đồ thị truy vết để tìm:

- Yêu cầu và tiêu chí chấp nhận liên quan.
- Các phần tử mô hình phụ thuộc trực tiếp hoặc gián tiếp.
- Test đã sinh bao phủ phần tử đó.
- Test thủ công hoặc test tích hợp dùng chung quy tắc.
- Dữ liệu, fixture và môi trường bị ảnh hưởng.
- Kết quả thực thi trước đây có còn áp dụng cho baseline mới không.

Phân tích tác động không có nghĩa chỉ chạy lại test được sinh trực tiếp từ phần tử sửa đổi. Một thay đổi trạng thái có thể ảnh hưởng đường đi kế tiếp, guard khác hoặc bất biến của toàn quy trình. Hãy xem cả quan hệ phụ thuộc và rủi ro hồi quy.

## 4. Tái lập quá trình sinh test

Để tái lập một bộ test, cần lưu đủ thông tin đầu vào của generator và nhận diện đầu ra. Ít nhất cần biết chính xác mô hình, generator, cấu hình và dữ liệu tham chiếu đã dùng.

### 4.1. Metadata của một lần sinh

| Metadata | Ví dụ | Mục đích |
|---|---|---|
| `model_id` | `ORDER_LIFECYCLE` | Nhận diện mô hình |
| `model_version` | `2.4.1` | Phiên bản logic mô hình |
| `model_commit` / `model_hash` | Commit ID hoặc SHA-256 | Nhận diện chính xác nội dung mô hình |
| `requirements_baseline` | `REQ-2026.04` | Phiên bản yêu cầu được mô hình hóa |
| `model_schema_version` | `3` | Cách diễn giải cấu trúc mô hình |
| `generator_name` | `mbt-generator` | Công cụ tạo test |
| `generator_version` | `1.8.2` | Phiên bản thuật toán và định dạng đầu ra |
| `generation_config_hash` | SHA-256 của cấu hình | Nhận diện cấu hình sinh chính xác |
| `coverage_criterion` | `transition-pair` | Tiêu chí bao phủ |
| `seed` | `481516` | Tái lập lựa chọn khi thuật toán có ngẫu nhiên |
| `test_data_version` | `fixtures-12` | Phiên bản dữ liệu/fixture |
| `AUT_build` | Commit hoặc build number | Bản sản phẩm được nhắm tới |
| `generated_at` | Timestamp UTC | Thời điểm sinh |
| `suite_id` / `suite_hash` | ID và checksum bộ test | Nhận diện đầu ra bất biến |

Không phải generator nào cũng dùng seed hoặc sinh ngẫu nhiên. Nếu có, lưu seed cùng phiên bản thuật toán và cấu hình. Nếu generator không bảo đảm tính xác định, hãy lưu chính bộ test đầu ra như artifact bất biến; chỉ lưu seed là chưa đủ để tái lập chính xác.

### 4.2. Manifest cho test suite được sinh

Có thể lưu manifest cạnh bộ test để mô tả nguồn gốc. Ví dụ:

```yaml
suite_id: ORDER_LIFECYCLE_TP_2026_04_15
model:
  id: ORDER_LIFECYCLE
  version: 2.4.1
  commit: 8c21a7d
  schema_version: 3
requirements_baseline: REQ-2026.04
generator:
  name: mbt-generator
  version: 1.8.2
generation:
  criterion: transition-pair
  max_path_length: 12
  seed: 481516
  config_hash: sha256:example-config-hash
aut:
  build: app-2026.04.15.3
test_data:
  version: fixtures-12
  hash: sha256:example-fixture-hash
artifact:
  format: junit-xml-plus-mbt-metadata
  suite_hash: sha256:example-suite-hash
```

Các giá trị trong manifest chỉ minh họa. Trong triển khai thực tế, checksum phải được tính từ nội dung thật; không dùng chuỗi ví dụ hoặc nhãn phiên bản thay cho hash. Manifest cần được lưu cùng artifact test và kết quả chạy.

### 4.3. Tính xác định và khác biệt giữa hai lần sinh

Nếu cùng mô hình, generator, cấu hình, seed và dữ liệu mà kết quả vẫn khác, cần tìm nguyên nhân: phụ thuộc môi trường, thứ tự duyệt không ổn định, thư viện ngẫu nhiên, timestamp được nhúng vào test hoặc dữ liệu nguồn thay đổi. Với generator có tính ngẫu nhiên, seed giúp tái lập khi các điều kiện còn lại giống nhau; nó không bảo đảm kết quả giống nếu phiên bản thuật toán hoặc dữ liệu đầu vào khác.

Khi nâng cấp generator, hãy sinh lại từ cùng baseline mô hình và cấu hình để so sánh đầu ra. Nếu test thay đổi, xác định thay đổi đến từ thuật toán, bug fix, thứ tự sắp xếp hay logic mô hình. Không tự động coi mọi khác biệt là lỗi; cũng không chấp nhận khác biệt mà không có giải thích.

## 5. Truy vết từ yêu cầu đến test được sinh

Truy vết tốt cần thể hiện mối quan hệ nhiều-nhiều. Một yêu cầu có thể được mô hình hóa bằng nhiều transition hoặc guard; một test path có thể bao phủ nhiều yêu cầu; một phần tử mô hình có thể được kiểm tra bởi nhiều test.

Chuỗi truy vết cơ bản:

```mermaid
flowchart LR
    R[Requirement / Business Rule] --> M[Model Element]
    M --> G[Generated Test]
    G --> X[Test Execution]
    X --> D[Defect / Evidence]
    M --> C[Coverage Result]
    G --> P[Generation Manifest]
    X --> P
```

Mỗi liên kết nên dùng ID ổn định và có phiên bản hoặc baseline tương ứng. Chỉ ghi tên tài liệu hoặc tiêu đề mô tả là chưa đủ, vì tiêu đề có thể đổi và một tài liệu có thể chứa nhiều quy tắc.

### 5.1. Liên kết yêu cầu với phần tử mô hình

Mỗi phần tử mô hình quan trọng nên tham chiếu tới một hoặc nhiều requirement ID. Ví dụ:

| Requirement ID | Quy tắc | Model element |
|---|---|---|
| REQ-PAY-014 | Chỉ đơn đang chờ thanh toán mới nhận callback thanh toán | `ST_PENDING_PAYMENT`, `TR_PAYMENT_RESULT` |
| REQ-PAY-018 | Không ghi nhận cùng giao dịch thành công hai lần | `GD_EVENT_NOT_PROCESSED`, `TR_DUPLICATE_CALLBACK` |
| REQ-PAY-021 | Cho phép tối đa hai lần thử lại trong 30 phút | `GD_RETRY_ALLOWED`, `PM_RETRY_COUNT`, `TR_RETRY` |
| REQ-ORD-033 | Đơn đã thanh toán không được hủy trực tiếp | `ST_PAID`, `TR_CANCEL_PAID_REJECTED` |

Nếu một quy tắc chưa được mô hình hóa, ghi rõ là gap thay vì gán tạm một phần tử không liên quan. Nếu phần tử mô hình không có requirement hoặc rationale, cần xem xét đó là quy tắc kỹ thuật, giả định hay hành vi chưa được phê duyệt.

### 5.2. Liên kết phần tử mô hình với test sinh

Mỗi test nên ghi những phần tử nó bao phủ: trạng thái được đi tới, transition được thực hiện, guard được kiểm tra, constraint được thỏa hoặc vi phạm, và đường đi đã chọn. Một test có thể bao phủ nhiều phần tử; một transition quan trọng có thể cần nhiều test để kiểm tra cả guard đúng và sai.

| Test ID | Đường đi / dữ liệu chính | Model element được bao phủ | Requirement |
|---|---|---|---|
| MBT-PAY-001 | Pending → Paid với callback hợp lệ | `TR_PAYMENT_RESULT`, `GD_CALLBACK_VALID` | REQ-PAY-014 |
| MBT-PAY-002 | Pending → Failed với callback thất bại | `TR_PAYMENT_FAILED` | REQ-PAY-014 |
| MBT-PAY-003 | Failed → Retry khi `retryCount = 1` | `TR_RETRY`, `GD_RETRY_ALLOWED` | REQ-PAY-021 |
| MBT-PAY-004 | Failed → từ chối Retry khi `retryCount = 2` | `GD_RETRY_ALLOWED` nhánh false | REQ-PAY-021 |
| MBT-PAY-005 | Paid nhận callback thành công trùng | `TR_DUPLICATE_CALLBACK`, `GD_EVENT_NOT_PROCESSED` nhánh false | REQ-PAY-018 |

Các ID trên là ví dụ. Điều quan trọng là test lưu được liên kết tới phần tử và nhánh cụ thể, không chỉ ghi `model = ORDER_LIFECYCLE`.

### 5.3. Liên kết lần thực thi với artifact test

Kết quả chạy phải tham chiếu tới test ID, suite ID và hash của artifact. Đồng thời lưu build AUT, môi trường, dữ liệu, thời điểm, trạng thái pass/fail/blocked và bằng chứng. Nếu test được sinh lại và nội dung thay đổi, không ghi đè kết quả lịch sử của suite cũ.

Một lỗi phát hiện trong `MBT-PAY-004` cần có khả năng lần ngược tới:

1. Lần chạy và build AUT đã kiểm tra.
2. Test suite và manifest đã sinh test.
3. Test ID, input, path và expected result.
4. Guard hoặc transition được bao phủ.
5. Requirement và baseline đã tạo ra quy tắc đó.

Chuỗi này giúp phân biệt lỗi sản phẩm, lỗi mô hình, lỗi generator, dữ liệu test sai và lỗi môi trường.

## 6. Thiết kế định danh cho test được sinh

Test ID cần đủ ổn định để truy vết nhưng cũng phải phản ánh khi nội dung test thay đổi đáng kể.

### 6.1. ID ổn định theo nội dung và đường đi

Có thể tạo ID dựa trên model ID, các ID phần tử chính và fingerprint của đường đi hoặc dữ liệu:

```text
MBT-<MODEL>-<PATH_OR_ELEMENT>-<CASE_HASH>
```

Ví dụ: `MBT-ORDER-TR_RETRY-7F3A21`. Hash giúp phân biệt các test có cùng transition nhưng khác dữ liệu hoặc guard branch. Không nên dùng số thứ tự được cấp lại mỗi lần sinh làm định danh duy nhất, vì chỉ cần thêm một test ở đầu danh sách cũng có thể đổi toàn bộ ID phía sau.

### 6.2. Giữ ID khi nào, tạo ID mới khi nào?

- Giữ ID khi test vẫn kiểm tra cùng quy tắc, cùng ý nghĩa đường đi và chỉ thay đổi mô tả không ảnh hưởng hành vi.
- Cập nhật phiên bản nội dung hoặc fingerprint khi input, expected result hay path thay đổi.
- Tạo ID mới khi test kiểm tra quy tắc hoặc đường đi khác về bản chất.
- Đánh dấu test cũ là superseded/retired, không xóa lịch sử thực thi.

Không ép giữ một ID nếu test mới đã thay đổi mục đích. Ngược lại, không đổi ID chỉ vì test được sắp xếp lại hoặc generator xuất ra theo thứ tự khác.

### 6.3. Phân biệt test logic với lần thực thi

Một test logic có thể được chạy nhiều lần trên nhiều build và môi trường. Hãy tách:

- **Test identity:** định danh test và phiên bản nội dung.
- **Suite identity:** tập test cùng manifest sinh.
- **Execution identity:** một lần chạy cụ thể với AUT build và môi trường.
- **Result identity:** kết quả, log và bằng chứng của lần chạy.

Nhờ tách lớp này, một test không bị xem như một kết quả chạy duy nhất. Lịch sử có thể thể hiện cùng test pass ở build trước nhưng fail ở build mới, hoặc pass trên môi trường này và fail trên môi trường khác.

## 7. Quản lý test khi mô hình thay đổi

Sau khi mô hình được cập nhật, không nên chỉ chạy generator rồi thay toàn bộ suite. Hãy so sánh phiên bản và đánh giá test bị ảnh hưởng.

| Kết quả diff | Ý nghĩa | Hành động |
|---|---|---|
| Test mới | Mô hình thêm đường đi, nhánh hoặc rule được bao phủ | Review mục tiêu, expected result và requirement link |
| Test bị loại | Đường đi không còn tồn tại hoặc bị thay thế | Xác nhận yêu cầu đã đổi; đánh dấu test cũ retired |
| Test thay đổi | Path, input, guard hoặc expected result thay đổi | So sánh nội dung và đánh giá lại oracle |
| Test không đổi | Nội dung logic vẫn như baseline trước | Có thể tái sử dụng theo chính sách, nhưng vẫn xét AUT và dữ liệu |
| Coverage gap mới | Một requirement hoặc model element chưa có test | Bổ sung test hoặc ghi nhận rủi ro/ngoại lệ |

### 7.1. Chọn test hồi quy theo tác động

Từ tập phần tử thay đổi, truy vết tới các test trực tiếp và test phụ thuộc. Sau đó mở rộng theo rủi ro:

- Test bao phủ phần tử vừa sửa.
- Test bao phủ transition trước và sau phần tử đó.
- Test bao phủ guard đúng/sai và giá trị biên liên quan.
- Test bao phủ đường đi dài hơn có thể thay đổi do transition mới.
- Test kiểm tra invariant và side effect liên quan.
- Test tích hợp với hệ thống ngoài bị ảnh hưởng.

Nếu thay đổi liên quan đến phân quyền hoặc dữ liệu nhạy cảm, nên mở rộng kiểm tra sang các đường nhập khác và trường hợp từ chối. Nếu thay đổi liên quan đến timeout hoặc retry, cần kiểm tra event lặp, đến muộn và tính idempotent.

### 7.2. Khi nào sinh lại toàn bộ suite?

Sinh lại toàn bộ suite phù hợp khi schema mô hình, thuật toán generator, cấu hình coverage hoặc nhiều phần tử nền tảng thay đổi. Với thay đổi cục bộ, có thể sinh lại phạm vi liên quan nếu công cụ hỗ trợ và nhóm chứng minh được không bỏ sót phụ thuộc. Dù chọn cách nào, lưu lại phạm vi sinh, phiên bản nguồn và kết quả diff.

## 8. Quản lý coverage qua các phiên bản

Coverage chỉ có ý nghĩa khi gắn với baseline mô hình và tiêu chí rõ ràng. Khi mô hình thay đổi, mẫu số có thể tăng, giảm hoặc đổi ý nghĩa.

Ví dụ, trước thay đổi mô hình có 12 transition và suite bao phủ đủ 12. Sau khi thêm 2 transition, giữ nguyên suite cũ không còn đồng nghĩa transition coverage 100%. Cần tính lại trên phiên bản mới và chỉ công bố tỷ lệ sau khi xác minh các transition mới đã có test.

Nên báo cáo riêng:

- State coverage.
- Transition coverage.
- Transition-pair hoặc bounded-path coverage.
- Guard/decision outcome coverage.
- Requirement coverage.
- Constraint hoặc parameter-combination coverage nếu mô hình có tham số.
- Các phần tử chưa được bao phủ và lý do.

Không so sánh trực tiếp phần trăm coverage giữa hai phiên bản nếu tập phần tử, tiêu chí hoặc constraint khác nhau mà không giải thích. Ví dụ, 95% transition coverage trên mô hình 20 transition không nhất thiết tốt hơn 90% trên mô hình 8 transition nếu phần còn thiếu thuộc luồng thanh toán có rủi ro cao.

### 8.1. Coverage theo yêu cầu và theo mô hình

Hai góc nhìn bổ sung cho nhau:

- **Model coverage:** các trạng thái, transition, guard hoặc path trong mô hình đã được test đến đâu?
- **Requirement coverage:** các yêu cầu và quy tắc nghiệp vụ đã được mô hình hóa và có test xác minh đến đâu?

Một mô hình có thể đạt 100% transition coverage nhưng vẫn thiếu yêu cầu chưa được đưa vào mô hình. Ngược lại, mọi requirement có thể được liên kết tới một phần tử mô hình nhưng nhánh guard sai chưa có test. Vì vậy, cần theo dõi cả hai và phát hiện requirement không có model element, model element không có rationale và model element không có generated test.

## 9. Quy trình quản lý vòng đời mô hình và test sinh

1. **Chốt baseline yêu cầu:** xác định requirement ID, phiên bản và tiêu chí chấp nhận được phê duyệt.
2. **Cập nhật mô hình:** sửa phần tử có ID ổn định, liên kết requirement và ghi lý do thay đổi.
3. **Review mô hình:** kiểm tra trạng thái, transition, guard, action, constraint, bất biến và nhánh lỗi.
4. **Tạo version và baseline mới:** ghi phiên bản, commit/hash, schema và trạng thái phê duyệt.
5. **Sinh test có manifest:** cố định generator, cấu hình, coverage criterion, seed và dữ liệu.
6. **Review test được sinh:** kiểm tra path, input, expected result, test ID và liên kết requirement/model element.
7. **So sánh suite:** xác định test mới, thay đổi, bị loại và coverage gap.
8. **Chạy kiểm thử:** gắn kết quả với suite ID, AUT build, môi trường và execution ID.
9. **Phân tích lỗi:** truy ngược từ fail tới test, model element, requirement và baseline; xác định lỗi thuộc sản phẩm, mô hình hay generator.
10. **Lưu artifact:** giữ model snapshot, manifest, suite, kết quả, log và báo cáo coverage theo chính sách lưu trữ.

### 9.1. Checklist trước khi phát hành một test suite

- Mô hình có version, commit/hash và baseline yêu cầu rõ ràng không?
- Các phần tử quan trọng có ID ổn định và liên kết requirement không?
- Thay đổi mô hình đã được review và có lý do không?
- Generator và cấu hình sinh có thể xác định chính xác không?
- Seed hoặc artifact đầu ra đã được lưu để tái lập chưa?
- Mỗi test có test ID, path, input, expected result và model element link không?
- Các test mới, thay đổi và bị loại đã được review chưa?
- Coverage được tính trên đúng phiên bản và tiêu chí chưa?
- Có ghi rõ gap, giả định và ngoại lệ chưa?
- Kết quả thực thi gắn với đúng suite hash, AUT build và môi trường chưa?

## 10. Ví dụ xuyên suốt: thay đổi quy tắc thử lại thanh toán

Giả sử baseline ban đầu quy định đơn hàng được thử lại thanh toán tối đa một lần trong 15 phút. Mô hình `ORDER_LIFECYCLE` phiên bản `1.3.0` có guard:

```text
GD_RETRY_ALLOWED:
  retryCount < 1 AND currentTime <= lastFailureAt + 15m
```

Yêu cầu mới `REQ-PAY-021` được phê duyệt cho phép tối đa hai lần thử lại trong 30 phút. Nhóm cập nhật guard và liên kết tới yêu cầu mới:

```text
GD_RETRY_ALLOWED:
  retryCount < 2 AND currentTime <= lastFailureAt + 30m
```

Thay đổi này cần được xử lý như một phiên bản mô hình mới, ví dụ `1.4.0`, theo quy ước dự án. Tác động cần xem xét:

| Đối tượng | Trước | Sau | Việc cần làm |
|---|---|---|---|
| Requirement | Một lần thử lại trong 15 phút | Hai lần thử lại trong 30 phút | Cập nhật baseline và liên kết requirement |
| Guard | `retryCount < 1`, 15 phút | `retryCount < 2`, 30 phút | Review điều kiện và thời điểm biên |
| Test khi `retryCount = 0` | Retry được phép | Retry được phép | Giữ test, xác minh vẫn đúng |
| Test khi `retryCount = 1` | Retry bị từ chối | Retry được phép | Cập nhật expected result hoặc tạo test mới |
| Test khi `retryCount = 2` | Không thể đạt theo giới hạn cũ | Retry bị từ chối | Bổ sung test giới hạn mới |
| Test thời gian | Trước/đúng/sau 15 phút | Trước/đúng/sau 30 phút | Sinh và review lại test biên thời gian |
| Coverage | Guard true/false theo mô hình cũ | Guard true/false và path lặp mới | Tính lại coverage trên baseline mới |

Test sinh từ baseline cũ vẫn cần được giữ cùng kết quả lịch sử. Bộ test mới cần manifest trỏ tới mô hình `1.4.0`, requirement baseline mới, phiên bản generator và cấu hình. Nếu lỗi được tìm thấy ở test `retryCount = 1`, người đọc có thể lần ngược tới guard, requirement và change request đã mở rộng giới hạn.

## 11. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ version hóa tệp mô hình | Không tái lập được suite khi generator hoặc config đổi | Lưu manifest đầy đủ cho mỗi lần sinh |
| Sửa baseline cũ tại chỗ | Mất khả năng giải thích kết quả lịch sử | Tạo phiên bản mới và giữ snapshot cũ |
| Dùng tên hoặc số dòng làm ID phần tử | Liên kết hỏng khi đổi tên hoặc sắp xếp mô hình | Dùng ID ổn định và ghi quan hệ thay thế |
| Chỉ xem text diff | Bỏ sót thay đổi ý nghĩa guard hoặc đường đi | Review semantic diff và impact analysis |
| Chỉ lưu seed | Không tái lập được nếu generator, config hoặc dữ liệu đổi | Lưu model hash, generator, config, data và artifact suite |
| Ghi đè test ID hoặc kết quả cũ | Mất lịch sử và không phân biệt được suite | Tách test identity, suite identity và execution identity |
| Giữ nguyên coverage sau khi mô hình đổi | Báo cáo phần trăm sai do mẫu số thay đổi | Tính lại coverage theo từng baseline |
| Chỉ truy vết test tới mô hình | Không biết test xác minh yêu cầu nào | Duy trì liên kết requirement → model element → test |
| Tự động chấp nhận mọi test sinh | Có thể lưu test sai oracle hoặc đường đi vô nghĩa | Review test và expected result trước khi phát hành suite |
| Xóa test đã lỗi thời | Mất bằng chứng về các lần chạy cũ | Đánh dấu retired/superseded và giữ lịch sử |

## 12. Mẫu thông tin truy vết cho một test sinh

Một bản ghi test có thể chứa các trường sau, tùy định dạng công cụ:

```yaml
test_id: MBT-PAY-004
test_version: 2
suite_id: ORDER_LIFECYCLE_TP_2026_04_15
source:
  model_id: ORDER_LIFECYCLE
  model_version: 2.4.1
  model_hash: sha256:example-model-hash
  model_elements:
    - TR_RETRY
    - GD_RETRY_ALLOWED
requirements:
  - REQ-PAY-021
generation:
  generator: mbt-generator
  generator_version: 1.8.2
  criterion: transition-pair
  seed: 481516
scenario:
  initial_state: PAYMENT_FAILED
  history:
    retry_count: 2
  events:
    - RETRY_REQUESTED
expected:
  transition: REJECTED
  state_after: PAYMENT_FAILED
  retry_count_after: 2
  new_payment_request_count: 0
```

Đây là ví dụ minh họa về cấu trúc truy vết. Trong hệ thống thực tế, các trường có thể được lưu trong test management tool, file test, report generator hoặc metadata riêng. Không nhất thiết phải lặp toàn bộ manifest trong từng test nếu có liên kết ổn định tới suite manifest; nhưng test phải truy xuất được metadata đó.

## 13. Kết luận

Quản lý phiên bản mô hình giúp xác định chính xác hành vi nào được mô tả tại một thời điểm. Truy vết test sinh giúp giải thích test xuất phát từ yêu cầu và phần tử mô hình nào, được tạo bằng công cụ/cấu hình nào và đã chạy trên bản sản phẩm nào. Hai việc này cần được thực hiện cùng nhau để kết quả MBT có thể tái lập, review và duy trì qua các lần thay đổi.

Hãy dùng ID ổn định, baseline bất biến, manifest sinh test đầy đủ và liên kết nhiều chiều giữa requirement, model element, generated test, execution và defect. Khi mô hình thay đổi, so sánh phần tử và suite, phân tích tác động, sinh lại phạm vi cần thiết và tính lại coverage theo baseline mới. Nhờ đó, bộ test không chỉ là danh sách test case được tạo tự động mà còn là bằng chứng có nguồn gốc rõ ràng về những quy tắc đã được kiểm tra.
