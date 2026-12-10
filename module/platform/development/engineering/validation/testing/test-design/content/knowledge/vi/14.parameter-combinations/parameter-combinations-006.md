# Phân biệt tổ hợp không hợp lệ với tình huống lỗi cần kiểm tra

Khi thiết kế test cho nhiều tham số, không phải mọi cách kết hợp giá trị đều là một trường hợp đầu vào hợp lệ. Một số tổ hợp không thể xảy ra theo mô hình dữ liệu; một số tổ hợp có thể được người dùng gửi nhưng bị quy tắc nghiệp vụ cấm; và một số đầu vào hoàn toàn hợp lệ nhưng hệ thống vẫn có thể gặp lỗi khi xử lý. Nếu gom cả ba loại vào một tập tổ hợp, nhóm dễ loại nhầm những tình huống cần kiểm tra hoặc tính độ bao phủ sai.

Ví dụ, dịch vụ giao hàng chỉ hỗ trợ giao nhanh trong nội thành. Tổ hợp `khu vực = vùng xa` và `phương thức = giao nhanh` có thể bị giao diện ẩn đi, nhưng người dùng vẫn có thể gửi trực tiếp qua API. Đây là một đầu vào có thể tiếp cận và cần kiểm tra hệ thống từ chối đúng. Trong khi đó, nếu `hasCoupon` luôn được hệ thống tự suy ra từ `couponCode`, thì việc tạo hai tham số độc lập với `hasCoupon = false` và `couponCode = "SAVE10"` có thể chỉ là tổ hợp không tồn tại trong hợp đồng đầu vào. Một trường hợp khác là người dùng gửi tổ hợp hợp lệ nhưng cổng thanh toán timeout; đây là lỗi trong quá trình xử lý, không phải tổ hợp tham số không hợp lệ.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Bài viết này giúp phân loại các tổ hợp, xác định trường hợp nào thuộc tập bao phủ tổ hợp hợp lệ, trường hợp nào phải được giữ lại thành negative test và trường hợp nào cần kiểm tra như lỗi runtime.

## 1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tham số (parameter) | Yếu tố đầu vào hoặc cấu hình có thể nhận các giá trị khác nhau | Khu vực giao hàng, loại khách hàng, phương thức thanh toán |
| Giá trị tham số | Một giá trị cụ thể của tham số | `REMOTE`, `MEMBER`, `BANK_TRANSFER` |
| Tổ hợp tham số (combination) | Một bộ giá trị được chọn từ nhiều tham số | `REMOTE + MEMBER + CARD` |
| Ràng buộc (constraint) | Quy tắc xác định tổ hợp nào được phép, bị cấm hoặc không thể xảy ra | Giao nhanh chỉ hỗ trợ nội thành |
| Tổ hợp bất khả thi theo mô hình | Bộ giá trị không thể được tạo qua hợp đồng hoặc mô hình đầu vào đang xét | Một trường do server suy ra lại được mô hình hóa như tham số độc lập |
| Tổ hợp nghiệp vụ không hợp lệ nhưng có thể gửi | Bộ giá trị người dùng hoặc hệ thống ngoài có thể cung cấp, nhưng quy tắc nghiệp vụ yêu cầu từ chối | Khách vãng lai chọn chuyển khoản ngân hàng khi chính sách chỉ cho thành viên |
| Tình huống lỗi (error scenario) | Sự cố hoặc kết quả lỗi xảy ra trong quá trình xử lý, có thể với đầu vào hợp lệ | Cổng thanh toán timeout sau khi nhận yêu cầu hợp lệ |

Điểm quan trọng là **khả năng tiếp cận**. Một tổ hợp bị cấm không đồng nghĩa với việc nó không thể xuất hiện. Nếu người dùng, API client, tệp nhập hoặc hệ thống tích hợp có thể gửi tổ hợp đó đến ranh giới của hệ thống, cần kiểm tra cách hệ thống phát hiện và từ chối. Chỉ những tổ hợp thực sự không thể được biểu diễn hoặc tiếp cận trong phạm vi hợp đồng mới được loại khỏi tập test đầu vào thông thường.

## 2. Ba nhóm cần phân loại riêng

