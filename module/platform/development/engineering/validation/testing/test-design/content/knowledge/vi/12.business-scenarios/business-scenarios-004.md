# Điểm ra quyết định và bước có tác dụng phụ

Một kịch bản nghiệp vụ thường không phải là chuỗi thao tác tuyến tính. Trong quá trình xử lý, hệ thống có thể kiểm tra điều kiện, chọn một nhánh, cập nhật dữ liệu, gọi dịch vụ bên ngoài, phát sự kiện hoặc gửi thông báo. Một quyết định sai có thể đưa người dùng vào nhánh không phù hợp; một bước có tác dụng phụ được thực hiện sai thời điểm có thể tạo giao dịch trùng, giữ chỗ không cần thiết hoặc để lại dữ liệu dở dang.

Khi thiết kế kiểm thử theo kịch bản nghiệp vụ, cần nhận diện rõ **điểm ra quyết định** và **bước có tác dụng phụ**. Điểm ra quyết định xác định nhánh tiếp theo dựa trên điều kiện hoặc trạng thái. Bước có tác dụng phụ làm thay đổi dữ liệu, trạng thái, tài nguyên hoặc hệ thống khác. Hai loại bước này có quan hệ chặt chẽ: quyết định xác định tác dụng phụ nào được phép xảy ra, còn tác dụng phụ làm thay đổi trạng thái mà các quyết định sau sẽ sử dụng.

Một kịch bản kiểm thử tốt phải xác minh cả đường đi và kết quả cuối: nhánh nào được chọn, bước nào đã chạy, bước nào phải bị bỏ qua, dữ liệu nào thay đổi, dữ liệu nào phải giữ nguyên và điều gì xảy ra khi một bước thất bại hoặc được thử lại. Điều đó giúp kiểm tra hành vi nghiệp vụ xuyên suốt mà vẫn chỉ ra được vị trí có thể phát sinh lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt điểm ra quyết định với bước xử lý thông thường và bước có tác dụng phụ.
- Vẽ hoặc mô tả luồng nghiệp vụ gồm điều kiện, nhánh, hành động và kết quả.
- Xác định dữ liệu, trạng thái, giao dịch, sự kiện và thông báo bị ảnh hưởng ở từng bước.
- Thiết kế test case cho cả nhánh được chọn và nhánh không được chọn.
- Xác minh tác dụng phụ phải xảy ra, phải vắng mặt hoặc chỉ được xảy ra sau một điều kiện.
- Kiểm tra lỗi giữa chừng, rollback, hành động bù trừ, retry và callback lặp.
- Thiết kế oracle và bằng chứng tại từng điểm ra quyết định và ranh giới tác dụng phụ.
- Bao phủ các nhánh quan trọng theo rủi ro và truy vết chúng đến yêu cầu nghiệp vụ.

## 1. Kịch bản nghiệp vụ và cấu trúc luồng xử lý

**Kịch bản nghiệp vụ (business scenario)** mô tả cách một tác nhân đạt được một mục tiêu thông qua một chuỗi tương tác với hệ thống trong điều kiện cụ thể. Kịch bản có thể bao gồm luồng chính, các nhánh thay thế, các trường hợp từ chối và cách xử lý lỗi.

Ví dụ, mục tiêu “người học ghi danh vào khóa học có phí” có thể đi qua các bước:

1. Người học gửi yêu cầu ghi danh.
2. Hệ thống kiểm tra điều kiện tiên quyết.
3. Hệ thống kiểm tra thời gian đăng ký và sức chứa.
4. Hệ thống giữ chỗ tạm thời.
5. Hệ thống yêu cầu thanh toán.
6. Hệ thống xử lý kết quả thanh toán.
7. Hệ thống xác nhận ghi danh và cấp quyền truy cập.
8. Hệ thống phát sự kiện và gửi thông báo theo chính sách.

Không phải mọi yêu cầu đều đi qua tất cả các bước. Người học thiếu điều kiện có thể bị từ chối ở bước 2; khóa học hết chỗ có thể chuyển sang danh sách chờ; thanh toán bị từ chối có thể làm hệ thống giải phóng chỗ đã giữ.

### 1.1. Ba loại bước cần nhận diện

| Loại bước | Vai trò | Ví dụ |
|---|---|---|
| Điểm ra quyết định | Đánh giá điều kiện và chọn nhánh tiếp theo | Người học đủ điều kiện tiên quyết không? |
| Bước xử lý không tạo tác dụng phụ nghiệp vụ đáng kể | Tính toán hoặc đọc thông tin để chuẩn bị quyết định | Tính số tiền phải thanh toán, đọc cấu hình khóa học |
| Bước có tác dụng phụ | Làm thay đổi trạng thái hoặc tác động đến hệ thống/tài nguyên khác | Giữ chỗ, tạo giao dịch, xác nhận ghi danh, phát sự kiện, gửi email |

Một bước đọc dữ liệu có thể tạo log hoặc metric kỹ thuật, nhưng trong thiết kế kịch bản cần tập trung vào tác động nghiệp vụ và các tác động được hợp đồng yêu cầu. Một bước tính toán cũng có thể có rủi ro nếu kết quả của nó quyết định số tiền, quyền truy cập hoặc điều kiện cấp chứng chỉ.

### 1.2. Điểm ra quyết định

Điểm ra quyết định là nơi luồng xử lý phân nhánh dựa trên một hoặc nhiều điều kiện. Mỗi điểm cần xác định:

- Điều kiện được đánh giá.
- Nguồn dữ liệu và thời điểm lấy dữ liệu.
- Các kết quả có thể có.
- Nhánh tương ứng với từng kết quả.
- Hành động được phép hoặc bị cấm trên mỗi nhánh.
- Kết quả quan sát được để chứng minh nhánh đúng đã được chọn.

Ví dụ:

