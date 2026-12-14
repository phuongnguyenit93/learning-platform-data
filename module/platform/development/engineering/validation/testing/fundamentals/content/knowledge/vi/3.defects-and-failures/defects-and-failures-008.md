# Vai trò của kiểm thử xác nhận sửa lỗi và phòng ngừa tái diễn

> **Chương:** Sai sót và khiếm khuyết  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — nền tảng kiểm thử phần mềm, từ error, defect, failure đến verification, validation, thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, quản lý lỗi và đánh giá bao phủ theo rủi ro.

## 1. Một bản sửa “đã xong” cần bằng chứng gì?

Hãy hình dung một nền tảng bán vé xử lý thông báo từ cổng thanh toán. Khi cổng gửi lại **cùng một callback thành công**, hệ thống đôi lúc phát hành **hai biên nhận** cho một đơn. Nhóm phát triển sửa mã và đóng phiếu lỗi với ghi chú “đã thêm điều kiện kiểm tra”.

Vậy nhóm kiểm thử có thể kết luận lỗi đã hết chưa?

Chưa đủ. Ít nhất phải xác minh:

- **Failure cũ có còn xuất hiện không?** Trên phiên bản đã sửa, gửi lại cùng callback với đúng điều kiện từng gây lỗi và kiểm tra biên nhận, bản ghi giao dịch, dấu vết xử lý.
- **Cơ chế sửa có hoạt động với các biến thể quan trọng không?** Hai callback đến đồng thời; callback có mã sự kiện khác nhau nhưng cùng đơn; xử lý gặp lỗi rồi retry; dữ liệu đã có biên nhận trước đó.
- **Thay đổi có phá hỏng chức năng khác không?** Phát hành biên nhận cho đơn mới, xử lý thanh toán thất bại, hoàn tiền, thông báo khách hàng, đối soát và tích hợp.
- **Nguyên nhân nào khiến lỗi lọt qua trước đây?** Thiếu kiểm tra tính duy nhất, thiếu test đồng thời, giả định sai về đối tác, môi trường test quá đơn giản hoặc quy trình review chưa xem xét retry?
- **Cần lưu bằng chứng và kiểm soát gì để phát hiện sớm nếu lỗi tương tự tái diễn?**

Đó chính là vai trò kép của kiểm thử sau sửa lỗi: **xác nhận lỗi cụ thể được khắc phục** và **giảm khả năng lỗi cũ hoặc lỗi cùng cơ chế quay trở lại**. Hai mục tiêu có liên quan nhưng không đồng nhất.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **error, defect/fault, failure**, và giải thích vì sao quan sát failure chưa đủ để kết luận nguyên nhân gốc.
2. Phân biệt **confirmation testing (retesting)** với **regression testing**, và xác định khi nào phải thực hiện từng hoạt động.
3. Thiết kế ca kiểm thử tái hiện được lỗi trước sửa, xác nhận kết quả sau sửa với test oracle rõ ràng.
4. Phân tích tác động thay đổi để lựa chọn kiểm thử hồi quy ở cấp unit, integration, system và acceptance theo rủi ro.
5. Mô tả các biện pháp phòng ngừa tái diễn: sửa nguyên nhân, bổ sung kiểm soát, test tự động, review, CI và quan sát vận hành.
6. Ghi nhận bằng chứng, điều kiện đóng/mở lại defect và giới hạn của kết luận “đã sửa”.

## 2. Từ error đến failure: cần sửa điều gì?

Trước khi xác nhận bản sửa, phải biết **mình đang xác nhận điều gì**.

| Khái niệm | Định nghĩa thực hành | Ví dụ ở hệ thống thanh toán |
|---|---|---|
| **Error** — sai sót của con người | Nhận định, quyết định hoặc hành động sai trong phân tích, thiết kế, triển khai hay vận hành. | Kỹ sư cho rằng callback thanh toán chỉ đến đúng một lần. |
| **Defect / fault** — khiếm khuyết | Vấn đề trong yêu cầu, thiết kế, mã hoặc cấu hình có thể khiến hệ thống xử lý sai. | Bộ xử lý callback không đảm bảo một đơn chỉ phát hành một biên nhận. |
| **Failure** — biểu hiện sai khi chạy | Hành vi thực tế không đáp ứng hành vi mong đợi trong điều kiện cụ thể. | Gửi lại callback và quan sát hai biên nhận cho cùng đơn. |
| **Root cause** — nguyên nhân gốc được xác định qua điều tra | Nguyên nhân nền tảng tạo điều kiện cho defect hình thành hoặc tồn tại; có thể có nhiều nguyên nhân. | Thiếu thiết kế idempotency, thiếu ràng buộc dữ liệu và thiếu test retry. |
| **Corrective action** — hành động khắc phục | Thay đổi để xử lý nguyên nhân hoặc tác động của vấn đề đã phát hiện. | Áp dụng xử lý idempotent và kiểm soát tính duy nhất trong giao dịch. |
| **Preventive action** — hành động phòng ngừa | Cải tiến giúp giảm khả năng defect cùng cơ chế xuất hiện hoặc lọt tới người dùng. | Thêm ca kiểm thử retry/đồng thời, checklist review sự kiện bất đồng bộ, kiểm tra trong CI. |

**Lưu ý:** Một error có thể tạo ra defect; defect chỉ gây failure khi gặp điều kiện kích hoạt phù hợp. Không phải cứ có failure là lập tức biết root cause. Ví dụ, hai biên nhận có thể do xử lý callback lặp, do hai consumer cạnh tranh, do dịch vụ gửi thông báo lặp hoặc do dữ liệu cũ bị phát lại. Bản sửa chỉ nhắm tới triệu chứng trước mắt có thể chưa giải quyết cơ chế thực sự gây lỗi.

### 2.1. Hai kiểu “sửa” cần phân biệt

- **Khắc phục triệu chứng:** xóa thủ công biên nhận trùng, ẩn dòng dữ liệu hoặc retry lại một thao tác. Biện pháp có thể cần để hỗ trợ người dùng, nhưng thường không làm mất nguyên nhân.
- **Sửa nguyên nhân và tăng khả năng chịu lỗi:** làm cho xử lý callback lặp vẫn cho ra trạng thái hợp lệ, giữ dữ liệu nhất quán và tránh tác động phụ không mong muốn.

Một giải pháp mạnh có thể cần cả biện pháp phục hồi dữ liệu hiện tại lẫn thay đổi lâu dài. Kiểm thử phải xác minh **từng kết quả được cam kết**, không xem “đã sửa mã” là bằng chứng đủ.