### 2.1. Tổ hợp bất khả thi theo mô hình hoặc hợp đồng

Đây là các tổ hợp không tồn tại trong không gian đầu vào hợp lệ vì cấu trúc dữ liệu hoặc cách mô hình hóa khiến chúng không thể được tạo ra. Ví dụ:

- `customerType` là một trường enum đơn giá trị trong mô hình đã phân tích, nên nó chỉ có một giá trị tại một thời điểm. Nếu định dạng thô cho phép client gửi khóa JSON trùng tên, đó là một trường hợp cú pháp/diễn giải riêng cần kiểm tra, không phải một tổ hợp hợp lệ gồm hai giá trị của cùng một tham số.
- `hasCoupon` là giá trị chỉ đọc do server tính từ `couponCode`; client không thể truyền cả hai như hai tham số độc lập.
- Một lựa chọn chỉ xuất hiện sau khi bước trước đã hoàn tất và không thể được gửi trước qua bất kỳ giao diện/API nào trong phạm vi đang kiểm thử.

Không cần đưa các bộ giá trị này vào mẫu số của pairwise hoặc t-way coverage cho không gian đầu vào hợp lệ, vì chúng không phải tổ hợp có thể sinh ra theo mô hình. Tuy nhiên, nếu có một đường nhập dữ liệu khác như import, đồng bộ hoặc migration có thể tạo ra trạng thái mâu thuẫn, đường đó phải được đánh giá riêng. Một tổ hợp bất khả thi ở API công khai có thể vẫn là dữ liệu lỗi có thể xuất hiện ở một đường nhập khác.

### 2.2. Tổ hợp bị nghiệp vụ cấm nhưng có thể gửi

Đây là những bộ giá trị vi phạm quy tắc nghiệp vụ, nhưng có thể đến được hệ thống qua một hoặc nhiều điểm nhập. Ví dụ:

- Địa chỉ thuộc vùng xa nhưng người dùng gửi `shippingMethod = EXPRESS`.
- Tài khoản khách vãng lai gửi `paymentMethod = BANK_TRANSFER`, trong khi chính sách chỉ cho thành viên dùng phương thức này.
- Đơn hàng dùng loại tiền không được hỗ trợ cho phương thức thanh toán đã chọn.
- Hồ sơ đã đóng nhưng client vẫn gửi yêu cầu cập nhật.

Các trường hợp này cần được kiểm tra như negative test. Expected result phải xác định rõ hệ thống từ chối ở đâu, trả lỗi theo hợp đồng nào, dữ liệu có giữ nguyên không và có side effect nào không được xảy ra. Không được bỏ chúng khỏi toàn bộ kế hoạch kiểm thử chỉ vì chúng không thuộc tập tổ hợp hợp lệ.

### 2.3. Đầu vào hợp lệ nhưng xảy ra lỗi khi xử lý

Trong nhóm này, tham số thỏa mãn schema, miền giá trị và quy tắc nghiệp vụ, nhưng quá trình thực hiện gặp sự cố:

- Dịch vụ thanh toán timeout hoặc trả lỗi tạm thời.
- Cơ sở dữ liệu mất kết nối sau khi request đã được xác thực.
- Hàng tồn kho thay đổi do giao dịch đồng thời.
- Dịch vụ gửi thông báo không khả dụng sau khi đơn hàng đã được thanh toán.
- Hệ thống nhận callback trùng hoặc đến muộn từ nhà cung cấp.

Đây là error scenario hoặc fault scenario. Cần giữ đầu vào nghiệp vụ hợp lệ, sau đó chủ động tạo điều kiện lỗi ở môi trường hoặc hệ thống phụ thuộc để kiểm tra timeout, retry, rollback/compensation, tính idempotent và khả năng phục hồi. Không đánh dấu tổ hợp tham số là không hợp lệ chỉ vì lần chạy đó gặp lỗi runtime.

## 3. Cây quyết định phân loại một tổ hợp

Khi gặp một bộ giá trị có vẻ không hợp lệ, hãy lần lượt trả lời:

1. Bộ giá trị có thể được biểu diễn theo schema và hợp đồng đầu vào không?
2. Có actor hoặc đường nhập nào có thể gửi bộ giá trị này đến ranh giới hệ thống không?
3. Nếu hệ thống nhận được, quy tắc nghiệp vụ yêu cầu chấp nhận hay từ chối?
4. Nếu đầu vào hợp lệ, có lỗi môi trường hoặc phụ thuộc nào có thể xảy ra trong lúc xử lý không?

```mermaid
flowchart TD
    A[Đánh giá một tổ hợp tham số] --> B{Có thể biểu diễn theo hợp đồng?}
    B -- Không --> C[Tổ hợp bất khả thi trong mô hình]
    C --> D[Loại khỏi mẫu số positive combination coverage]
    D --> E{Có đường nhập khác tạo được dữ liệu này?}
    E -- Có --> F[Kiểm tra riêng tính toàn vẹn / dữ liệu lỗi]
    E -- Không --> G[Ghi ràng buộc và lý do loại]
    B -- Có --> H{Nghiệp vụ có cho phép?}
    H -- Không --> I[Negative test: gửi tổ hợp và xác minh từ chối]
    H -- Có --> J[Positive combination test]
    J --> K{Có lỗi runtime cần mô phỏng?}
    K -- Có --> L[Error / fault scenario với đầu vào hợp lệ]
    K -- Không --> M[Hoàn tất kiểm tra tổ hợp hợp lệ]
```

Cây quyết định này giúp tránh hai lỗi phổ biến: loại một đầu vào có thể gửi chỉ vì nghiệp vụ cấm nó; và trộn lỗi dịch vụ bên ngoài vào danh sách tổ hợp tham số không hợp lệ.

## 4. Xây dựng mô hình tham số và ràng buộc

Trước khi sinh tổ hợp, hãy liệt kê các tham số, miền giá trị và quy tắc phụ thuộc. Một constraint phải được viết đủ rõ để người khác hiểu vì sao tổ hợp được giữ lại hoặc loại ra.

Ví dụ dịch vụ giao hàng có các tham số:

| Tham số | Giá trị |
|---|---|
| `region` | `URBAN`, `REMOTE` |
| `customerType` | `GUEST`, `MEMBER` |
| `shippingMethod` | `STANDARD`, `EXPRESS` |
| `paymentMethod` | `CARD`, `BANK_TRANSFER` |
| `currency` | `VND`, `USD` |

Giả sử chính sách minh họa quy định:

- `EXPRESS` chỉ khả dụng tại `URBAN`.
- `BANK_TRANSFER` chỉ dành cho `MEMBER`.
- `BANK_TRANSFER` chỉ hỗ trợ `VND`.
- `CARD` hỗ trợ cả `VND` và `USD` trong ví dụ này.
- Các phương thức và khu vực còn lại được phép nếu thỏa các quy tắc đơn hàng khác.

Có thể diễn đạt các điều kiện như sau:

```text
shippingMethod = EXPRESS  => region = URBAN
paymentMethod = BANK_TRANSFER => customerType = MEMBER
paymentMethod = BANK_TRANSFER => currency = VND
```

Các biểu thức trên là ràng buộc nghiệp vụ có thể kiểm tra. Chúng không có nghĩa mọi tổ hợp vi phạm đều không thể xuất hiện. Nếu API nhận trực tiếp cả năm tham số, client có thể gửi `REMOTE + EXPRESS` hoặc `GUEST + BANK_TRANSFER`; hệ thống phải thực thi các constraint ở ranh giới tin cậy.

### 4.1. Ràng buộc cấu trúc và ràng buộc nghiệp vụ