| Điểm quyết định | Điều kiện | Nhánh |
|---|---|---|
| D1: Đủ điều kiện? | Đã hoàn thành tất cả môn tiên quyết? | Có → kiểm tra sức chứa; Không → từ chối |
| D2: Còn chỗ? | Sức chứa còn lại lớn hơn 0? | Có → giữ chỗ; Không → kiểm tra danh sách chờ |
| D3: Danh sách chờ bật? | Khóa học cho phép chờ? | Có → tạo mục chờ; Không → từ chối |
| D4: Thanh toán thành công? | Nhà cung cấp xác nhận giao dịch thành công? | Có → xác nhận; Không → xử lý thất bại hoặc trạng thái chưa rõ |

Không nên mô tả một điểm quyết định chỉ bằng tên như “kiểm tra hợp lệ”. Cần chỉ rõ điều kiện để người viết test biết phải chuẩn bị dữ liệu nào và kết quả nào sẽ kích hoạt từng nhánh.

### 1.3. Bước có tác dụng phụ

Một bước có tác dụng phụ (side-effect step) tạo ra thay đổi ngoài việc tính toán kết quả trong bộ nhớ. Các tác động thường gặp:

| Nhóm | Ví dụ | Bằng chứng có thể dùng |
|---|---|---|
| Dữ liệu nghiệp vụ | Tạo ghi danh, cập nhật trạng thái, ghi kết quả học tập | Truy vấn hoặc API đọc trạng thái |
| Tài nguyên và hạn mức | Giữ chỗ, trừ tồn kho, chiếm hạn mức | Số lượng trước/sau, bản ghi reservation |
| Tài chính | Tạo yêu cầu thu tiền, ghi nhận giao dịch, hoàn tiền | Mã giao dịch, sổ giao dịch, đối soát |
| Sự kiện và thông điệp | Ghi outbox, phát event, gửi webhook | Event store, outbox, broker hoặc log consumer |
| Thông báo | Gửi email, SMS, push hoặc thông báo trong ứng dụng | Notification store, hộp thư thử nghiệm, mock gateway |
| Quyền truy cập | Cấp quyền vào khóa học, thu hồi quyền tải tài liệu | API quyền, danh sách entitlement, thử truy cập |
| Kiểm toán | Ghi audit record về hành động hoặc lần từ chối | Audit log với tác nhân và mã tương quan |

Không phải tác dụng phụ nào cũng phải xảy ra trên mọi nhánh. Khi yêu cầu bị từ chối, audit log có thể vẫn cần được tạo trong khi ghi danh, thanh toán và cấp quyền phải vắng mặt. Vì vậy, cần lập danh sách tác dụng phụ được phép và bị cấm cho từng kết quả.

## 2. Lập bản đồ điểm quyết định và tác dụng phụ

Trước khi viết test case, hãy chuyển kịch bản thành một bản đồ luồng. Bản đồ không cần mô tả chi tiết kiến trúc; nó cần làm rõ điều kiện, nhánh, tác động và trạng thái.

Một mẫu đơn giản:

| Thứ tự | Loại bước | Điều kiện hoặc hành động | Trạng thái trước | Tác động hoặc nhánh sau |
|---:|---|---|---|---|
| 1 | Đầu vào | Gửi yêu cầu ghi danh | Chưa có yêu cầu | Bắt đầu xử lý |
| 2 | Quyết định D1 | Người học đủ điều kiện? | Hồ sơ học tập hiện tại | Không → từ chối; Có → tiếp tục |
| 3 | Quyết định D2 | Còn chỗ? | Sức chứa hiện tại | Có → giữ chỗ; Không → D3 |
| 4 | Quyết định D3 | Danh sách chờ bật? | Cấu hình khóa học | Có → tạo mục chờ; Không → từ chối |
| 5 | Tác dụng phụ S1 | Giữ chỗ tạm thời | Còn chỗ | Reservation được tạo, số chỗ khả dụng giảm tạm thời |
| 6 | Tác dụng phụ S2 | Yêu cầu thanh toán | Reservation đang hoạt động | Nhà cung cấp nhận yêu cầu với mã idempotency |
| 7 | Quyết định D4 | Kết quả thanh toán? | Giao dịch đang chờ | Thành công → xác nhận; Thất bại → giải phóng chỗ; Chưa rõ → đối soát |
| 8 | Tác dụng phụ S3 | Xác nhận ghi danh và cấp quyền | Thanh toán đã xác nhận | Ghi danh hoạt động, quyền truy cập được cấp |
| 9 | Tác dụng phụ S4 | Phát sự kiện và thông báo | Ghi danh đã xác nhận | Sự kiện và thông báo phù hợp được tạo |

Thứ tự trong bảng là ví dụ. Hệ thống thật có thể dùng transaction, outbox hoặc quy trình phân tán khác. Cần mô hình hóa theo hợp đồng đã xác nhận, đặc biệt tại các bước có thể thất bại giữa chừng.

### 2.1. Sơ đồ luồng ví dụ

~~~mermaid
flowchart TD
    A[Nhận yêu cầu ghi danh] --> B{Đủ điều kiện tiên quyết?}
    B -- Không --> C[Từ chối và ghi audit]
    B -- Có --> D{Còn chỗ?}
    D -- Không --> E{Danh sách chờ bật?}
    E -- Có --> F[Tạo mục danh sách chờ]
    E -- Không --> G[Từ chối vì đủ chỗ]
    D -- Có --> H[Giữ chỗ tạm thời]
    H --> I[Yêu cầu thanh toán]
    I --> J{Kết quả thanh toán?}
    J -- Thành công --> K[Xác nhận ghi danh và cấp quyền]
    J -- Thất bại --> L[Giải phóng chỗ và ghi thất bại]
    J -- Chưa rõ --> M[Đối soát trạng thái giao dịch]
    M --> J
    K --> N[Phát sự kiện và gửi thông báo]
~~~

Sơ đồ giúp nhìn thấy các nhánh, nhưng chưa đủ làm oracle. Mỗi nút cần có điều kiện cụ thể và mỗi hành động cần xác định dữ liệu, trạng thái, tác dụng phụ và bằng chứng.