## 3. Confirmation testing và regression testing khác nhau thế nào?

Hai thuật ngữ thường bị dùng lẫn:

**Confirmation testing** (còn gọi *retesting* hoặc kiểm thử xác nhận sửa lỗi) là chạy kiểm tra nhằm trả lời: **“Defect đã biết có được sửa thành công không?”**

**Regression testing** (kiểm thử hồi quy) là kiểm tra nhằm trả lời: **“Thay đổi này có vô tình gây failure ở hành vi vốn đã hoạt động đúng không?”**

| Tiêu chí | Confirmation testing / retest | Regression testing |
|---|---|---|
| Mục tiêu trực tiếp | Xác nhận failure cụ thể đã được loại bỏ trong điều kiện liên quan. | Phát hiện tác dụng phụ không mong muốn của thay đổi. |
| Điểm xuất phát | Defect ID, bước tái hiện, expected/actual và bản sửa. | Phân tích thay đổi, phạm vi phụ thuộc, chức năng liên quan và rủi ro hồi quy. |
| Test tiêu biểu | Gửi lại callback trùng cho đơn từng phát hành hai biên nhận. | Thanh toán bình thường, thanh toán lỗi, phát hành vé, hoàn tiền, đối soát, retry. |
| Điều kiện đánh giá | Cần biết failure trước sửa, có thể tái hiện và có expected result đáng tin. | Cần biết các hành vi phải được bảo toàn và kiểm tra đủ vùng có thể bị ảnh hưởng. |
| Kết quả mong muốn | Test từng fail nay pass trên bản sửa, không xuất hiện failure theo oracle. | Các chức năng liên quan vẫn đáp ứng yêu cầu sau thay đổi. |
| Nếu fail | Defect cũ chưa được giải quyết hoặc bản sửa chưa đủ; thường mở lại hoặc bổ sung defect theo chính sách nhóm. | Có thể phát hiện defect mới do bản sửa; ghi nhận, điều tra và liên kết thay đổi liên quan. |

Ví dụ: Sau khi sửa `BUG-104` “callback trùng tạo hai biên nhận”, chạy lại `PAY-RETRY-01` là **confirmation**. Chạy `PAY-SUCCESS-02` xác minh đơn thanh toán mới vẫn phát hành được biên nhận, `PAY-FAIL-03` xác minh thanh toán thất bại không được phát hành biên nhận là **regression**.

Một test có thể đóng **nhiều vai trò theo ngữ cảnh**. Sau khi dùng `PAY-RETRY-01` để xác nhận bug hiện tại, nhóm đưa nó vào bộ regression tự động để chặn cùng failure quay lại ở các thay đổi tương lai. Mục tiêu của lần chạy quyết định cách gọi; không bắt buộc hai bộ test tách biệt hoàn toàn.

### 3.1. “Kiểm thử lại” không đồng nghĩa “chạy lại tất cả”

- Retest tập trung vào defect đã sửa và các biến thể cần thiết để chứng minh giải pháp đủ mạnh.
- Regression tập trung vào tác động có thể phát sinh, chọn theo vùng thay đổi và mức rủi ro; đôi khi chạy toàn bộ suite nếu chi phí và rủi ro phù hợp.
- **Smoke test** chỉ kiểm tra nhanh các chức năng cốt lõi đủ để tiếp tục thử trên build; một smoke test pass không thay thế retest chi tiết hay regression liên quan.
- **Verification** giúp đối chiếu bản sửa với yêu cầu/thiết kế; **validation** giúp xác nhận hành vi sau sửa còn phù hợp với nhu cầu thực tế của người dùng. Retest và regression có thể tạo bằng chứng cho cả hai góc nhìn.

## 4. Vòng đời của một defect sau khi phát hiện

```mermaid
flowchart TD
    A["Quan sát failure, ghi defect"] --> B["Triage: tác động, độ ưu tiên, người phụ trách"]
    B --> C["Tái hiện và điều tra nguyên nhân"]
    C --> D["Đề xuất/sửa mã, dữ liệu hoặc cấu hình"]
    D --> E["Build mới, chuẩn bị dữ liệu/môi trường"]
    E --> F["Confirmation: chạy lại điều kiện gây lỗi"]
    F --> G{"Failure cũ đã hết?"}
    G -->|Không| H["Mở lại defect; bổ sung bằng chứng"]
    H --> C
    G -->|Có| I["Regression theo vùng bị ảnh hưởng"]
    I --> J{"Có tác dụng phụ không?"}
    J -->|Có| K["Ghi defect mới/liên kết thay đổi; xử lý"]
    K --> C
    J -->|Không| L["Đánh giá coverage, giới hạn, rủi ro tồn dư"]
    L --> M["Đóng defect theo tiêu chí; cập nhật test/CI và theo dõi"]
```

Sơ đồ mô tả luồng phổ biến, không bắt buộc mọi nhóm dùng đúng tên trạng thái. Một defect có thể trải qua `New → Triaged → In Progress → Fixed/Ready for QA → Verified → Closed`, hoặc được `Reopened` khi xác minh thất bại. **Trạng thái “Fixed” do người sửa cập nhật chưa đồng nghĩa “Verified”**; và “Closed” chỉ nói rằng các tiêu chí đóng lỗi của nhóm đã được thỏa, không phải bảo đảm hệ thống không còn defect tương tự.

### 4.1. Khi nào đủ thông tin để bắt đầu sửa?

Một defect report có ích thường bao gồm:

| Thành phần | Nội dung trong ví dụ |
|---|---|
| ID, tiêu đề | `BUG-104`: Callback thành công lặp dẫn đến phát hành hai biên nhận cho một đơn. |
| Phiên bản/môi trường | Build `v2.1.0-rc1`, staging; cổng thanh toán sandbox, database kiểm thử. |
| Điều kiện trước | Đơn `ORD-TEST-104` chưa có biên nhận, sự kiện đã được xác nhận thành công. |
| Các bước tái hiện | Gửi cùng callback hai lần theo thứ tự hoặc gần đồng thời. |
| Kết quả mong đợi | Tối đa một biên nhận hợp lệ cho một đơn theo quy tắc nghiệp vụ. |
| Kết quả thực tế | Hai bản ghi biên nhận được tạo, có hai mã biên nhận khác nhau. |
| Bằng chứng | Request ID, thời gian, trace, câu truy vấn đối soát; dữ liệu nhạy cảm đã che. |
| Tác động | Có thể làm người dùng nhận hai thông báo và gây sai lệch đối soát. |
| Severity/priority | Đánh giá riêng mức tác động và mức ưu tiên, kèm căn cứ. |