| Loại ràng buộc | Đặc điểm | Cách xử lý trong thiết kế test |
|---|---|---|
| Ràng buộc cấu trúc | Do schema hoặc kiểu dữ liệu quyết định | Loại tổ hợp không thể biểu diễn khỏi mô hình; test riêng lỗi schema nếu client có thể gửi payload sai |
| Ràng buộc phụ thuộc/derived | Một giá trị được tính từ giá trị khác hoặc không được client điều khiển | Không mô hình hóa thành hai yếu tố độc lập; kiểm tra tính nhất quán ở đường nhập có thể ghi cả hai |
| Ràng buộc nghiệp vụ | Một bộ giá trị có thể gửi nhưng chính sách không cho phép | Đưa vào negative test và xác minh từ chối |
| Ràng buộc theo trạng thái/quyền | Tổ hợp phụ thuộc trạng thái hiện tại hoặc actor | Kiểm tra hành động bị cấm tại đúng trạng thái/role, kể cả qua API |
| Ràng buộc môi trường | Giá trị hợp lệ nhưng phụ thuộc dịch vụ hoặc điều kiện vận hành | Giữ tổ hợp hợp lệ và tạo fault scenario riêng |

### 4.2. Ràng buộc cứng và điều kiện cần xác minh

Một constraint chỉ nên dùng để loại tổ hợp khỏi tập sinh positive tests khi đã xác nhận rằng nó là bất khả thi theo hợp đồng hoặc được mô hình hóa là điều kiện bắt buộc của tập hợp lệ. Nếu chưa rõ một tổ hợp có thể được gửi qua API, import hay tích hợp hay không, đừng tự loại. Hãy ghi giả định và xác nhận với chủ sở hữu nghiệp vụ hoặc API.

Khi có nhiều constraint, kiểm tra chúng có mâu thuẫn hay không. Ví dụ, nếu `EXPRESS` yêu cầu `URBAN`, còn một quy tắc khác cấm `URBAN` cho một nhóm khách hàng, tập giá trị hợp lệ có thể nhỏ hơn dự kiến. Constraint model sai có thể khiến công cụ sinh test bỏ sót cả tổ hợp hợp lệ lẫn trường hợp bị cấm quan trọng.

## 5. Phân biệt không gian positive tests và negative tests

Một kế hoạch kết hợp tham số nên có ít nhất hai tập riêng:

- **Tập positive:** các tổ hợp hợp lệ theo schema và quy tắc nghiệp vụ. Dùng để kiểm tra chức năng xử lý đúng và đo pairwise/t-way/full combination coverage trên không gian hợp lệ.
- **Tập negative:** các tổ hợp có thể gửi nhưng vi phạm một hoặc nhiều quy tắc. Dùng để kiểm tra validation, phản hồi từ chối, tính toàn vẹn dữ liệu và việc không phát sinh side effect.

Ngoài ra, nếu có rủi ro vận hành, tạo **tập error/fault scenarios** với tổ hợp positive làm đầu vào và mô phỏng sự cố trong quá trình xử lý. Ba tập có mục tiêu khác nhau và cần được báo cáo riêng.

| Tập test | Đầu vào | Mục tiêu chính | Cách đo |
|---|---|---|---|
| Positive combinations | Tổ hợp được phép | Xác minh hành vi bình thường và tương tác tham số | 1-way, pairwise, t-way hoặc full combination trên tập hợp lệ |
| Negative combinations | Tổ hợp gửi được nhưng bị cấm | Xác minh hệ thống phát hiện và từ chối đúng | Bao phủ constraint, nhánh validation và phản hồi lỗi |
| Error/fault scenarios | Tổ hợp hợp lệ, có lỗi runtime được tạo chủ động | Xác minh retry, timeout, phục hồi và tính nhất quán | Bao phủ loại lỗi, điểm lỗi, kết quả phục hồi và side effect |

Không gộp các tỷ lệ này thành một con số chung. “100% pairwise” trên tập positive không chứng minh mọi constraint bị vi phạm đã được kiểm tra; “100% negative rules” cũng không chứng minh mọi cặp hợp lệ đã được bao phủ.

## 6. Ví dụ: tạo tập test cho dịch vụ giao hàng

Với năm tham số và constraint ở phần 4, tập tổ hợp thô có `2 × 2 × 2 × 2 × 2 = 32` bộ giá trị. Sau khi áp dụng constraint, chỉ các tổ hợp hợp lệ được đưa vào không gian positive. Các tổ hợp vi phạm vẫn được giữ lại có chọn lọc trong negative suite nếu có thể gửi đến hệ thống.

### 6.1. Positive test minh họa