### 2.2. Xác định ranh giới giữa quyết định và tác dụng phụ

Một số hệ thống có thể thực hiện tác dụng phụ ngay trong quá trình kiểm tra. Ví dụ, kiểm tra sức chứa có thể đồng thời giữ chỗ. Khi đó, không nên mô tả chung là “kiểm tra còn chỗ” nếu thao tác thực tế đã thay đổi dữ liệu.

Hãy tách khái niệm:

- **Đọc và đánh giá:** xác định điều kiện dựa trên trạng thái hiện tại.
- **Giành quyền sử dụng tài nguyên:** thực hiện thao tác nguyên tử để giữ chỗ hoặc khóa tài nguyên.
- **Xác nhận:** chuyển tài nguyên tạm sang trạng thái nghiệp vụ chính thức.
- **Giải phóng:** hủy giữ chỗ hoặc trả lại tài nguyên khi nhánh không hoàn tất.

Với thao tác cạnh tranh, chỉ đọc “còn một chỗ” rồi mới giữ chỗ có thể dẫn đến hai yêu cầu cùng nhìn thấy chỗ cuối. Test cần xác minh thao tác giữ chỗ có tính nguyên tử hoặc có cơ chế kiểm soát đồng thời phù hợp.

## 3. Xác định tác dụng phụ theo từng nhánh

Một ma trận tác dụng phụ giúp người thiết kế không bỏ sót hành vi phải có hoặc phải vắng mặt:

| Kết quả nghiệp vụ | Ghi danh | Giữ chỗ | Thanh toán | Danh sách chờ | Cấp quyền | Thông báo |
|---|---|---|---|---|---|---|
| Thiếu điều kiện tiên quyết | Không | Không | Không | Không | Không | Thông báo từ chối nếu được yêu cầu |
| Hết chỗ, danh sách chờ bật | Không | Không | Không | Có | Không | Thông báo vào danh sách chờ nếu được yêu cầu |
| Hết chỗ, danh sách chờ tắt | Không | Không | Không | Không | Không | Thông báo từ chối nếu được yêu cầu |
| Còn chỗ, thanh toán thành công | Có | Chuyển từ tạm sang xác nhận | Có một giao dịch thành công | Không | Có | Xác nhận ghi danh |
| Thanh toán bị từ chối | Không có ghi danh hoạt động | Giải phóng | Ghi nhận lần thử thất bại; không có khoản thu thành công | Không | Không | Thông báo thanh toán thất bại nếu được yêu cầu |
| Thanh toán chưa rõ kết quả | Chưa xác nhận | Tiếp tục giữ hoặc xử lý theo chính sách hết hạn | Chờ đối soát; không gửi yêu cầu thu mới tùy tiện | Không | Chưa cấp | Có thể thông báo đang xử lý |

Các giá trị trong bảng là ví dụ cho một chính sách cụ thể. Dự án phải xác nhận thời điểm giữ chỗ, thời hạn reservation, chính sách thông báo và cách xử lý giao dịch chưa rõ. Không được suy ra rằng mọi hệ thống đều phải giữ chỗ vô thời hạn hoặc luôn giải phóng ngay khi timeout.

### 3.1. Phân biệt hành động được phép và hành động bị cấm

Với mỗi nhánh, ghi rõ ba nhóm:

1. **Phải xảy ra:** tác dụng phụ bắt buộc của nhánh.
2. **Được phép xảy ra:** tác dụng phụ tùy chọn theo cấu hình hoặc chính sách.
3. **Không được xảy ra:** tác dụng phụ trái với kết quả nghiệp vụ.

Ví dụ, khi người học chưa đủ điều kiện:

- Phải xảy ra: trả lý do từ chối; ghi audit nếu chính sách yêu cầu.
- Được phép xảy ra: ghi metric hoặc log kỹ thuật.
- Không được xảy ra: giữ chỗ, tạo yêu cầu thanh toán, tạo ghi danh, cấp quyền truy cập hoặc gửi email xác nhận thành công.

Khẳng định âm phải có phạm vi quan sát cụ thể. “Không có giao dịch” cần xác định mã yêu cầu, tài khoản, loại giao dịch và nguồn đối soát được kiểm tra.

### 3.2. Tác dụng phụ có điều kiện

Một tác dụng phụ có thể chỉ được phép sau khi một điều kiện đã được xác nhận. Ví dụ:

- Chỉ tạo ghi danh chính thức sau khi thanh toán được xác nhận thành công.
- Chỉ cấp quyền truy cập sau khi ghi danh chuyển sang trạng thái hoạt động.
- Chỉ gửi thông báo hoàn tất sau khi chứng chỉ được cấp.
- Chỉ hoàn tiền sau khi yêu cầu hủy đủ điều kiện và giao dịch gốc được xác định.

Test cần xác minh không chỉ việc tác dụng phụ cuối cùng xuất hiện mà cả việc nó không xuất hiện quá sớm. Nếu quyền truy cập được cấp khi thanh toán còn Pending, hệ thống có thể vi phạm chính sách dù sau đó giao dịch thất bại.

## 4. Thiết kế test case tại từng điểm ra quyết định

Mỗi điểm quyết định nên có test cho các kết quả có thể xảy ra trong phạm vi. Một điểm nhị phân thường cần ít nhất một test cho mỗi nhánh; điều kiện nhiều giá trị cần test cho từng kết quả quan trọng.

### 4.1. Điểm quyết định D1: điều kiện tiên quyết

| Test | Điều kiện | Nhánh mong đợi | Kiểm tra tác dụng phụ |
|---|---|---|---|
| TC-D1-01 | Đã hoàn thành tất cả môn tiên quyết | Tiếp tục kiểm tra sức chứa | Chưa tạo ghi danh hoặc thanh toán ở bước này nếu quy trình chưa đến |
| TC-D1-02 | Còn thiếu một môn tiên quyết | Từ chối | Không giữ chỗ, không tạo thanh toán, không tạo ghi danh |