Đây là **ví dụ giả định**. Hai biên nhận không tự động chứng minh khách bị trừ tiền hai lần; muốn xác nhận hậu quả tài chính phải đối soát thêm lịch sử lệnh thu tiền thực tế. Phân biệt rõ *những gì đã quan sát* và *những điều chỉ suy luận* giúp tránh sửa nhầm nguyên nhân.

## 5. Thiết kế kiểm thử xác nhận bản sửa đáng tin cậy

### Bước 1: Lưu lại hành vi trước khi sửa

Cần có **đường cơ sở (baseline)** đủ để chứng minh test thực sự bắt được lỗi:

1. Ghi phiên bản chứa lỗi, cấu hình, dữ liệu và bước tái hiện.
2. Mô tả expected result từ quy tắc nghiệp vụ, không lấy hành vi hiện tại làm “đúng”.
3. Lưu actual result, log và mã giao dịch liên quan; che bí mật và dữ liệu cá nhân.
4. Kiểm tra điều kiện tái hiện có ổn định không; nếu lỗi chỉ xảy ra khi có tranh chấp đồng thời, cần điều khiển thời điểm và ghi nhận số lần thử.

Với defect không tái hiện ổn định, vẫn có thể điều tra bằng log và giám sát, nhưng **không thể nói “đã sửa chắc chắn” chỉ vì chạy một lần không thấy failure**.

### Bước 2: Xác định test oracle

**Test oracle** là căn cứ xác định kết quả đúng/sai: yêu cầu, quy tắc nghiệp vụ, invariant của dữ liệu, mô hình tham chiếu hoặc phép đối soát độc lập.

Với ví dụ callback:

- Một đơn đã thanh toán thành công có **tối đa một biên nhận chính** theo quy tắc ví dụ.
- Callback lặp không làm tăng số lượng biên nhận, vé hoặc yêu cầu thu tiền.
- Ghi nhận xử lý sự kiện và thay đổi nghiệp vụ phải nhất quán, kể cả khi có lỗi giữa chừng.
- Callback không hợp lệ hoặc thanh toán chưa thành công không tạo biên nhận.

Chỉ kiểm tra HTTP status `200` là yếu: API có thể trả 200 trong khi database tạo bản ghi trùng. Chỉ kiểm tra số lượng biên nhận cũng chưa đủ nếu hệ thống đã gửi hai yêu cầu thu tiền ra bên ngoài. **Chọn oracle phủ các tác động phụ cần bảo đảm**, gắn với phạm vi thực tế của luồng đã thử.

### Bước 3: Tạo dữ liệu và môi trường có thể kiểm soát

- Tạo đơn kiểm thử riêng và dọn dữ liệu sau chạy, tránh ảnh hưởng giữa các test.
- Dùng ID sự kiện, ID đơn, trạng thái thanh toán, số lượng biên nhận có thể truy vết.
- Ghi rõ sandbox hay đối tác thật, loại database, cơ chế queue, retry và số consumer.
- Với test đồng thời, sử dụng đồng bộ hóa/barrier hoặc công cụ tạo tải để buộc các yêu cầu chạm nhau ở thời điểm quan trọng.
- Đảm bảo bản dựng chứa bản sửa thực sự đang chạy; ghi commit/build và cấu hình feature flag.
- Không dùng dữ liệu thẻ thật, token thật hoặc log nhạy cảm trong báo cáo chia sẻ.

### Bước 4: Chạy lại đúng failure, rồi mở rộng các biến thể quan trọng

| Test ID | Dữ liệu/tình huống | Expected result |
|---|---|---|
| `PAY-RETRY-01` | Gửi **cùng mã sự kiện** thành công hai lần, tuần tự. | Một biên nhận; không phát sinh tác động phụ trùng. |
| `PAY-RETRY-02` | Hai callback có **mã sự kiện khác nhau**, cùng xác nhận một đơn. | Không tạo biên nhận thứ hai nếu quy tắc chỉ cho một. |
| `PAY-RACE-03` | Hai callback trùng đến **đồng thời** ở hai consumer. | Ràng buộc bất biến được giữ vững; không tạo hai biên nhận. |
| `PAY-RECOVERY-04` | Quá trình ghi dữ liệu gặp lỗi trước khi commit, sau đó callback được gửi lại. | Không mất xử lý hợp lệ, không ghi trạng thái nửa chừng. |
| `PAY-STATE-05` | Callback thanh toán thất bại hoặc chưa xác nhận. | Không phát hành biên nhận thành công. |
| `PAY-SEC-06` | Callback không vượt qua xác thực/chữ ký theo giao thức tích hợp. | Từ chối xử lý nghiệp vụ; không có biên nhận. |
| `PAY-NEW-07` | Đơn khác nhận callback hợp lệ. | Biên nhận được tạo đúng cho đơn đó, không bị chặn nhầm. |

Nhóm không nhất thiết phải xây dựng mọi test ngay lập tức, nhưng phải biết **rủi ro của trường hợp chưa thử** và lý do lựa chọn. Một test chỉ gửi trùng callback tuần tự có thể pass dù triển khai còn **race condition** khi hai callback chạy đồng thời.

### Bước 5: So sánh trước/sau cùng một tiêu chí

| Thông tin | Trước sửa `rc1` | Sau sửa `rc2` |
|---|---|---|
| Test | `PAY-RETRY-01` | `PAY-RETRY-01` |
| Dữ liệu/điều kiện | Cùng một sự kiện thành công gửi hai lần | Dữ liệu được tái tạo tương đương, cùng điều kiện |
| Expected | 1 biên nhận | 1 biên nhận |
| Actual | 2 biên nhận | 1 biên nhận |
| Kết quả | **Fail**, đã quan sát failure | **Pass** trên build đã sửa |
| Bằng chứng | Log, bản ghi đối soát và request ID trước sửa | Log, bản ghi đối soát và request ID sau sửa |

Bảng trên chỉ **minh họa**. Test pass trên `rc2` là bằng chứng xác nhận failure `PAY-RETRY-01` không còn xảy ra trong điều kiện đó. Để kết luận bản sửa giải quyết được nguyên nhân, nhóm còn phải xem các biến thể retry, song song và hồi quy liên quan.

### Bước 6: Ghi kết quả và quyết định defect

Một trường hợp xác nhận nên được đánh dấu:

- **Pass:** actual phù hợp expected trên đúng build và điều kiện; đính kèm bằng chứng.
- **Fail:** failure còn tái hiện hoặc xuất hiện hành vi sai; ghi bước, log, liên kết defect và chuyển trạng thái theo quy trình.
- **Blocked:** không thể kiểm tra do môi trường/phụ thuộc; không được ngầm xem là đã sửa.
- **Not run:** chưa thực thi; cần chỉ rõ mức rủi ro và kế hoạch.