| Test ID | Khu vực | Khách hàng | Giao hàng | Thanh toán | Tiền tệ | Kết quả kỳ vọng |
|---|---|---|---|---|---|---|
| POS-01 | URBAN | GUEST | STANDARD | CARD | VND | Chấp nhận nếu dữ liệu đơn hàng hợp lệ |
| POS-02 | URBAN | MEMBER | EXPRESS | CARD | USD | Chấp nhận nếu cổng hỗ trợ loại tiền này |
| POS-03 | REMOTE | MEMBER | STANDARD | BANK_TRANSFER | VND | Chấp nhận theo các constraint minh họa |
| POS-04 | REMOTE | GUEST | STANDARD | CARD | USD | Chấp nhận nếu các điều kiện còn lại thỏa mãn |

Bốn dòng này chỉ minh họa một số tổ hợp hợp lệ. Chúng không tự động chứng minh pairwise coverage; cần kiểm tra toàn bộ cặp giá trị hợp lệ của mọi cặp tham số trong tập test được sinh hoặc chọn.

### 6.2. Negative test cho tổ hợp nghiệp vụ bị cấm

| Test ID | Tổ hợp gửi vào | Quy tắc vi phạm | Kết quả kỳ vọng |
|---|---|---|---|
| NEG-01 | `REMOTE + EXPRESS` | Giao nhanh chỉ hỗ trợ nội thành | Từ chối với lỗi phương thức không khả dụng cho khu vực; không tạo vận đơn |
| NEG-02 | `GUEST + BANK_TRANSFER` | Chuyển khoản chỉ dành cho thành viên | Từ chối; không tạo yêu cầu thanh toán |
| NEG-03 | `BANK_TRANSFER + USD` | Chuyển khoản chỉ hỗ trợ VND | Từ chối; không tạo giao dịch hoặc quy đổi ngầm |
| NEG-04 | `REMOTE + EXPRESS + GUEST + BANK_TRANSFER + USD` | Vi phạm đồng thời nhiều constraint | Từ chối theo hợp đồng; xác định quy tắc ưu tiên hoặc danh sách lỗi nếu API hỗ trợ |

NEG-01 đến NEG-03 là những trường hợp có thể gửi trực tiếp nếu API nhận các trường này. Nếu giao diện ẩn lựa chọn không hợp lệ, vẫn cần xác minh backend không tin cậy hoàn toàn vào kiểm soát giao diện. NEG-04 kiểm tra nhiều vi phạm cùng lúc; expected result phải dựa trên hợp đồng về lỗi đầu tiên hay lỗi tổng hợp, không tự giả định thứ tự.

### 6.3. Error scenario với tổ hợp hợp lệ

| Test ID | Tổ hợp đầu vào | Sự cố được tạo | Kết quả kỳ vọng |
|---|---|---|---|
| ERR-01 | `URBAN + MEMBER + EXPRESS + CARD + VND` | Dịch vụ định tuyến timeout trước khi xác nhận | Request ở trạng thái có thể thử lại hoặc lỗi theo hợp đồng; không tạo hai vận đơn |
| ERR-02 | `REMOTE + MEMBER + STANDARD + BANK_TRANSFER + VND` | Dịch vụ thanh toán không khả dụng | Không đánh dấu thanh toán thành công; giữ khả năng retry/đối soát theo quy tắc |
| ERR-03 | `URBAN + GUEST + STANDARD + CARD + VND` | Callback thành công được gửi lặp | Chỉ một giao dịch và một lần xác nhận đơn |

Ở đây, tham số vẫn hợp lệ. Lỗi được tạo ở môi trường xử lý hoặc hệ thống phụ thuộc, do đó test kiểm tra khả năng chịu lỗi và phục hồi thay vì validation của tổ hợp tham số.

## 7. Kiểm tra giao diện, API và các đường nhập khác

Một tổ hợp có thể không chọn được trên giao diện nhưng vẫn gửi được qua API. Do đó, cần xác định phạm vi kiểm soát của từng lớp:

- **UI:** ẩn, vô hiệu hóa hoặc giải thích lựa chọn không khả dụng để hỗ trợ người dùng.
- **API/backend:** xác thực lại constraint tại ranh giới tin cậy; không dựa vào việc UI đã chặn.
- **Import/batch:** kiểm tra từng dòng hoặc toàn bộ lô, quy định xử lý một dòng sai có làm hủy cả lô hay không.
- **Tích hợp:** xác thực dữ liệu từ hệ thống đối tác như dữ liệu bên ngoài, kể cả khi đối tác được tin cậy.
- **Migration/repair:** phát hiện dữ liệu cũ hoặc không nhất quán trước khi đưa vào mô hình hiện tại.

Với mỗi đường nhập, ghi rõ tổ hợp nào có thể tiếp cận và expected result. Một tổ hợp có thể là bất khả thi trong UI nhưng là negative test bắt buộc ở API. Không dùng kết quả kiểm thử một lớp để kết luận tất cả lớp khác đã được bảo vệ.

## 8. Ràng buộc và công cụ sinh tổ hợp

Các công cụ combinatorial testing thường hỗ trợ khai báo tham số, miền giá trị và constraint để sinh covering array. Khi sử dụng, hãy phân biệt:

1. Constraint dùng để giới hạn tập positive combinations.
2. Bộ dữ liệu negative được tạo có chủ đích để vi phạm từng constraint.
3. Fault configuration được áp dụng sau khi đã chọn một tổ hợp hợp lệ.

Không nên đưa constraint từ chối nghiệp vụ vào generator rồi chỉ sinh các tổ hợp còn lại mà quên kiểm tra constraint đó. Cách làm này khiến negative suite không bao giờ chạm tới nhánh validation cần xác minh.

### 8.1. Kiểm tra chính constraint model

Trước khi tin vào kết quả sinh test, xác minh:

- Mỗi tham số có miền giá trị đúng và không thiếu giá trị quan trọng.
- Mỗi constraint có nguồn yêu cầu và chủ sở hữu xác nhận.
- Constraint biểu diễn đúng điều kiện, bao gồm quan hệ kéo theo và ngoại lệ.
- Tập hợp lệ không bị rỗng ngoài dự kiến.
- Một số tổ hợp hợp lệ và vi phạm đã biết được kiểm tra thủ công để đối chiếu.
- Các negative test vẫn tồn tại dù generator đã loại các tổ hợp đó khỏi positive suite.
- Tỷ lệ bao phủ được tính trên đúng tập giá trị hợp lệ sau khi áp dụng constraint.

Nếu constraint được sửa, phải đánh giá lại cả positive combinations, negative tests và mẫu số coverage. Một thay đổi nhỏ như mở thêm phương thức thanh toán cho khách vãng lai có thể làm thay đổi nhiều cặp hoặc bộ giá trị hợp lệ.

## 9. Chọn negative tests theo rủi ro

Không nhất thiết phải kiểm tra mọi tổ hợp vi phạm nhiều constraint theo mọi cách. Hãy ưu tiên những tổ hợp có khả năng được gửi và có hậu quả đáng kể nếu hệ thống xử lý sai.

Các tiêu chí ưu tiên:

- **Khả năng tiếp cận:** UI, API, import hoặc tích hợp có thể tạo tổ hợp này không?
- **Mức độ ảnh hưởng:** nếu hệ thống chấp nhận nhầm, có thể gây mất tiền, lộ dữ liệu, giao hàng sai hoặc vi phạm quyền không?
- **Tần suất:** người dùng có thường gặp hoặc dễ tạo tổ hợp này không?
- **Độ phức tạp:** constraint có nhiều điều kiện, phụ thuộc thời gian hoặc trạng thái không?
- **Lịch sử thay đổi/lỗi:** quy tắc có vừa được sửa hoặc từng gây lỗi không?
- **Khả năng phục hồi:** nếu lỗi xảy ra, dữ liệu có thể được hoàn tác hoặc đối soát không?

Ưu tiên kiểm tra từng constraint độc lập trước để xác minh mỗi quy tắc được thực thi. Sau đó thêm một số tổ hợp vi phạm đồng thời khi cách xử lý lỗi tổng hợp, thứ tự ưu tiên hoặc side effect có rủi ro. Nếu API hỗ trợ trả nhiều lỗi, kiểm tra danh sách lỗi và vị trí trường theo hợp đồng.