Nếu điều kiện có nhiều loại như Chưa đăng ký, Đang học, Đã hoàn thành, Không đạt, cần xác định loại nào được xem là đủ. Có thể dùng phân lớp tương đương hoặc bảng quyết định để chọn dữ liệu đại diện.

### 4.2. Điểm quyết định D2 và D3: sức chứa và danh sách chờ

| Test | Còn chỗ? | Danh sách chờ? | Nhánh mong đợi | Tác dụng phụ chính |
|---|---|---|---|---|
| TC-D2-01 | Có | Bật | Giữ chỗ và tiếp tục | Tạo một reservation; không tạo mục chờ |
| TC-D2-02 | Có | Tắt | Giữ chỗ và tiếp tục | Tạo một reservation; không tạo mục chờ |
| TC-D3-01 | Không | Bật | Đưa vào danh sách chờ | Tạo một mục chờ; không giữ chỗ hoặc yêu cầu thanh toán |
| TC-D3-02 | Không | Tắt | Từ chối | Không tạo mục chờ, reservation hoặc yêu cầu thanh toán |

Hai test đầu cho thấy cấu hình danh sách chờ không ảnh hưởng khi còn chỗ. Đây là một khẳng định không quan tâm cần được kiểm tra nếu nó là một phần của quy tắc.

### 4.3. Điểm quyết định D4: kết quả thanh toán

| Test | Kết quả nhà cung cấp | Nhánh mong đợi | Trạng thái cuối và tác dụng phụ |
|---|---|---|---|
| TC-D4-01 | Thành công | Xác nhận ghi danh | Một giao dịch thành công, một ghi danh hoạt động, quyền truy cập được cấp |
| TC-D4-02 | Bị từ chối | Giải phóng chỗ và ghi thất bại | Không có ghi danh hoạt động hoặc khoản thu thành công |
| TC-D4-03 | Timeout, chưa rõ | Đối soát | Giao dịch ở trạng thái chưa xác định hoặc đang xử lý; không tạo khoản thu thứ hai |
| TC-D4-04 | Callback thành công gửi lặp | Xử lý idempotent | Chỉ một kết quả nghiệp vụ; không tạo ghi danh, quyền hoặc thông báo trùng |

Không gộp timeout với từ chối. Timeout có thể xảy ra sau khi nhà cung cấp đã xử lý thanh toán nhưng phản hồi bị mất. Kỳ vọng an toàn thường là tra cứu hoặc đối soát bằng mã giao dịch/idempotency key trước khi quyết định thử lại hay giải phóng reservation.

## 5. Ví dụ xuyên suốt: ghi danh khóa học có phí

Giả sử một nền tảng học trực tuyến có khóa học trả phí. Các quy tắc minh họa:

- Người học phải đăng nhập và hoàn thành môn tiên quyết.
- Khóa học phải đang mở đăng ký.
- Nếu còn chỗ, hệ thống giữ chỗ tạm thời trước khi yêu cầu thanh toán.
- Nếu hết chỗ, người học đủ điều kiện được vào danh sách chờ khi tính năng này bật.
- Khi thanh toán được xác nhận thành công, hệ thống xác nhận ghi danh và cấp quyền truy cập.
- Khi thanh toán bị từ chối, hệ thống giải phóng chỗ đã giữ và ghi nhận lần thử thất bại.
- Khi kết quả thanh toán chưa rõ, hệ thống đối soát theo mã giao dịch và không tạo yêu cầu thu mới một cách mù quáng.

Đây là giả định để minh họa cách thiết kế test. Trong sản phẩm thực tế, chủ sở hữu nghiệp vụ và hợp đồng với nhà cung cấp phải xác nhận các quy tắc, thời hạn giữ chỗ, hành động bù trừ và thông báo.

### 5.1. Danh sách trạng thái và tác dụng phụ

| Đối tượng | Trạng thái ví dụ | Chuyển đổi |
|---|---|---|
| Reservation | Chưa giữ → Đang giữ → Đã xác nhận | Hoặc Đang giữ → Đã giải phóng / Hết hạn |
| Thanh toán | Chưa tạo → Đang xử lý → Thành công / Thất bại / Chưa rõ | Chỉ trạng thái được xác nhận mới quyết định bước tiếp theo |
| Ghi danh | Chưa ghi danh → Đã ghi danh | Không chuyển sang hoạt động trước điều kiện thanh toán |
| Quyền truy cập | Chưa cấp → Được cấp | Chỉ cấp sau khi ghi danh được xác nhận |
| Danh sách chờ | Chưa có → Đang chờ → Được mời / Đã hủy / Hết hạn | Không đồng thời tạo ghi danh hoạt động nếu chính sách không cho phép |

Trạng thái là công cụ quan trọng để thiết kế oracle. Chỉ kiểm tra phản hồi API có thể không phát hiện reservation bị bỏ quên hoặc quyền truy cập được cấp sai thời điểm.

### 5.2. Test case luồng thành công

| Trường | Nội dung |
|---|---|
| Mã | TC-BIZ-ENR-001 |
| Mục tiêu | Xác minh người học đủ điều kiện được ghi danh sau khi thanh toán thành công |
| Tiền điều kiện | Người học đã đăng nhập và đủ điều kiện; khóa học mở, còn ít nhất một chỗ |
| Dữ liệu | learner_id, course_id, số tiền, currency và correlation_id riêng |
| Bước 1 | Gửi yêu cầu ghi danh |
| Bước 2 | Xác minh reservation được tạo ở trạng thái Đang giữ |
| Bước 3 | Giả lập hoặc thực hiện thanh toán thành công qua môi trường kiểm thử |
| Bước 4 | Chờ hệ thống xử lý kết quả thanh toán theo hợp đồng |
| Kết quả 1 | Có đúng một giao dịch thành công với số tiền và currency chính xác |
| Kết quả 2 | Reservation chuyển sang Đã xác nhận hoặc trạng thái tương đương |
| Kết quả 3 | Có đúng một ghi danh hoạt động |
| Kết quả 4 | Quyền truy cập khóa học được cấp cho đúng người học |
| Kết quả 5 | Sự kiện và thông báo xác nhận được tạo theo chính sách |
| Kết quả âm | Không có reservation thứ hai, giao dịch trùng hoặc quyền cấp cho tài khoản khác |
| Bằng chứng | API response, bản ghi reservation, sổ giao dịch, trạng thái ghi danh, entitlement, event log và notification store |
| Truy vết | Quy tắc điều kiện, giữ chỗ, thanh toán và xác nhận ghi danh |