Khi fail sau bản sửa, nên **mở lại defect cũ** nếu đúng cùng vấn đề chưa được giải quyết. Nếu phát hiện failure mới khác biệt (chẳng hạn bản sửa chặn cả thanh toán hợp lệ), có thể tạo defect mới và liên kết đến thay đổi hoặc defect gốc. Quy tắc cụ thể phụ thuộc hệ thống quản lý lỗi, nhưng phải giữ lịch sử và truy vết.

## 6. Ví dụ kỹ thuật: khắc phục lỗi callback không idempotent

### 6.1. Triển khai chứa nguy cơ

Đoạn mã Python sau chỉ nhằm minh họa cơ chế, không đại diện cho một hệ thống thanh toán hoàn chỉnh:

```python
def on_payment_success(event, receipt_repository):
    # Được gọi mỗi khi nhận một callback thành công.
    receipt_repository.create(
        order_id=event.order_id,
        payment_id=event.payment_id,
    )
```

Nếu cổng thanh toán gửi lại cùng sự kiện, hàm tạo thêm biên nhận. Vấn đề không được giải quyết bằng cách yêu cầu “đối tác đừng gửi trùng” vì nhiều giao thức gửi sự kiện bất đồng bộ có cơ chế retry; xử lý lặp phải được xem xét trong thiết kế nếu hợp đồng tích hợp cho phép.

Một bản sửa ban đầu có thể kiểm tra trước khi tạo:

```python
def on_payment_success(event, receipt_repository):
    if not receipt_repository.exists(order_id=event.order_id):
        receipt_repository.create(
            order_id=event.order_id,
            payment_id=event.payment_id,
        )
```

Đoạn này có thể xử lý trường hợp **tuần tự**, nhưng hai consumer có thể cùng thấy `exists == False` rồi cùng `create`. Đây là lỗi **check-then-act race**. Confirmation test tuần tự có thể xanh trong khi nguy cơ trùng khi đồng thời vẫn tồn tại.

### 6.2. Hướng thiết kế kiểm soát chặt chẽ hơn

Một mô hình thường dùng là đặt **ràng buộc duy nhất ở kho dữ liệu** và thực hiện cập nhật trong **giao dịch nguyên tử**. Với quy tắc minh họa “một đơn có tối đa một biên nhận chính”:

```sql
-- Ví dụ PostgreSQL; tên bảng/cột chỉ để minh họa.
CREATE UNIQUE INDEX uq_receipt_order_id
ON receipts (order_id);

-- Trong một giao dịch, chỉ tạo biên nhận nếu chưa có.
BEGIN;

INSERT INTO receipts (order_id, payment_id)
VALUES (:order_id, :payment_id)
ON CONFLICT (order_id) DO NOTHING;

COMMIT;
```

Trong triển khai thực tế, phải xác nhận tính hợp lệ của sự kiện, chữ ký, trạng thái thanh toán, quan hệ đơn–giao dịch, xử lý lỗi, thứ tự sự kiện và các tác động phụ liên quan. Ghi nhận event đã xử lý và chuyển trạng thái đơn cũng cần cơ chế nhất quán. **Ràng buộc duy nhất trên bảng biên nhận không tự bảo đảm việc gọi cổng thu tiền hoặc gửi thông báo ngoài database chỉ xảy ra một lần.** Những tác động phụ đó cần thiết kế idempotency/transactional outbox hoặc cơ chế tương ứng và có test riêng.

### 6.3. Test mức integration kiểm tra trạng thái bền vững

Ví dụ khung kiểm thử bằng Python với repository thử nghiệm:

```python
def test_same_callback_twice_creates_one_receipt(
    payment_handler, receipt_repository, event_factory
):
    event = event_factory(
        event_id="evt-repeat-104",
        order_id="ORD-104",
        payment_id="PAY-104",
        status="succeeded",
    )

    payment_handler.handle(event)
    payment_handler.handle(event)

    receipts = receipt_repository.find_by_order_id("ORD-104")
    assert len(receipts) == 1
    assert receipts[0].payment_id == "PAY-104"
```

Đây là **khung ví dụ**, giả định fixture và repository tồn tại trong dự án. Khi muốn kiểm tra tác động phụ ngoài DB, cần dùng fake/spy phù hợp hoặc môi trường tích hợp có thể đối soát và khẳng định số lần thực thi có ý nghĩa nghiệp vụ.

Test đồng thời cần điều khiển lịch thực thi đủ để chạm đúng vùng tranh chấp, ví dụ:

```text
Chuẩn bị:
  - Tồn tại một đơn hợp lệ chưa có biên nhận.
  - Hai worker/consumer độc lập có thể nhận cùng sự kiện.

Thực thi:
  - Khởi động hai consumer và giữ cả hai trước thao tác tạo biên nhận.
  - Cho phép chúng tiếp tục cùng lúc.
  - Chờ cả hai hoàn tất và truy vấn trạng thái bền vững.

Oracle:
  - Có tối đa một biên nhận hợp lệ cho đơn.
  - Không xuất hiện bản ghi/giao dịch/đầu ra nghiệp vụ trùng.
  - Hệ thống báo trạng thái xử lý hoặc retry đúng quy tắc.

Lưu bằng chứng:
  - Build/commit, worker ID, thời điểm, request ID,
    kết quả chạy, log và dữ liệu đối soát.
```

Chạy nhiều lần có thể tăng cơ hội quan sát lỗi đồng thời, nhưng **không chứng minh tuyệt đối tính đúng**. Cần kết hợp việc đọc cơ chế nhất quán, kiểm tra ràng buộc ở database, kiểm thử trong điều kiện tải đại diện và theo dõi production.

## 7. Chọn regression test theo phân tích tác động thay đổi

Sau khi sửa `BUG-104`, câu hỏi tiếp theo là: **“Những hành vi nào có thể đã bị ảnh hưởng?”**

Một bản sửa nhỏ trên một hàm chung có thể tác động tới nhiều luồng. Không nên chọn regression chỉ dựa vào số file thay đổi hoặc chỉ chạy unit test của hàm đó.

### 7.1. Lập bản đồ tác động

Phân tích ít nhất bốn lớp:

1. **Thay đổi trực tiếp:** hàm xử lý callback, truy vấn database, ràng buộc duy nhất, cấu hình retry.
2. **Caller và đường đi dữ liệu:** dịch vụ nhận sự kiện, hàng đợi, phát hành vé, thông báo, trạng thái đơn.
3. **Phụ thuộc và tích hợp:** cổng thanh toán sandbox, dịch vụ đối soát, hệ thống email, kho dữ liệu, lịch sử giao dịch.
4. **Bất biến nghiệp vụ và yêu cầu phi chức năng:** chỉ một biên nhận, không mất sự kiện hợp lệ, hiệu năng chấp nhận được khi nhiều callback, phân quyền và xác thực callback.

```mermaid
flowchart LR
    A["Bản sửa xử lý callback"] --> B["Biên nhận / trạng thái đơn"]
    A --> C["Ghi nhận sự kiện / retry"]
    A --> D["Database / giao dịch"]
    B --> E["Phát hành vé / thông báo"]
    B --> F["Đối soát / hoàn tiền"]
    C --> G["Giao nhận lặp / đồng thời"]
    D --> H["Tải, khóa và lỗi phục hồi"]
```

Các nhánh là gợi ý **vùng tác động tiềm năng**, không phải khẳng định mọi triển khai đều có đúng các dịch vụ này.

### 7.2. Ma trận chọn test hồi quy

| Vùng ảnh hưởng | Failure có thể phát sinh từ bản sửa | Cấp độ/loại test phù hợp | Mức ưu tiên minh họa |
|---|---|---|---|
| Xử lý sự kiện thành công | Sự kiện hợp lệ bị chặn nhầm, không cấp biên nhận. | Unit, integration: event hợp lệ đơn mới. | Rất cao |
| Retry và xử lý lặp | Mất sự kiện khi xử lý thất bại giữa chừng hoặc tạo trùng. | Integration: retry sau crash, trùng mã sự kiện, đồng thời. | Rất cao |
| Đồng bộ trạng thái đơn | Biên nhận được tạo nhưng đơn vẫn ở trạng thái chờ. | Integration/system: trạng thái và bản ghi nhất quán. | Cao |
| Phát hành vé và gửi thông báo | Biên nhận đúng nhưng phát hành hai vé hoặc hai email không mong muốn. | System/end-to-end: kiểm chứng kết quả cuối và tác động phụ. | Cao |
| Thanh toán thất bại/hủy | Bản sửa xử lý cả callback không thành công như thành công. | Unit/integration: trạng thái và quyền tạo biên nhận. | Cao |
| Hoàn tiền, đối soát | Luồng liên quan không tìm được biên nhận hoặc đối soát sai. | Integration/acceptance: kịch bản nghiệp vụ quan trọng. | Cao |
| Hiệu năng dưới tải | Khóa hoặc giao dịch mới gây tranh chấp, timeout, deadlock. | Performance/concurrency: đo độ trễ, thông lượng, lỗi. | Theo tải dự kiến |
| Xác thực sự kiện | Callback không hợp lệ vẫn đi vào luồng ghi dữ liệu. | Security/integration: chữ ký, quyền, replay không hợp lệ. | Cao |

Ưu tiên cần dựa trên **khả năng thay đổi chạm tới luồng đó, hậu quả nếu hỏng và sức mạnh của bằng chứng hiện có**. “Rất cao” trong bảng chỉ là thứ tự thực hành cho ví dụ, không thay thế đánh giá rủi ro của hệ thống thật.

### 7.3. Hồi quy không nhất thiết chỉ có test tự động

- **Unit test tự động** chạy nhanh để kiểm tra điều kiện, chuyển trạng thái và các bất biến nhỏ.
- **Integration test** xác minh giao dịch, dịch vụ, hàng đợi và hợp đồng giữa thành phần, nơi nhiều defect do retry và concurrency lộ ra.
- **System/end-to-end test** kiểm tra hành trình người dùng cùng các tác động qua nhiều dịch vụ.
- **Acceptance test** xác nhận các kết quả nghiệp vụ quan trọng còn phù hợp nhu cầu thực tế.
- **Manual/exploratory testing** hữu ích khi thay đổi có thể ảnh hưởng thông báo, xử lý lỗi hoặc trải nghiệm ngoài các kịch bản định trước.
- **Performance/security/resilience testing** cần bổ sung nếu thay đổi liên quan tải, truy cập, lỗi mạng, phục hồi hoặc dữ liệu nhạy cảm.

Tập test hồi quy nên cân đối **tốc độ phản hồi** và **rủi ro chưa được kiểm chứng**. Bộ nhỏ chạy mỗi commit, bộ rộng chạy trước release hoặc theo lịch là một mô hình phổ biến; lịch cụ thể phụ thuộc chi phí và mức độ quan trọng của sản phẩm.

## 8. Phòng ngừa tái diễn ở nhiều lớp

**Confirmation testing** xác nhận bản sửa cho defect cụ thể. **Regression testing** tìm tác dụng phụ và giúp phát hiện lỗi cũ trong các thay đổi sau này. Nhưng muốn **giảm khả năng tái diễn một cách bền vững**, chỉ thêm một test thường chưa đủ.

### 8.1. Năm lớp phòng ngừa

| Lớp | Câu hỏi | Ví dụ hành động |
|---|---|---|
| **Thiết kế và yêu cầu** | Yêu cầu đã mô tả hành vi khi sự kiện lặp, đến sai thứ tự, timeout chưa? | Bổ sung quy tắc idempotency, invariant và tiêu chí chấp nhận. |
| **Triển khai và dữ liệu** | Có control chịu lỗi ngay cả khi hai worker chạy đồng thời không? | Ràng buộc unique, giao dịch nguyên tử, state machine, cơ chế outbox khi cần. |
| **Kiểm thử và dữ liệu test** | Có test bắt được điều kiện tái diễn trên bản sửa và trên build sau không? | Thêm ca retry, concurrent test, fault injection, bộ dữ liệu đối soát. |
| **Quy trình chất lượng** | Review, CI và quy tắc merge có phát hiện việc bỏ qua control hoặc test không? | Checklist code review cho xử lý bất đồng bộ, yêu cầu test phù hợp trên PR. |
| **Quan sát và phản ứng** | Nếu failure lọt production, có phát hiện sớm và giảm hậu quả được không? | Cảnh báo biên nhận trùng, đối soát tự động, runbook xử lý và phân công trực. |

Không có lớp nào là bảo đảm tuyệt đối. Kết hợp các lớp giúp tăng khả năng phòng ngừa, phát hiện và phục hồi.

### 8.2. Phân tích nguyên nhân gốc mà không quy chụp

Sau sự cố, nhóm có thể dùng **5 Whys**, sơ đồ xương cá hoặc phân tích timeline để tìm nguyên nhân kỹ thuật và quy trình. Ví dụ:

| Câu hỏi | Giả thuyết cần được xác minh |
|---|---|
| Vì sao có hai biên nhận? | Hai lần xử lý callback cùng tạo bản ghi. |
| Vì sao cả hai lần xử lý đều tạo được? | Chưa có control duy nhất/atomic phù hợp. |
| Vì sao control bị thiếu? | Thiết kế giả định mỗi callback chỉ được giao một lần. |
| Vì sao giả định không được phát hiện? | Yêu cầu hoặc hợp đồng tích hợp chưa làm rõ retry/at-least-once delivery. |
| Vì sao test không chặn được? | Bộ test chỉ kiểm tra happy path, chưa có test callback lặp/đồng thời. |

Các dòng là **giả thuyết minh họa**, không phải kết luận điều tra sẵn có. Cần đối chiếu mã, log, tài liệu và trao đổi với người liên quan. Thực tế có thể có nhiều nhánh nguyên nhân; dừng ở câu “lập trình viên bất cẩn” thường không tạo ra biện pháp phòng ngừa đủ mạnh.

### 8.3. Từ nguyên nhân tới hành động đo được

| Phát hiện qua điều tra | Hành động khắc phục/phòng ngừa | Bằng chứng cần có |
|---|---|---|
| Thiếu tính nguyên tử khi tạo biên nhận | Áp dụng ràng buộc dữ liệu và giao dịch phù hợp. | Unit/integration test, test concurrency, đối soát DB. |
| Test chưa có trường hợp retry | Bổ sung test tự động và dữ liệu tái hiện. | Test fail trên bản lỗi, pass trên bản sửa; CI chạy trên các thay đổi liên quan. |
| Tích hợp chưa mô tả giao nhận lặp | Cập nhật hợp đồng, yêu cầu và checklist thiết kế. | Review được ghi nhận; acceptance criteria kiểm chứng được. |
| Không có cảnh báo biên nhận trùng | Xây truy vấn/metric đối soát, cảnh báo và runbook. | Kiểm tra cảnh báo bằng dữ liệu giả lập và quy trình ứng phó. |
| Thiếu đánh giá ảnh hưởng hồi quy | Thiết lập checklist chọn test theo dependency và risk. | PR thể hiện phân tích tác động, kết quả kiểm thử phù hợp. |

Mỗi hành động nên có **người phụ trách, điều kiện hoàn thành và cách xác minh hiệu quả**. Chỉ tạo ticket “ngăn lỗi tái diễn” mà không có tiêu chí xác nhận sẽ khó biết đã cải tiến được gì.

## 9. Biến ca tái hiện lỗi thành “lưới bảo vệ” trong CI

Một cách phòng ngừa có giá trị là giữ lại test từng phát hiện defect và biến nó thành test hồi quy có thể chạy thường xuyên.

### 9.1. Từ defect report tới test tự động

Quy trình thực hành:

1. **Rút ra quy tắc bất biến:** ví dụ “không hơn một biên nhận chính cho một đơn”.
2. **Viết test có khả năng fail trên phiên bản chứa lỗi** hoặc chứng minh bằng log/baseline nếu lỗi khó tái hiện.
3. **Sửa nguyên nhân**, bảo đảm test pass trên bản sửa.
4. **Bổ sung các trường hợp biên và biến thể** có liên quan trực tiếp tới cơ chế lỗi.
5. **Đưa test vào cấp độ phù hợp:** unit nhanh cho logic; integration cho trạng thái bền vững và giao dịch; một số end-to-end cho hành trình quan trọng.
6. **Chạy trong CI trên thay đổi có liên quan**, lưu kết quả theo commit/build và điều tra test flaky.
7. **Theo dõi tín hiệu production** với các kịch bản không thể mô phỏng đầy đủ trước phát hành.

Đưa test vào CI **chưa đủ** nếu test thường bị skip, assertion sai, dữ liệu phụ thuộc test khác hoặc kết quả flaky bị bỏ qua. Test nên độc lập, có thể chạy lặp, dễ tìm nguyên nhân khi fail và phản ánh một rủi ro rõ ràng.

### 9.2. Thiết kế test để tránh “xanh giả”

| Lỗi trong kiểm thử | Vì sao nguy hiểm? | Cách hạn chế |
|---|---|---|
| Chỉ assert mã HTTP `200` | Không kiểm tra dữ liệu/trạng thái cuối. | Kiểm tra DB hoặc đầu ra nghiệp vụ bằng oracle đáng tin. |
| Test không đảm bảo điều kiện lỗi xảy ra | Concurrency test có thể chạy tuần tự ngoài ý muốn. | Điều khiển lịch thực thi, bổ sung kiểm tra cơ chế nhất quán. |
| Tái sử dụng dữ liệu từ test khác | Test pass vì biên nhận đã tồn tại hoặc trạng thái bị nhiễm. | Tạo dữ liệu riêng, reset/dọn môi trường, bảo đảm cô lập. |
| Dùng mock che mất hành vi quan trọng | Mock không tái hiện retry/transaction của hệ thống thật. | Có integration test đại diện bên cạnh unit test. |
| Test bị skip hoặc chỉ chạy tùy chọn | Bản sửa sau có thể phá logic mà pipeline không phát hiện. | Theo dõi test skip, xác định suite bắt buộc theo rủi ro. |
| Test flaky bị “rerun tới khi xanh” | Che khuất failure thực, làm giảm độ tin cậy báo cáo. | Điều tra nguồn nondeterminism, lưu lịch sử, xử lý test không ổn định. |
| Chỉ giữ test đúng happy path | Không bảo vệ các điều kiện từng gây lỗi. | Bổ sung retry, trạng thái sai, giá trị biên, lỗi phụ thuộc. |

### 9.3. Test thủ công cũng góp phần phòng ngừa

Không phải lỗi nào cũng cần hoặc có thể tự động hóa ngay. Với defect giao diện/phối hợp nghiệp vụ, kiểm thử thủ công có thể phát hiện phản hồi gây nhầm lẫn hoặc hành vi không được đặc tả. Tuy nhiên, cần tài liệu hóa:

- Điều kiện bắt đầu, dữ liệu và các bước.
- Expected/actual và bằng chứng.
- Nhận định về biến thể/rủi ro ngoài kịch bản.
- Điều kiện để sau này có thể tự động hóa phần ổn định.

Độ tin cậy đến từ **chất lượng quan sát và khả năng truy vết**, không chỉ từ việc công cụ có chạy tự động hay không.

## 10. Bằng chứng cần thiết trước khi đóng defect

Một phiếu lỗi được xác minh kỹ thường có các thông tin sau:

| Trường | Ví dụ ghi nhận |
|---|---|
| Defect | `BUG-104` — callback lặp phát hành hai biên nhận. |
| Nguyên nhân/giải pháp | Phân tích race condition; bản sửa thêm kiểm soát nhất quán và unique constraint. |
| Bản dựng xác minh | `v2.1.0-rc2`, commit tham chiếu, cấu hình liên quan. |
| Môi trường | Staging với database hỗ trợ ràng buộc như production; mô tả phần giả lập. |
| Confirmation | `PAY-RETRY-01` pass; actual một biên nhận sau hai callback. |
| Các biến thể | `PAY-RETRY-02`, `PAY-RACE-03`, `PAY-RECOVERY-04` và trạng thái tương ứng. |
| Regression | Danh sách test liên quan đã chạy, kết quả và test chưa chạy/blocked. |
| Bằng chứng | Link log/trace, bảng đối soát, báo cáo chạy test, thời điểm. |
| Rủi ro còn lại | Chưa thử tải theo mức cao nhất dự kiến; kế hoạch kiểm tra hoặc giảm thiểu. |
| Quyết định | QA xác minh theo tiêu chí; chủ sản phẩm/người có thẩm quyền đánh giá phát hành nếu cần. |

### 10.1. Gợi ý tiêu chí đóng lỗi

1. Có bằng chứng về **điều kiện gây failure ban đầu**, hoặc nêu rõ vì sao không thể tái hiện.
2. Đã kiểm tra trên build chứa bản sửa, với oracle xác định được và điều kiện phù hợp.
3. Các biến thể rủi ro cao của cùng cơ chế đã được xử lý hoặc còn tồn đọng có ghi rõ.
4. Regression liên quan hoàn tất theo phạm vi đã chọn; phát hiện mới được xử lý đúng quy trình.
5. Dữ liệu và trạng thái bị ảnh hưởng trước sửa đã có phương án xử lý nếu cần.
6. Test phòng ngừa/biện pháp kiểm soát và người phụ trách được ghi nhận.
7. Mọi **giới hạn kiểm thử** và rủi ro chưa xác minh được minh bạch với người quyết định.

Đóng một defect theo quy trình là quyết định quản lý trạng thái công việc. **Nó không chứng minh hệ thống hoàn toàn không còn lỗi**, cũng không tự động đồng nghĩa đủ điều kiện phát hành toàn bộ sản phẩm.

### 10.2. Khi nào mở lại?

- Failure cũ vẫn xuất hiện trên đúng build có bản sửa trong điều kiện cần hỗ trợ.
- Bản sửa xử lý một đường đi nhưng bỏ sót biến thể cùng nguyên nhân; ví dụ tuần tự pass nhưng concurrent fail.
- Cơ chế mới gây tái diễn sau khi cấu hình hoặc triển khai thay đổi.

Nếu điều tra cho thấy failure mới do một nguyên nhân độc lập, có thể tạo phiếu mới và **liên kết** tới bug gốc hoặc commit thay đổi. Tránh xóa hoặc sửa lịch sử nhằm biến test fail thành pass.

## 11. Đánh giá hiệu quả phòng ngừa tái diễn

Nếu chỉ đo “bao nhiêu bug đã đóng”, nhóm có thể bỏ sót việc chất lượng kiểm thử và biện pháp kiểm soát có thực sự tốt hơn không. Nên dùng một **tập tín hiệu bổ trợ**.

| Chỉ số/tín hiệu | Ý nghĩa cần quan sát | Giới hạn |
|---|---|---|
| **Tỷ lệ defect mở lại** | Số defect đã được đánh dấu fixed/verified nhưng phải mở lại trong một kỳ, chia cho tập defect phù hợp. | Phụ thuộc quy tắc trạng thái và cách phân loại; không quy kết cho cá nhân. |
| **Defect escape/production defects** | Defect được phát hiện sau khi phát hành, phân loại theo mức tác động và nguồn gốc. | Chịu ảnh hưởng bởi mức sử dụng, độ quan sát và tốc độ báo cáo. |
| **Repeat occurrence** | Cùng một kiểu failure/cơ chế xuất hiện ở phiên bản hoặc thành phần khác. | Phải định nghĩa “cùng cơ chế”; trùng triệu chứng chưa chắc trùng nguyên nhân. |
| **Coverage theo rủi ro** | Kịch bản ưu tiên cao có ca kiểm thử và kết quả thực thi phù hợp chưa? | Số lượng test không tự phản ánh chất lượng oracle hoặc điều kiện thử. |
| **Độ ổn định của test** | Test quan trọng có flaky, skip hoặc phụ thuộc môi trường không? | “Pass nhiều” vẫn có thể bỏ sót kịch bản chưa được định nghĩa. |
| **Hiệu lực control** | Có bằng chứng thử giới hạn, rollback, cảnh báo, đối soát và phục hồi không? | Thử trong môi trường khác production còn giới hạn ngoại suy. |
| **Thời gian phát hiện và khắc phục** | Bao lâu từ failure đến phát hiện, phân tích, sửa và xác minh? | Chỉ số tốc độ không thể thay thế đánh giá hậu quả. |

Ví dụ, tỷ lệ defect được mở lại trong một kỳ có thể tính theo **số defect mở lại / số defect từng được đánh dấu fixed trong kỳ và đủ thời gian theo dõi**, nhưng phải ghi rõ mẫu số, khoảng thời gian và quy tắc xử lý trường hợp cũ. Không nên biến số liệu ít hoặc không đồng nhất thành kết luận chắc chắn.

Nhóm cần kiểm tra xu hướng qua nhiều kỳ, kết hợp review chất lượng defect report, môi trường kiểm thử và hậu quả thực tế. **Mục tiêu là học và cải thiện hệ thống**, không sử dụng các số liệu thô để đánh giá năng lực một cá nhân.

## 12. Giới hạn: kiểm thử không thể bảo đảm “không bao giờ tái diễn”

Ngay cả khi confirmation và regression đều pass, một số nguồn bất định vẫn còn:

- Không thể kiểm tra mọi đầu vào, thứ tự sự kiện, mức tải, điểm lỗi và trạng thái dữ liệu.
- Lỗi đồng thời/phân tán có thể phụ thuộc lịch thực thi rất hiếm; một số lần chạy xanh không chứng minh không còn race condition.
- Mocks và sandbox có thể khác hành vi thực của cổng thanh toán hoặc dịch vụ phụ thuộc.
- Cấu hình, database migration, phiên bản thư viện, thời gian và dữ liệu có thể đổi sau lần chạy.
- Bản sửa đúng trong phạm vi yêu cầu hiện tại có thể không đáp ứng quy tắc nghiệp vụ mới sau này.
- Một test tự động có thể có oracle yếu, bị skip hoặc mất giá trị khi implementation thay đổi.