## 10. Expected result cho từng nhóm

Expected result phải phản ánh đúng loại tình huống:

| Nhóm | Kết quả cần xác minh |
|---|---|
| Tổ hợp bất khả thi trong mô hình | Không đưa vào tập sinh test thông thường; ghi constraint và lý do loại. Nếu có đường nhập khác, tạo test toàn vẹn dữ liệu riêng |
| Tổ hợp nghiệp vụ bị cấm nhưng gửi được | Từ chối theo hợp đồng; nêu quy tắc vi phạm; không thay đổi dữ liệu ngoài ý muốn; không phát sinh side effect |
| Tổ hợp hợp lệ xử lý bình thường | Kết quả nghiệp vụ đúng; dữ liệu và trạng thái được lưu nhất quán; các side effect đúng số lượng |
| Tổ hợp hợp lệ gặp lỗi runtime | Trả trạng thái/lỗi theo hợp đồng; retry hoặc phục hồi đúng; không tạo giao dịch trùng hoặc mất dữ liệu |

Không chỉ kiểm tra mã HTTP hoặc thông báo. Với thao tác có tác động, cần xác minh trạng thái sau lỗi, số bản ghi, giao dịch, sự kiện và các side effect. Một API có thể trả lỗi timeout trong khi dịch vụ ngoài đã nhận yêu cầu; test phải kiểm tra cơ chế đối soát trước khi gửi lại để tránh thực hiện trùng.

## 11. Truy vết và báo cáo độ bao phủ

Mỗi tham số và constraint cần có liên kết tới yêu cầu hoặc quy tắc nghiệp vụ. Mỗi test cần ghi loại test, đường nhập, tổ hợp đầu vào và kết quả kỳ vọng.

| Trường truy vết | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Requirement / constraint ID | Mã yêu cầu hoặc quy tắc được kiểm tra |
| Parameter set | Danh sách tham số và giá trị cụ thể |
| Classification | Positive, negative, impossible-model hoặc error/fault scenario |
| Entry point | UI, API, import, integration hoặc migration |
| Preconditions | Actor, trạng thái, dữ liệu và cấu hình môi trường |
| Action / fault | Request gửi đi hoặc sự cố được tạo |
| Expected result | Chấp nhận, từ chối, lỗi, retry, phục hồi và side effect |
| Evidence | Response, dữ liệu lưu, event, transaction ID hoặc log tương quan |

Khi báo cáo coverage, nêu riêng:

- Positive 1-way, pairwise, t-way hoặc full combination coverage trên tập hợp lệ.
- Số constraint nghiệp vụ đã có negative test và số constraint còn thiếu.
- Các tổ hợp bất khả thi đã loại cùng lý do và đường nhập được xét.
- Các error/fault scenario đã kiểm tra, loại lỗi và kết quả phục hồi.

Ví dụ, báo cáo “Pairwise positive coverage đạt 100% trên 18 tổ hợp hợp lệ; 3/3 constraint nghiệp vụ có negative test; 2/3 fault scenario đã chạy” có ý nghĩa rõ hơn “độ bao phủ tổ hợp đạt 100%”. Các con số chỉ nên đưa ra sau khi công cụ hoặc ma trận test đã xác nhận.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Loại mọi tổ hợp nghiệp vụ bị cấm khỏi kế hoạch | Không kiểm tra hệ thống có thực sự từ chối đầu vào sai | Giữ chúng trong negative suite nếu có thể gửi |
| Coi UI không cho chọn là backend đã an toàn | API hoặc import vẫn có thể nhận tổ hợp bị cấm | Kiểm tra constraint tại từng ranh giới đầu vào |
| Đưa trường derived thành tham số độc lập | Sinh ra tổ hợp mâu thuẫn không tồn tại theo hợp đồng | Mô hình hóa nguồn giá trị và quan hệ phụ thuộc |
| Đưa lỗi timeout vào danh sách tổ hợp invalid | Nhầm lỗi runtime với lỗi validation | Giữ input hợp lệ và mô phỏng lỗi riêng |
| Tính pairwise trên mọi tổ hợp thô | Mẫu số chứa các bộ không hợp lệ hoặc bất khả thi | Tính coverage trên tập positive hợp lệ sau constraint |
| Chỉ sinh positive tests | Không bao phủ nhánh từ chối constraint | Tạo negative test có chủ đích cho từng quy tắc |
| Chỉ kiểm tra response lỗi | Dữ liệu hoặc side effect vẫn có thể đã thay đổi | Xác minh trạng thái, bản ghi và tác động phụ |
| Không xác nhận constraint với nghiệp vụ | Generator loại nhầm tổ hợp hợp lệ hoặc giữ nhầm tổ hợp bị cấm | Truy vết từng constraint tới yêu cầu được phê duyệt |
| Gộp mọi tỷ lệ coverage | Không biết phần nào đã được xác minh | Báo cáo riêng positive, negative và fault coverage |