Nhiều khẳng định trong test này cùng xác minh một hành trình thành công xuyên các thành phần. Nếu cần kiểm tra nội dung email, định dạng sự kiện hoặc hợp đồng nhà cung cấp chi tiết, có thể bổ sung test tích hợp chuyên biệt.

### 5.3. Test case từ chối trước khi có tác dụng phụ

| Trường | Nội dung |
|---|---|
| Mã | TC-BIZ-ENR-002 |
| Mục tiêu | Xác minh người học thiếu môn tiên quyết bị từ chối trước khi giữ chỗ hoặc thanh toán |
| Tiền điều kiện | Người học đã đăng nhập; còn thiếu một môn tiên quyết; khóa học đang mở và còn chỗ |
| Hành động | Gửi yêu cầu ghi danh |
| Kết quả dương | Trả lý do từ chối phù hợp; ghi audit nếu chính sách yêu cầu |
| Kết quả âm | Không tạo reservation, yêu cầu thanh toán, ghi danh hoạt động, quyền truy cập hoặc sự kiện EnrollmentConfirmed |
| Bằng chứng | Phản hồi API, snapshot dữ liệu, log thanh toán, event log và audit record |
| Truy vết | Quy tắc điều kiện tiên quyết và tác dụng phụ bị cấm |

Test này chứng minh điểm quyết định D1 ngăn các tác dụng phụ ở phía sau. Nếu chỉ kiểm tra mã lỗi, một lỗi thứ tự có thể vẫn tạo reservation hoặc gọi cổng thanh toán trước khi từ chối.

### 5.4. Test case thanh toán bị từ chối

| Trường | Nội dung |
|---|---|
| Mã | TC-BIZ-ENR-003 |
| Mục tiêu | Xác minh hệ thống giải phóng reservation khi nhà cung cấp xác nhận thanh toán thất bại |
| Tiền điều kiện | Người học đủ điều kiện; còn chỗ; reservation đang hoạt động; giao dịch đang xử lý |
| Hành động | Nhà cung cấp trả kết quả bị từ chối |
| Kết quả dương | Giao dịch được ghi nhận thất bại; reservation chuyển sang Đã giải phóng; số chỗ khả dụng được phục hồi |
| Kết quả âm | Không có ghi danh hoạt động, khoản thu thành công, quyền truy cập hoặc sự kiện EnrollmentConfirmed |
| Bằng chứng | Trạng thái giao dịch, reservation, sức chứa, ghi danh, quyền truy cập và event log |
| Truy vết | Quy tắc xử lý thanh toán thất bại và giải phóng chỗ |

Nếu quy trình có bước bù trừ bất đồng bộ, test cần chờ điều kiện hoàn tất theo hợp đồng và xác minh trạng thái cuối. Không kết luận PASS chỉ vì reservation chưa được giải phóng ngay sau callback.

## 6. Kiểm tra lỗi giữa các bước có tác dụng phụ

Một kịch bản có thể thất bại sau khi một hoặc nhiều tác dụng phụ đã xảy ra. Test cần xác định hệ thống phải rollback, giữ trạng thái chờ hay thực hiện hành động bù trừ.

### 6.1. Giao dịch nguyên tử

Nếu các thay đổi nằm trong cùng một transaction, lỗi trước commit thường phải khiến các thay đổi trong transaction được rollback. Ví dụ, tạo ghi danh và giảm sức chứa trong cùng transaction:

- Thành công: cả ghi danh và cập nhật sức chứa đều được commit.
- Thất bại trước commit: không có ghi danh mới và sức chứa giữ nguyên.

Test nên tạo lỗi tại điểm phù hợp và kiểm tra tất cả thay đổi liên quan. Không chỉ kiểm tra một bảng nếu bất biến nghiệp vụ liên quan nhiều dữ liệu.

### 6.2. Quy trình phân tán và hành động bù trừ

Một giao dịch xuyên nhiều dịch vụ thường không có một transaction cơ sở dữ liệu chung. Hệ thống có thể dùng saga hoặc quy trình bù trừ. Ví dụ:

1. Giữ chỗ.
2. Yêu cầu thanh toán.
3. Thanh toán thành công.
4. Lỗi khi xác nhận ghi danh.
5. Thực hiện hoàn tiền hoặc chuyển giao dịch sang trạng thái cần đối soát theo chính sách.

Không thể giả định một lệnh rollback cơ sở dữ liệu sẽ hoàn tác khoản thu ở nhà cung cấp. Cần xác định hành động bù trừ cụ thể và kiểm tra trạng thái cuối của từng hệ thống.

| Điểm lỗi | Tác dụng phụ đã xảy ra | Hành vi cần xác minh |
|---|---|---|
| Giữ chỗ thất bại | Chưa có reservation thành công | Không gửi yêu cầu thanh toán |
| Gửi yêu cầu thanh toán thất bại trước khi nhà cung cấp nhận | Reservation đang giữ | Giải phóng hoặc giữ theo chính sách retry đã xác nhận |
| Nhà cung cấp đã thu tiền nhưng phản hồi timeout | Có thể đã có khoản thu | Đối soát cùng mã giao dịch; không thu lần hai |
| Thanh toán thành công nhưng xác nhận ghi danh lỗi | Có khoản thu và reservation | Retry xác nhận hoặc thực hiện bù trừ theo saga; không cấp quyền khi chưa xác nhận |
| Gửi thông báo lỗi sau khi ghi danh thành công | Ghi danh và quyền đã được cấp | Retry thông báo mà không tạo lại giao dịch hoặc ghi danh |