Vì vậy nên nói: **“Defect đã được xác nhận sửa trong các điều kiện kiểm thử cụ thể, bộ regression liên quan đạt, các giới hạn và rủi ro còn lại đã được ghi nhận.”** Không nói: “Lỗi đã được loại bỏ vĩnh viễn trong mọi tình huống.”

Để giảm tác động khi sự cố xuất hiện lại, cần **giám sát production** như đếm biên nhận trùng theo đơn, kiểm tra dữ liệu bất thường, cảnh báo lỗi hàng đợi, khả năng tạm dừng luồng và quy trình đối soát/khôi phục. Cơ chế phát hiện phải được thử và có người phụ trách phản ứng; chỉ xây dashboard mà không có hành động tương ứng chưa phải bảo đảm.

## 13. Bài tập tình huống: bản sửa phân quyền đã đủ chưa?

Một hệ thống báo cáo cho phép người dùng tải báo cáo theo nhóm làm việc. Test phát hiện tài khoản thuộc nhóm A đôi lúc truy cập được URL tải báo cáo của nhóm B. Nhóm phát triển sửa API bằng cách kiểm tra `groupId` trong token và báo `Fixed`.

Trong đợt xác minh:

- Test `AUTH-01`: thành viên nhóm A không tải được báo cáo nhóm B qua endpoint chính — **pass**.
- Test `AUTH-02`: thành viên nhóm A tải được báo cáo của nhóm A — **pass**.
- Test `AUTH-03`: truy cập đường dẫn tải trực tiếp đã được cache — **chưa chạy**.
- Test `AUTH-04`: token cũ sau khi người dùng bị chuyển nhóm — **blocked** do môi trường không mô phỏng được thay đổi thành viên.
- Không có thông tin về đường dẫn xuất báo cáo qua batch job.

**Câu hỏi tự luyện:**

1. Test nào là confirmation, test nào là regression? Vì sao?
2. Có thể đóng defect và phát hành ngay chỉ vì hai test đầu pass không?
3. Cần bổ sung test, bằng chứng và biện pháp phòng ngừa nào?

**Phân tích tham khảo:**

1. `AUTH-01` là confirmation cho tình huống truy cập trái phép đã biết. `AUTH-02` là regression bảo đảm thành viên hợp lệ vẫn dùng được chức năng. `AUTH-03`, `AUTH-04` là biến thể có liên quan trực tiếp đến an ninh và ảnh hưởng của thay đổi.
2. Chưa đủ để kết luận toàn bộ đường đi phân quyền đã an toàn. Test truy cập qua cache chưa chạy, trường hợp token cũ bị blocked và đường đi qua batch job chưa có bằng chứng. Một failure phân quyền có thể gây lộ dữ liệu, vì vậy cần đánh giá rủi ro theo tác động thay vì chỉ đếm pass.
3. Bổ sung test cấp API/integration và end-to-end qua cache, liên kết tải trực tiếp, token hết hạn/thu hồi, phân quyền ở batch job; kiểm tra control phân quyền tại nơi đọc dữ liệu hoặc lớp bảo vệ thích hợp, ghi log truy cập và cảnh báo. Thiết kế test hồi quy tự động cho ma trận vai trò–tài nguyên và ghi điều kiện phát hành cho người có thẩm quyền.

Điểm mấu chốt là **xác nhận một đường đi được sửa không đồng nghĩa tất cả đường đi có chung nguy cơ đã được kiểm soát**.

## 14. Checklist thực hành cho mỗi bản sửa defect

### Trước khi sửa

- [ ] Defect có mã, mô tả impact và expected/actual rõ ràng.
- [ ] Đã ghi build, môi trường, dữ liệu, bước, log và trạng thái tái hiện.
- [ ] Biết cơ sở xác định đúng/sai (test oracle) và các tác động phụ cần kiểm tra.
- [ ] Đã điều tra giả thuyết nguyên nhân, phân biệt triệu chứng với cơ chế gây lỗi.

### Khi có bản sửa

- [ ] Đã xác nhận đúng build/commit chứa thay đổi và cấu hình liên quan.
- [ ] Retest trường hợp gốc bằng điều kiện tương đương; ghi bằng chứng trước/sau.
- [ ] Đã thử các biến thể rủi ro cao như đồng thời, retry, trạng thái lỗi và dữ liệu biên khi thích hợp.
- [ ] Đã phân tích tác động thay đổi và chọn regression ở cấp độ/loại kiểm thử phù hợp.
- [ ] Mọi test fail, blocked, not run đều được ghi minh bạch và xử lý theo rủi ro.

### Để phòng ngừa tái diễn

- [ ] Có test tự động hoặc bước kiểm thử tái sử dụng cho lỗi đã biết nếu phù hợp.
- [ ] Đã kiểm tra test thực sự phát hiện được failure, không chỉ “xanh” do oracle yếu.
- [ ] Đã xác nhận biện pháp ở mã/dữ liệu/thiết kế giải quyết nguyên nhân dự kiến.
- [ ] Đã xem xét yêu cầu, review, CI, dữ liệu test và môi trường để ngăn lớp lỗi tương tự.
- [ ] Đã xác định giám sát/đối soát/ứng phó cho rủi ro khó loại bỏ trước production.
- [ ] Defect chỉ được đóng theo tiêu chí và có bản ghi rủi ro/giới hạn còn lại.

## 15. Ghi nhớ

**Kiểm thử xác nhận sửa lỗi** trả lời liệu failure đã biết có được khắc phục trên bản dựng mới trong điều kiện phù hợp hay chưa. **Kiểm thử hồi quy** tìm các hành vi bị ảnh hưởng ngoài ý muốn bởi thay đổi. **Phòng ngừa tái diễn** kết hợp sửa nguyên nhân, xây dựng kiểm soát, đưa kịch bản lỗi vào bộ kiểm thử đáng tin cậy, cải tiến quá trình phát triển và theo dõi hệ thống sau phát hành.

Một phiếu `Fixed` không thay thế bằng chứng `Verified`; một test `Pass` không đồng nghĩa mọi biến thể đều an toàn. Hãy luôn hỏi: **“Failure ban đầu đã hết trong điều kiện nào, vùng thay đổi đã được kiểm tra đến đâu, và cơ chế nào sẽ phát hiện hoặc ngăn vấn đề tương tự về sau?”**