## 13. Quy trình thiết kế test

1. **Liệt kê tham số:** xác định từng yếu tố, miền giá trị, nguồn và điểm nhập.
2. **Mô hình hóa quan hệ:** ghi constraint cấu trúc, giá trị derived, constraint nghiệp vụ và điều kiện theo trạng thái/quyền.
3. **Đánh giá khả năng tiếp cận:** xác định tổ hợp nào không thể biểu diễn, tổ hợp nào có thể gửi và qua đường nào.
4. **Tách các tập test:** tạo positive combinations, negative combinations và error/fault scenarios.
5. **Xác minh constraint model:** kiểm tra từng quy tắc, ngoại lệ và một số tổ hợp đối chứng trước khi sinh dữ liệu.
6. **Chọn mức bao phủ positive:** dùng pairwise/t-way hoặc full combination trên tập hợp lệ, theo rủi ro và ngân sách.
7. **Tạo negative tests:** kiểm tra từng constraint bị vi phạm, nhiều constraint cùng vi phạm và các đường nhập có thể tiếp cận.
8. **Tạo fault scenarios:** dùng tổ hợp hợp lệ rồi mô phỏng timeout, lỗi phụ thuộc, callback lặp hoặc xung đột đồng thời.
9. **Xác minh kết quả và side effect:** kiểm tra phản hồi, trạng thái, dữ liệu, số lần thực hiện và phục hồi.
10. **Truy vết và báo cáo:** liên kết test với yêu cầu, constraint, tham số, entry point và tiêu chí bao phủ.

Trước khi kết thúc thiết kế, hãy tự kiểm tra:

- Tổ hợp bị loại có thực sự bất khả thi theo hợp đồng không?
- Có tổ hợp bị nghiệp vụ cấm nhưng UI/API/import vẫn có thể gửi không?
- Mỗi constraint quan trọng có ít nhất một negative test không?
- Các giá trị derived có bị mô hình hóa nhầm thành tham số độc lập không?
- Lỗi runtime có được tách khỏi lỗi đầu vào không?
- Positive coverage có dùng đúng tập tổ hợp hợp lệ làm mẫu số không?
- Có xác minh dữ liệu không đổi và side effect không xảy ra khi từ chối không?
- Các fault scenario có kiểm tra retry, idempotency và phục hồi không?
- Mọi constraint và test có khả năng truy vết tới yêu cầu không?

## 14. Kết luận

Tổ hợp bất khả thi theo mô hình, tổ hợp nghiệp vụ bị cấm nhưng có thể gửi và tình huống lỗi runtime là ba loại khác nhau. Tổ hợp không thể biểu diễn theo hợp đồng được loại khỏi không gian positive coverage và ghi rõ lý do. Tổ hợp nghiệp vụ bị cấm nhưng có thể đến hệ thống phải được kiểm tra như negative test. Lỗi runtime cần được tạo với đầu vào hợp lệ để xác minh xử lý lỗi, retry và phục hồi.

Khi tách các tập test, mô hình hóa constraint chính xác và báo cáo độ bao phủ riêng, nhóm vừa giảm số tổ hợp không có ý nghĩa vừa giữ được các tình huống từ chối và lỗi có giá trị. Mỗi test cần cho biết tổ hợp nào được gửi, qua đường nhập nào, quy tắc nào được kiểm tra và hệ thống phải giữ dữ liệu cũng như side effect ra sao.