Mỗi hàng là một điểm kiểm tra lỗi. Cần ghi trạng thái mong đợi và chủ sở hữu của từng hành động bù trừ.

### 6.3. Retry và idempotency

Retry có thể tạo tác dụng phụ lặp nếu mỗi lần xử lý đều tạo một giao dịch hoặc bản ghi mới. Với các thao tác có thể được gửi lại, cần xác định khóa idempotency hoặc định danh nghiệp vụ dùng để nhận diện cùng một yêu cầu.

Các kịch bản cần xem xét:

- Gửi cùng yêu cầu hai lần với cùng khóa idempotency.
- Nhà cung cấp gửi lại cùng callback.
- Consumer nhận lại cùng message sau khi xử lý nhưng chưa xác nhận offset.
- Worker thử lại sau khi timeout trong khi lần xử lý trước có thể đã hoàn tất.
- Hai yêu cầu đồng thời cùng thao tác trên một tài nguyên.

Kết quả cần dựa trên hợp đồng: cùng một yêu cầu nghiệp vụ không tạo thêm khoản thu, ghi danh hoặc quyền truy cập ngoài dự kiến. Hệ thống có thể ghi nhiều log kỹ thuật hoặc lần thử, nhưng kết quả nghiệp vụ cần được khử trùng lặp phù hợp. Không mặc định hệ thống bảo đảm giao nhận message đúng một lần.

## 7. Kiểm tra đồng thời tại điểm ra quyết định

Một điểm quyết định dựa trên dữ liệu có thể thay đổi nhanh cần được kiểm tra dưới tải đồng thời. Ví dụ, khi chỉ còn một chỗ, hai người học cùng gửi yêu cầu:

- Cả hai có thể cùng đọc thấy một chỗ còn lại.
- Nếu giữ chỗ không nguyên tử, cả hai có thể cùng được chấp nhận.
- Hệ thống cần bảo đảm sức chứa cuối không vượt giới hạn.

Một test đồng thời cần:

1. Tạo khóa học có đúng một chỗ còn lại.
2. Chuẩn bị hai người học đều đủ điều kiện.
3. Đồng bộ thời điểm gửi hai yêu cầu càng gần nhau càng tốt.
4. Thu thập phản hồi và mã tương quan của cả hai.
5. Kiểm tra số reservation đang hoạt động, ghi danh, danh sách chờ và sức chứa cuối.

Kết quả phụ thuộc chính sách. Có thể một người được giữ chỗ và người còn lại vào danh sách chờ hoặc bị từ chối. Bất biến cần giữ là tổng số chỗ đã giữ và đã xác nhận không vượt sức chứa; không có hai reservation hợp lệ cho cùng một chỗ cuối.

Không dựa vào việc test chạy nhanh hay chậm để giả định đã tạo được cạnh tranh. Cần cơ chế đồng bộ hoặc công cụ kiểm thử tải có thể tạo yêu cầu đồng thời đủ tin cậy.

## 8. Oracle và bằng chứng tại từng điểm

Mỗi điểm quyết định và tác dụng phụ cần có nguồn quan sát phù hợp. Có thể dùng bảng:

| Điểm / bước | Cần chứng minh | Oracle hoặc bằng chứng |
|---|---|---|
| D1: điều kiện tiên quyết | Nhánh đủ hoặc thiếu điều kiện được chọn đúng | Dữ liệu học tập, phản hồi API và mã lý do |
| D2: sức chứa | Quyết định dựa trên số chỗ hiện tại và giữ chỗ không vượt giới hạn | Reservation, số chỗ, transaction hoặc log đồng thời |
| D3: danh sách chờ | Chỉ tạo mục chờ khi chính sách bật và người học đủ điều kiện | Bản ghi waitlist và trạng thái khóa học |
| S1: giữ chỗ | Một reservation được tạo và có thời hạn | ID reservation, trạng thái và expires_at |
| S2: thanh toán | Yêu cầu có mã giao dịch, số tiền và idempotency key đúng | Request log, sandbox provider và transaction record |
| D4: kết quả thanh toán | Thành công, thất bại và chưa rõ được phân biệt | Callback, truy vấn trạng thái và đối soát |
| S3: xác nhận ghi danh | Chỉ xác nhận sau điều kiện thanh toán | Enrollment record và trạng thái reservation |
| S4: cấp quyền | Quyền thuộc đúng người học và khóa học | Entitlement API và thử truy cập tài nguyên |
| S5: thông báo/sự kiện | Đúng loại, đúng người nhận và không trùng | Outbox, event log và notification store |

### 8.1. Dùng correlation ID xuyên suốt

Trong một kịch bản có nhiều dịch vụ, hãy dùng correlation_id hoặc mã nghiệp vụ riêng để liên kết:

- Yêu cầu ghi danh.
- Reservation.
- Yêu cầu và kết quả thanh toán.
- Ghi danh.
- Sự kiện.
- Thông báo.

Điều này giúp lọc đúng tác động của test trong môi trường có dữ liệu khác. Nếu một hệ thống không hỗ trợ correlation ID xuyên suốt, ghi lại các định danh liên kết qua từng phản hồi và log.

### 8.2. Thời điểm kết luận với tác dụng phụ bất đồng bộ

Một sự kiện hoặc email có thể được xử lý sau khi API trả phản hồi. Test phải chờ điều kiện hoàn tất theo hợp đồng, chẳng hạn:

- Message đã được consumer xử lý.
- Reservation đã chuyển sang trạng thái cuối.
- Outbox đã được phát hành.
- Notification store đã ghi nhận thông báo.

Không dùng một khoảng sleep cố định nếu có thể chờ theo điều kiện hoặc trạng thái. Nếu hết thời gian chờ mà chưa xác định được kết quả, báo test bị timeout hoặc bị chặn theo quy ước; không xem việc chưa nhìn thấy tác dụng phụ là bằng chứng nó không xảy ra.

## 9. Xác định mức bao phủ cho kịch bản nghiệp vụ

Không chỉ đếm số bước đã chạy. Cần đánh giá những nhánh và tác dụng phụ nào đã được kiểm tra.

| Chiều bao phủ | Câu hỏi |
|---|---|
| Bao phủ quyết định | Mỗi kết quả có thể có của điểm quyết định đã được kiểm tra chưa? |
| Bao phủ đường đi | Các đường đi chính và đường đi rủi ro cao đã có test chưa? |
| Bao phủ tác dụng phụ | Mọi tác dụng phụ bắt buộc và bị cấm trên từng nhánh đã được xác minh chưa? |
| Bao phủ trạng thái | Trạng thái đầu, trạng thái trung gian và trạng thái cuối có đúng không? |
| Bao phủ lỗi | Lỗi tại từng ranh giới tác dụng phụ có được xử lý đúng không? |
| Bao phủ retry | Yêu cầu lặp, callback lặp và message lặp có tạo kết quả nghiệp vụ trùng không? |
| Bao phủ đồng thời | Các quyết định dựa trên tài nguyên dùng chung có giữ được bất biến không? |
| Bao phủ truy vết | Mỗi test liên kết với quy tắc hoặc rủi ro nguồn chưa? |

### 9.1. Bao phủ nhánh quyết định

Với một điểm quyết định có hai kết quả, có thể đo tỷ lệ nhánh đã được thực thi:

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}{\text{Tổng số nhánh trong phạm vi}}
\times 100\%
\]

Chỉ số này cho biết các nhánh đã chạy, không chứng minh kết quả đúng. Cần báo cáo riêng nhánh đạt, không đạt, bị chặn và chưa chạy.

### 9.2. Bao phủ tác dụng phụ

Có thể lập ma trận giữa nhánh và tác dụng phụ. Ví dụ:

| Nhánh | Reservation | Thanh toán | Ghi danh | Cấp quyền | Danh sách chờ |
|---|---|---|---|---|---|
| Thiếu tiên quyết | Không | Không | Không | Không | Không |
| Hết chỗ, chờ bật | Không | Không | Không | Không | Có |
| Còn chỗ, thanh toán thành công | Có rồi xác nhận | Có | Có | Có | Không |
| Thanh toán thất bại | Có rồi giải phóng | Thất bại, không có khoản thu thành công | Không hoạt động | Không | Không |
| Kết quả thanh toán chưa rõ | Giữ hoặc xử lý theo chính sách | Chờ đối soát | Chưa xác nhận | Chưa cấp | Không |

Mỗi ô cần được liên kết với test case hoặc bằng chứng. Với ô “Không”, phải có khẳng định âm và nguồn quan sát; không được để trống vì không biết có kiểm tra hay không.

### 9.3. Ưu tiên đường đi theo rủi ro

Khi số đường đi tăng nhanh, ưu tiên:

- Nhánh có tác động tài chính hoặc cấp quyền.
- Nhánh có thể tạo dữ liệu trùng hoặc làm mất dữ liệu.
- Nhánh liên quan đến tài nguyên giới hạn như chỗ học hoặc tồn kho.
- Nhánh có phụ thuộc bên thứ ba và timeout.
- Nhánh có hành động bù trừ hoặc trạng thái chưa rõ.
- Nhánh ít được chạy nhưng hậu quả nếu sai rất lớn.

Không cần kiểm tra mọi tổ hợp mọi điều kiện trong mọi đường đi nếu không có tương tác. Dùng bảng quyết định, phân lớp tương đương, giá trị biên và đánh giá rủi ro để chọn tổ hợp có ý nghĩa.

## 10. Tách kịch bản tổng thể thành test case có thể chẩn đoán

Một kịch bản nghiệp vụ có thể là cơ sở cho nhiều test case:

- Test nhánh: xác minh một điểm quyết định chọn đúng nhánh.
- Test tác dụng phụ: xác minh một hành động tạo hoặc không tạo thay đổi theo hợp đồng.
- Test tích hợp: xác minh tương tác giữa các dịch vụ tại một ranh giới.
- Test lỗi: gây lỗi ở một bước và kiểm tra rollback hoặc bù trừ.
- Test đầu cuối: xác minh hành trình nghiệp vụ quan trọng xuyên hệ thống.

Ví dụ, kịch bản ghi danh có phí có thể được chia thành:

| Mã | Mục tiêu | Cấp kiểm thử phù hợp |
|---|---|---|
| TC-BIZ-01 | Từ chối khi thiếu điều kiện tiên quyết | API hoặc tích hợp |
| TC-BIZ-02 | Chọn danh sách chờ khi hết chỗ và được bật | API hoặc tích hợp |
| TC-BIZ-03 | Giữ chỗ nguyên tử khi còn một chỗ | Tích hợp hoặc kiểm thử đồng thời |
| TC-BIZ-04 | Xác nhận ghi danh sau thanh toán thành công | Tích hợp |
| TC-BIZ-05 | Giải phóng chỗ khi thanh toán bị từ chối | Tích hợp |
| TC-BIZ-06 | Đối soát khi timeout sau khi nhà cung cấp có thể đã thu tiền | Tích hợp với sandbox hoặc mô phỏng có kiểm soát |
| TC-BIZ-07 | Xử lý callback lặp mà không tạo giao dịch hoặc ghi danh trùng | API/integration |
| TC-BIZ-08 | Hoàn thành hành trình ghi danh và truy cập khóa học | End-to-end |

Không phải mọi test cần chạy qua giao diện. Thiết lập dữ liệu trực tiếp hoặc gọi API có thể giúp kiểm tra một nhánh nhanh hơn, trong khi test đầu cuối xác minh hành trình người dùng và tích hợp quan trọng.

## 11. Mô tả test case theo điểm quyết định và tác dụng phụ

Một test case cho kịch bản nghiệp vụ nên ghi rõ:

| Trường | Nội dung |
|---|---|
| Mã và tên | Định danh cùng hành vi hoặc nhánh chính |
| Mục tiêu | Quyết định hoặc tác dụng phụ cần xác minh |
| Quy tắc nguồn | Mã yêu cầu, quy tắc hoặc rủi ro |
| Tiền điều kiện | Trạng thái người dùng, đối tượng, cấu hình và tài nguyên |
| Dữ liệu | Giá trị đầu vào, ID riêng và correlation ID |
| Điểm quyết định | Điều kiện được đánh giá và nhánh mong đợi |
| Bước có tác dụng phụ | Hành động được phép xảy ra theo thứ tự |
| Khẳng định dương | Trạng thái, dữ liệu hoặc sự kiện phải có |
| Khẳng định âm | Trạng thái hoặc tác dụng phụ phải vắng mặt |
| Điều kiện chờ | Tiêu chí hoàn tất xử lý đồng bộ/bất đồng bộ |
| Bằng chứng | Nguồn quan sát và định danh liên kết |
| Hậu điều kiện | Trạng thái cuối và cleanup |

Ví dụ cách diễn đạt:

“Cho trước người học đã đăng nhập, đủ điều kiện tiên quyết và khóa học còn đúng một chỗ; khi hai người học gửi yêu cầu ghi danh đồng thời, hệ thống chỉ được giữ chỗ cho một người. Người còn lại được đưa vào danh sách chờ hoặc bị từ chối theo chính sách. Tổng số reservation đang hoạt động và ghi danh đã xác nhận không vượt sức chứa. Chỉ yêu cầu được chấp nhận mới được đi tiếp đến thanh toán.”

Câu mô tả này xác định điều kiện, hành động, điểm quyết định và bất biến. Các bước kỹ thuật để đồng bộ hai yêu cầu và truy vấn dữ liệu sẽ được ghi trong phần thực hiện của test case.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra kết quả cuối | Không biết nhánh sai hay tác dụng phụ sai tạo ra lỗi | Ghi nhận trạng thái và bằng chứng tại các điểm quan trọng |
| Coi mọi bước là bước đọc | Bỏ qua thay đổi dữ liệu hoặc gọi dịch vụ ngoài | Đánh dấu rõ từng side-effect step |
| Chỉ kiểm tra nhánh được chọn | Không phát hiện hành động của nhánh khác vẫn chạy | Kiểm tra cả tác dụng phụ bị cấm |
| Thực hiện tác dụng phụ trước khi kiểm tra điều kiện | Có thể giữ chỗ, thu tiền hoặc cấp quyền sai | Xác định thứ tự quyết định và tác dụng phụ theo hợp đồng |
| Xem timeout là thất bại chắc chắn | Retry có thể tạo giao dịch trùng | Phân biệt thất bại, thành công và chưa rõ; đối soát trước khi thử lại |
| Bỏ qua callback hoặc message lặp | Tạo giao dịch, ghi danh hoặc thông báo trùng | Kiểm tra idempotency và khử trùng lặp |
| Giả định rollback bao phủ dịch vụ ngoài | Dữ liệu nội bộ được hoàn tác nhưng tiền vẫn đã thu | Xác minh saga và hành động bù trừ |
| Chờ một khoảng thời gian tùy ý | Test bất ổn hoặc kết luận sai về tác dụng phụ bất đồng bộ | Chờ điều kiện hoàn tất theo hợp đồng |
| Gộp mọi đường đi vào một test lớn | Khó chẩn đoán và dễ phụ thuộc trạng thái | Tạo test nhánh, test tích hợp và test đầu cuối có mục tiêu rõ |
| Không truy vết quyết định | Khó cập nhật khi chính sách đổi | Liên kết từng điểm và test với quy tắc nguồn |

## 13. Checklist rà soát kịch bản trước khi thực thi

- [ ] Mục tiêu nghiệp vụ và phạm vi kịch bản đã rõ.
- [ ] Mọi điểm ra quyết định có điều kiện và kết quả nhánh cụ thể.
- [ ] Các giả định ngoài phạm vi được ghi lại.
- [ ] Mọi bước có tác dụng phụ đã được đánh dấu.
- [ ] Thời điểm và thứ tự tác dụng phụ được xác định.
- [ ] Mỗi nhánh có danh sách tác dụng phụ phải xảy ra và phải vắng mặt.
- [ ] Trạng thái trước, trong và sau mỗi tác động quan trọng được xác định.
- [ ] Lỗi giữa các bước có rollback hoặc hành động bù trừ rõ.
- [ ] Timeout được phân biệt với thất bại và có cách đối soát.
- [ ] Retry, callback lặp và message lặp được xem xét.
- [ ] Tác động đồng thời lên tài nguyên giới hạn được kiểm tra nếu liên quan.
- [ ] Oracle và bằng chứng được chọn cho từng điểm quyết định/tác dụng phụ.
- [ ] Điều kiện hoàn tất xử lý bất đồng bộ được xác định.
- [ ] Test case truy vết được đến yêu cầu, quy tắc và rủi ro.
- [ ] Mức bao phủ nhánh và tác dụng phụ được báo cáo riêng.

## Kết luận

Thiết kế kiểm thử theo kịch bản nghiệp vụ cần nhìn rõ nơi hệ thống ra quyết định và nơi hệ thống tạo thay đổi. Điểm ra quyết định xác định nhánh; bước có tác dụng phụ thay đổi dữ liệu, tài nguyên hoặc hệ thống liên quan. Khi lập bản đồ luồng, liệt kê tác dụng phụ theo từng nhánh, kiểm tra cả hành động phải có và phải vắng mặt, rồi thử lỗi, retry và đồng thời tại các ranh giới quan trọng, nhóm có thể xác minh hành vi xuyên suốt với bằng chứng rõ ràng. Truy vết từng quyết định và tác dụng phụ về quy tắc nguồn giúp bộ test tiếp tục đáng tin cậy khi nghiệp vụ thay đổi.
