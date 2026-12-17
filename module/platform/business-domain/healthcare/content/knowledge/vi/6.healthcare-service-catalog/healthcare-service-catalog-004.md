# Dịch vụ có thể đặt lịch và tài nguyên cần giữ chỗ

> **Trọng tâm bài học:** Chuyển một dịch vụ được mở đặt lịch thành cam kết có đủ phòng, thiết bị, nhân sự và thời gian của người bệnh trong các khoảng cần dùng. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi toàn bộ tổ hợp tài nguyên còn khả dụng; lịch hẹn, bản giữ chỗ, chỉ định, lượt tiếp nhận, kết quả và khoản thu có vòng đời riêng nhưng phải truy vết được liên kết.

## Mục tiêu học tập

- Phân biệt dịch vụ có hiệu lực, có thể chỉ định, có thể đặt lịch và có thể thanh toán.
- Thiết kế cấu hình cung cấp dịch vụ theo địa điểm, phiên bản và nhu cầu tài nguyên có phần giữ trước/sau.
- Tính khoảng chiếm dụng và công suất đồng thời để quyết định nhận hoặc từ chối một yêu cầu đặt.
- Kiểm chứng giữ tạm, xác nhận đúng hạn, gửi lặp và hai yêu cầu cạnh tranh mà không tạo bản giữ mồ côi.
- Đặc tả đổi/hủy, gộp hồ sơ và liên kết kết quả có phân quyền, lưu vết và tách trách nhiệm tài chính từng bên.

Trong danh mục dịch vụ y tế, một dịch vụ có giá và mã thanh toán chưa chắc đã có thể đặt lịch. Để đưa dịch vụ lên kênh đặt hẹn, cơ sở phải biết dịch vụ diễn ra ở đâu, vào thời gian nào, ai hoặc nhóm nào có thể thực hiện, cần giữ những tài nguyên nào và điều kiện nào làm cho chỗ đó thực sự còn trống.

Bài học tập trung vào mô hình vận hành của **BUSINESS_DOMAIN_HEALTHCARE**: từ danh mục đến đặt lịch, tiếp nhận và chuyển sang lượt khám hoặc thực hiện dịch vụ. Các thời lượng, mã, lịch làm việc và công suất dưới đây là dữ liệu giả lập để phân tích yêu cầu, không phải tiêu chuẩn chuyên môn, thời gian thực hiện khuyến nghị hay hướng dẫn chẩn đoán, điều trị. Điều kiện chuyên môn phải do bộ phận có thẩm quyền của cơ sở phê duyệt; hệ thống chỉ áp dụng cấu hình đã được duyệt.

## 1. Khi nào một dịch vụ được phép mở đặt lịch?

Một dịch vụ có thể được kinh doanh, được chỉ định hoặc được thu tiền nhưng chưa có lịch đặt trực tiếp cho người bệnh. BA cần phân tách ít nhất bốn thuộc tính:

| Thuộc tính | Câu hỏi nghiệp vụ | Ví dụ vận hành |
|---|---|---|
| Đang có hiệu lực | Mã dịch vụ có được sử dụng tại thời điểm này không? | Dịch vụ ngừng từ ngày hiệu lực đã duyệt |
| Có thể chỉ định | Người có quyền có thể tạo yêu cầu thực hiện không? | Có thể chỉ định nhưng phải điều phối thủ công |
| Có thể đặt lịch | Hệ thống có xác định được giờ và bộ tài nguyên cần giữ không? | Có thể đặt tại chi nhánh A, chưa mở tại chi nhánh B |
| Có thể thanh toán | Có cơ chế giá, bên thanh toán và đối soát phù hợp không? | Chưa xác định quyền lợi bảo hiểm nhưng vẫn cho giữ chỗ theo chính sách |

Không dùng một cờ `active` để đại diện cho cả bốn thuộc tính. Cũng không suy ra “có thể đặt lịch” chỉ từ việc dịch vụ có trong bảng giá.

Một cấu hình mở đặt lịch cần làm rõ:

- **Đơn vị cung cấp:** chi nhánh, khoa/phòng và địa điểm thực hiện.
- **Đối tượng đặt:** người bệnh tự đặt, nhân viên tiếp nhận đặt hộ hay điều phối viên đặt từ một chỉ định đã tồn tại.
- **Kênh:** cổng người bệnh, quầy, tổng đài hoặc hệ thống tích hợp; mọi kênh phải dùng chung quy tắc chống đặt trùng.
- **Điều kiện đầu vào:** cần định danh người bệnh, chỉ định hợp lệ, giấy tờ hoặc bước duyệt nào. Không tự biến điều kiện hành chính thành đánh giá chuyên môn.
- **Cửa sổ đặt:** mở trước bao lâu, ngừng nhận trước giờ bắt đầu bao lâu, múi giờ nào được dùng.
- **Tài nguyên, lịch và công suất:** đủ toàn bộ tài nguyên bắt buộc trong đúng khoảng cần dùng.
- **Quy tắc giữ và xác nhận:** chỗ được giữ tạm bao lâu, sự kiện nào xác nhận chỗ, xử lý ra sao khi xác nhận đến muộn.

Có thể tách `bookable_by_patient` và `bookable_by_staff`. Một dịch vụ không mở công khai vẫn có thể được nhân viên có quyền điều phối. Quyền điều phối không có nghĩa là được bỏ qua xung đột tài nguyên.

## 2. Phân biệt các đối tượng trước khi mô hình hóa

Đặt lịch liên quan nhiều hồ sơ, nhưng các hồ sơ này không thay thế nhau.

| Đối tượng | Vai trò | Không nên hiểu thành |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết dữ liệu của một người | Một lịch hẹn hoặc một đợt điều trị |
| Lịch hẹn | Cam kết thời gian, địa điểm và dịch vụ dự kiến | Bằng chứng người bệnh đã đến hoặc dịch vụ đã hoàn thành |
| Lượt khám/lượt tiếp nhận | Ghi nhận lần người bệnh được tiếp nhận theo quy trình cơ sở | Bản sao của mọi lịch hẹn trong danh mục |
| Chỉ định dịch vụ | Yêu cầu thực hiện do người có quyền tạo | Một chỗ đã được đặt trên lịch |
| Phiếu thực hiện | Theo dõi tiến trình thực hiện dịch vụ cụ thể | Kết quả chuyên môn đã được duyệt |
| Kết quả | Đầu ra có phiên bản, trạng thái duyệt và người chịu trách nhiệm | Trạng thái “còn chỗ” của lịch |
| Bản giữ chỗ tài nguyên | Quyền sử dụng tài nguyên trong khoảng thời gian và số lượng xác định | Quyền lợi bảo hiểm hoặc chứng từ thanh toán |

Quan hệ không nhất thiết là một-một. Một lượt tiếp nhận có thể liên kết nhiều lịch dịch vụ. Một chỉ định có thể chưa được xếp lịch; lịch hẹn bị hủy không nhất thiết làm chỉ định bị hủy. Nếu một gói đặt chứa nhiều dịch vụ, cần lưu từng thành phần, thứ tự và bản giữ chỗ riêng thay vì chỉ lưu tên gói.

Khi tiếp nhận, hệ thống nên liên kết lịch hẹn với lượt thực tế theo quy tắc đã duyệt. Không tạo một lượt mới mỗi khi nhân viên mở màn hình lịch. Việc đổi giờ hẹn không sửa kết quả đã ban hành. Nếu quy trình khác cho phép điều chỉnh kết quả, phải dùng luồng điều chỉnh có phiên bản, lý do, người thực hiện và lịch sử, không ghi đè kết quả qua chức năng lịch hẹn.

## 3. Tài nguyên phải là đối tượng có lịch và khả năng phục vụ

### 3.1. Loại tài nguyên

| Loại | Cách giữ chỗ thường dùng | Điều cần phân tích |
|---|---|---|
| Nhân sự cụ thể | Một định danh trong một khoảng thời gian | Vai trò được duyệt, ca làm việc, nghỉ, phân công tại địa điểm |
| Phòng | Phòng cụ thể hoặc nhóm phòng tương đương | Loại phòng, vị trí, khả năng chuyển đổi, thời gian chuẩn bị |
| Thiết bị | Thiết bị cụ thể hoặc nhóm thiết bị thay thế được | Khả năng phục vụ theo danh mục, bảo trì, địa điểm hiện tại |
| Quầy/khu vực có công suất | Số đơn vị công suất trong khoảng thời gian | Công suất thực mở theo ca, không chỉ số quầy vật lý |
| Tài nguyên phụ trợ | Giữ khi thực sự là nút thắt đã được xác nhận | Khả năng có lịch độc lập và quy tắc cấp phát |
| Thời gian của người bệnh | Khoảng người bệnh cần có mặt cho dịch vụ | Tránh nhận hai hẹn chồng nhau và thời gian di chuyển nếu có |

Không coi mọi vật tư là một tài nguyên đặt lịch. Vật tư tiêu hao thường thuộc quản lý tồn kho và cấp phát. Nếu một loại vật tư khan hiếm là điều kiện để xác nhận lịch, cần một quy tắc liên kết tồn khả dụng riêng; một chỗ trống trên phòng không chứng minh vật tư còn đủ.

Tương tự, số chỗ ngồi chờ không tự động là công suất thực hiện dịch vụ. Công suất thực phải gắn với các nguồn lực đang mở trong khoảng thời gian đó.

### 3.2. Tài nguyên cụ thể và nhóm thay thế

Có hai quyết định khác nhau:

1. **Điều kiện đủ:** những tài nguyên nào đáp ứng cấu hình dịch vụ tại địa điểm đã chọn?
2. **Phân bổ:** tài nguyên nào trong tập hợp đủ điều kiện được giữ cho lần đặt này?

Ví dụ, dịch vụ A yêu cầu một nhân viên thuộc nhóm `NH-A`. Người bệnh không nhất thiết chọn nhân viên cụ thể, nhưng hệ thống vẫn phải đảm bảo có ít nhất một phân bổ khả thi. Cách đơn giản là cấp phát một người cụ thể ngay khi giữ chỗ. Nếu giữ theo nhóm và cấp phát người sau, phải chứng minh công suất nhóm không bị đếm trùng giữa các dịch vụ và lưu rõ thời điểm phải hoàn tất phân công.

Không được cộng “2 người trong nhóm” với “1 người đã chọn đích danh” nếu người được chọn cũng nằm trong hai người đó. Đổi từ giữ nhóm sang gán cụ thể phải chuyển cùng một quyền giữ, không tạo thêm một quyền sử dụng độc lập.

### 3.3. Khoảng chiếm dụng có thể khác nhau

Với giờ bắt đầu dịch vụ là `s`, thời lượng dịch vụ là `d`, tài nguyên `r` có phần giữ trước `p_r` và phần giữ sau `q_r`:

```text
Khoảng dịch vụ dự kiến:       [s, s + d)
Khoảng giữ tài nguyên r:      [s - p_r, s + d + q_r)
```

Khoảng nửa kín `[a, b)` nghĩa là có chiếm dụng tại `a` và không còn chiếm dụng từ `b`. Hai khoảng `[09:00, 09:30)` và `[09:30, 10:00)` không giao nhau. Khi có phần giữ trước/sau, phải so khoảng giữ thực, không chỉ so giờ hiển thị cho người bệnh.

Phần giữ trước/sau có thể dành cho thiết lập hoặc bàn giao theo cấu hình vận hành đã duyệt. Không mặc định mọi tài nguyên và người bệnh đều phải chịu cùng phần đệm. Nếu nhân viên cũng phải tham gia chuẩn bị, khoảng của nhân viên phải thể hiện riêng; không giấu thời gian đó trong ghi chú.

Lịch mở phải bao phủ **toàn bộ khoảng giữ**, kể cả phần đệm. Một dịch vụ bắt đầu lúc 08:00 có thể không đặt được nếu phòng chỉ mở từ 08:00 nhưng cần được giữ từ 07:55.

## 4. Bộ cấu hình tối thiểu trong danh mục

Nên tách định nghĩa dịch vụ khỏi cấu hình cung cấp tại từng địa điểm và từng phiên bản hiệu lực.

| Nhóm dữ liệu | Trường gợi ý | Ý nghĩa cần chốt |
|---|---|---|
| Định danh | `service_id`, mã, tên hiển thị | Mã ổn định, không dùng tên làm khóa |
| Cung cấp | `offering_id`, địa điểm, đơn vị phụ trách | Một dịch vụ có thể có nhiều cấu hình cung cấp |
| Hiệu lực | `version`, `valid_from`, `valid_to` | Chọn cấu hình theo thời điểm phục vụ và chính sách đã duyệt |
| Đặt lịch | kênh, đối tượng, cửa sổ mở, bước giờ bắt đầu | Bước hiển thị giờ bắt đầu không đồng nghĩa thời lượng dịch vụ |
| Thời lượng | `duration_minutes`, quy tắc biến thể đã duyệt | Không để nhân viên tự nhập bất kỳ thời lượng nào ngoài quyền |
| Nhu cầu tài nguyên | loại/nhóm, số lượng, giữ trước/sau | Một tổ hợp đầy đủ, gồm cả yêu cầu đồng thời hoặc tuần tự |
| Xác nhận | thời hạn giữ tạm, điều kiện xác nhận | Có thể phụ thuộc duyệt hoặc thanh toán theo chính sách |
| Giới hạn | quy tắc trùng người bệnh, địa điểm, di chuyển | Nêu rõ đối tượng và khoảng áp dụng |
| Thay đổi | chính sách đổi/hủy và thẩm quyền ngoại lệ | Tách khỏi quy tắc hoàn tiền |
| Liên kết tài chính | phiên bản giá, nhóm quyền lợi, điều kiện thu | Không dùng để suy luận công suất |

Một màn hình biên tập danh mục nên cảnh báo khi bật đặt lịch nhưng thiếu thời lượng, thiếu nhu cầu tài nguyên, không có lịch mở hoặc chưa có cơ chế xác nhận. Nếu cho lưu nháp, phải phân biệt rõ “lưu cấu hình” với “phát hành cấu hình để nhận hẹn”.

Khi thay đổi thời lượng từ phiên bản mới, không tự kéo dài các hẹn đã xác nhận rồi gây chồng lịch. Mỗi hẹn cần lưu phiên bản và các khoảng giữ đã chốt. Tác động đến hẹn cũ phải được đánh giá, lập danh sách xung đột và xử lý bằng quy trình đổi lịch có lưu vết. Ngừng nhận hẹn mới cũng không được âm thầm hủy hẹn cũ.

## 5. Xác định còn chỗ bằng cả bộ tài nguyên

### 5.1. Điều kiện khả dụng

Với một giờ bắt đầu được đề xuất, phải đồng thời thỏa mãn:

- Cấu hình dịch vụ có hiệu lực và kênh được phép đặt.
- Điều kiện đầu vào đã đủ cho bước giữ chỗ hoặc bước xác nhận tương ứng.
- Có tổ hợp tài nguyên đủ điều kiện tại đúng địa điểm.
- Mọi khoảng giữ nằm trong lịch mở, ngoài thời gian nghỉ, bảo trì và đóng lịch.
- Trong suốt mỗi khoảng giữ, tổng lượng đang chiếm dụng cộng lượng mới không vượt công suất khả dụng.
- Khoảng cần có mặt của người bệnh không xung đột với hẹn khác theo chính sách, kể cả di chuyển nếu áp dụng.

Với tài nguyên công suất `C_r(t)`, điều kiện là:

```text
Với mọi thời điểm t trong khoảng giữ của yêu cầu mới:
  Tổng số đơn vị của các giữ chỗ còn hiệu lực tại t
  + Số đơn vị yêu cầu mới tại t
  <= C_r(t)
```

Chỉ tính bản giữ tạm chưa hết hạn và bản đã xác nhận còn hiệu lực. Không tính bản đã được giải phóng hoặc hết hạn. Khi một lần đặt yêu cầu nhiều đơn vị cùng lúc, phải cộng đúng số lượng đó, không chỉ đếm số lịch hẹn.

Không cộng mọi bản ghi có giao nhau với yêu cầu mới rồi kết luận vượt công suất. Hai bản ghi có thể giao với yêu cầu mới ở hai đoạn khác nhau nhưng không giao nhau với nhau. Cần kiểm tra tổng đồng thời trên từng đoạn được tạo bởi các mốc bắt đầu/kết thúc. Công suất cũng có thể thay đổi giữa ca, nên mốc đổi công suất phải tham gia phép kiểm tra.

### 5.2. Vì sao một ô lịch trống chưa đủ?

Một phòng có thể trống nhưng thiết bị đã có người giữ. Một nhân viên có thể rảnh nhưng đang được phân công tại địa điểm khác. Một dịch vụ có thể kéo dài qua hai ô hiển thị 15 phút. Vì vậy, số ô trống trên giao diện không phải nguồn sự thật về công suất.

Kết quả tra cứu lịch chỉ phản ánh tình trạng lúc tra cứu. Khi người dùng bấm giữ hoặc xác nhận, hệ thống phải kiểm tra lại tại điểm ghi nhận có tính nguyên tử. Hai người cùng nhìn thấy một ô không được cùng nhận cam kết cho một tài nguyên công suất một.

### 5.3. Dịch vụ nhiều bước

Một gói gồm tiếp nhận, thực hiện và bàn giao có thể cần các tài nguyên khác nhau ở những khoảng khác nhau. BA cần quyết định:

- Các bước phải đúng thứ tự hay có thể song song?
- Có giới hạn khoảng chờ giữa các bước không?
- Có cho giữ một phần gói không? Nếu có, giao diện phải ghi rõ phần chưa được bảo đảm.
- Nếu một bước thất bại, giải phóng cả gói hay giữ phần đã xác nhận theo chính sách nào?

Nếu sản phẩm hứa “đã đặt cả gói”, việc xác nhận phải thành công cho toàn bộ các phần bắt buộc. Không nhận tiền với thông báo cả gói đã chắc chắn khi chỉ có một phần tài nguyên được giữ. Quy tắc trình tự ở đây chỉ mô hình hóa luồng vận hành đã duyệt, không quyết định trình tự chuyên môn.

## 6. Giữ tạm, xác nhận và giải phóng

Có thể sử dụng mô hình sau cho **bản giữ chỗ tài nguyên**, tách khỏi trạng thái hẹn, thanh toán và thực hiện:

```mermaid
flowchart TD
    A["Yêu cầu giữ toàn bộ tổ hợp"] --> B{"Đủ điều kiện và công suất?"}
    B -->|Không| C["Từ chối và không giữ một phần"]
    B -->|Có| H["HELD: giữ tạm có hạn"]
    H -->|Xác nhận hợp lệ trước hạn| K["COMMITTED: đã xác nhận"]
    H -->|Đạt thời điểm hết hạn trước khi xác nhận| E["EXPIRED: mất quyền chiếm dụng"]
    H -->|Bỏ giữ hoặc hủy| R["RELEASED: giải phóng có lý do"]
    K -->|Hủy hoặc đổi thành công| R
    K -->|Kết thúc khoảng chiếm dụng gồm phần đệm| R
```

- `HELD`: giữ tạm có `expires_at`; vẫn chiếm công suất khi chưa hết hạn.
- `COMMITTED`: giữ đã được xác nhận; không tự hết hạn chỉ vì thời hạn giữ tạm cũ đã qua.
- `EXPIRED`: giữ tạm hết hạn, không còn quyền chiếm công suất.
- `RELEASED`: đã giải phóng; lưu lý do và tham chiếu giao dịch gây giải phóng.

Trạng thái hẹn có thể là chờ xác nhận, đã xác nhận, đã đến, hủy hoặc không đến. Việc hẹn đã đến không tự giải phóng phòng; việc thanh toán thành công cũng không đồng nghĩa đã có chỗ. Thời điểm giải phóng khi hoàn tất phải tôn trọng phần giữ sau. Nếu có kéo dài thực tế, cần cập nhật chặn tài nguyên và điều phối các hẹn bị ảnh hưởng, không chỉ đổi nhãn trạng thái.

### 6.1. Luồng ghi nhận nên có các bảo đảm gì?

```text
1. Nhận yêu cầu cùng khóa chống lặp.
2. Kiểm tra quyền, điều kiện đầu vào và phiên bản cấu hình.
3. Tính các khoảng giữ cho toàn bộ tài nguyên bắt buộc.
4. Trong một thao tác ghi nhận có kiểm soát cạnh tranh:
   - kiểm tra lại công suất và trạng thái hiện thời;
   - giữ toàn bộ tổ hợp hoặc không giữ gì;
   - lưu hạn giữ và mã yêu cầu.
5. Trả mã giữ chỗ, thời hạn và phần việc còn chờ.
6. Khi xác nhận, kiểm tra lại bản giữ còn hiệu lực;
   chuyển cả tổ hợp sang COMMITTED theo cùng quy tắc nhất quán.
```

Khóa chống lặp phải gắn với cùng người gọi, cùng thao tác và cùng nội dung yêu cầu. Gửi lại cùng khóa với cùng nội dung trả lại kết quả đã có, không giữ thêm chỗ. Cùng khóa nhưng nội dung khác phải bị từ chối hoặc yêu cầu khóa mới; không âm thầm thay thế lịch cũ.

Nếu dùng nhiều hệ thống mà không thể ghi tất cả trong một giao dịch, cần cơ chế điều phối và bù trừ rõ ràng. Chưa được thông báo xác nhận cuối cùng trước khi nhận đủ bảo đảm từ các phần bắt buộc. Lỗi giữ thiết bị sau khi đã giữ phòng phải giải phóng phần giữ phòng hoặc đưa vào trạng thái chờ xử lý có thời hạn, không để chỗ bị khóa vô hạn.

### 6.2. Xác nhận đến đúng lúc hết hạn

Sử dụng đồng hồ phía máy chủ và một quy tắc biên rõ ràng, chẳng hạn bản giữ có hiệu lực khi `now < expires_at`. Tại `now = expires_at`, bản giữ tạm không còn hiệu lực. Việc xác nhận và việc hết hạn phải được phân xử bằng cùng cơ chế ghi nhận có kiểm soát cạnh tranh.

Tiến trình dọn bản ghi hết hạn chỉ giúp cập nhật trạng thái. Không được phụ thuộc hoàn toàn vào nó để trả chỗ: phép kiểm tra công suất phải tự loại bản giữ tạm đã quá hạn dù nhãn chưa kịp đổi.

Nếu thanh toán đến sau khi giữ tạm hết hạn, không phục hồi chỗ bằng cách sửa trạng thái cũ. Hệ thống thử cấp phát lại theo quy tắc và công suất hiện tại; nếu không thành công, đưa khoản tiền vào luồng xử lý phù hợp như hoàn/đối soát theo thẩm quyền, thông báo chưa xác nhận được lịch. Không tự hủy quyền giữ của người khác để lấy lại chỗ.

## 7. Ví dụ hoàn chỉnh: từ cấu hình dịch vụ đến hẹn có đủ tài nguyên

### 7.1. Dữ kiện tự chứa

Tất cả dữ liệu là giả lập. Ngày phục vụ là **12/04/2027**, múi giờ **Asia/Ho_Chi_Minh**. Không có nghỉ, bảo trì hoặc hẹn khác ngoài các bản ghi được nêu trong từng câu. Mỗi câu kiểm chứng độc lập trừ khi nói rõ dùng tiếp dữ liệu trước.

Dịch vụ `DV-A`, tên hiển thị “Dịch vụ cận lâm sàng A”, được phép nhận hẹn tại `CS-A` theo cấu hình `v1`:

| Thành phần | Quy tắc giả lập |
|---|---|
| Thời lượng dịch vụ | 30 phút |
| Giờ bắt đầu được chọn | Bội số 15 phút trong giờ mở |
| Phòng | Chính xác `P-01`, công suất 1, giữ 5 phút trước và 10 phút sau dịch vụ |
| Thiết bị | Chính xác `TB-01`, công suất 1, cùng khoảng giữ với phòng |
| Nhân sự | Một trong `NV-01`, `NV-02`, mỗi người công suất 1, giữ đúng 30 phút dịch vụ |
| Người bệnh | Cần có mặt trong 30 phút dịch vụ; không đặt chồng khoảng này |
| Giờ mở tài nguyên | 08:00–12:00 cho mọi tài nguyên nêu trên |
| Giữ tạm | 5 phút theo thời điểm máy chủ; không có điều kiện thanh toán trong bài này |
| Xác nhận | Tất cả phần giữ phải còn hiệu lực và được xác nhận cùng tổ hợp |

Các thời lượng trên chỉ là tham số vận hành để làm bài. Không suy rộng cho bất kỳ dịch vụ thực tế nào.

Bản hẹn `H-101` cho `NB-001` đã xác nhận, bắt đầu 09:00, gán `NV-01`:

| Đối tượng | Khoảng đã giữ |
|---|---|
| Người bệnh `NB-001` | [09:00, 09:30) |
| Nhân sự `NV-01` | [09:00, 09:30) |
| Phòng `P-01` | [08:55, 09:40) |
| Thiết bị `TB-01` | [08:55, 09:40) |

### 7.2. Sản phẩm đầu ra và diễn tiến đầu-cuối

Theo đúng dữ kiện mục 7.1, `NB-002` có chỉ định hợp lệ `CD-201` và chọn 09:45 với `NV-02`. Cấu hình giả lập cho phép tiếp nhận sau xác nhận hẹn, không yêu cầu thu trước. Không có hẹn khác của `NB-002`. Tất cả mốc sau đều ngày 12/04/2027, múi giờ đã nêu.

| Mốc/sự kiện | Thao tác và đầu ra phải quan sát được |
|---|---|
| 08:00:00 — yêu cầu `REQ-201`, khóa `KEY-201` | Kiểm tra lại cấu hình `CS-A/DV-A/v1`; tạo tổ hợp giữ `G-201` và hẹn chờ xác nhận `H-201`, hết hạn 08:05:00; liên kết `NB-002` và `CD-201` |
| 08:00:02 — gửi lại cùng khóa, cùng nội dung | Trả lại `G-201/H-201` và hạn cũ; không tạo hẹn, bản giữ hoặc thời hạn mới |
| 08:04:00 — xác nhận | Cả tổ hợp còn hiệu lực; chuyển tất cả bản giữ sang `COMMITTED`, hẹn sang đã xác nhận; trả thông báo hẹn 09:45 tại `CS-A` |
| 09:40:00 — tiếp nhận | Tạo/liên kết lượt `LK-201` theo quy tắc tiếp nhận, không tạo lại `CD-201` và không coi dịch vụ đã hoàn thành |
| 10:15:00 — kết thúc phần dịch vụ theo dữ kiện giả lập | Phần nhân sự/người bệnh kết thúc; phòng và thiết bị vẫn chiếm dụng đến 10:25; nếu thực tế kéo dài thì chuyển điều phối theo mục 9.4 |
| 10:25:00 — kết thúc quyền chiếm dụng | Các khoảng giữ đều đã kết thúc; lưu lý do giải phóng. Kết quả, nếu có, được lập/duyệt ở luồng riêng, không suy ra từ sự kiện giải phóng |

**Bộ bản ghi bàn giao cho đội triển khai/nghiệm thu:**

| Đối tượng | Giá trị đã chốt sau xác nhận 08:04:00 |
|---|---|
| Hẹn `H-201` | `NB-002`, `CD-201`, `CS-A/DV-A/v1`, 09:45–10:15, trạng thái đã xác nhận |
| Giữ `G-201-P` | Tổ hợp `G-201`, `P-01`, 1 đơn vị, [09:40, 10:25), `COMMITTED` |
| Giữ `G-201-TB` | Tổ hợp `G-201`, `TB-01`, 1 đơn vị, [09:40, 10:25), `COMMITTED` |
| Giữ `G-201-NV` | Tổ hợp `G-201`, `NV-02`, 1 đơn vị, [09:45, 10:15), `COMMITTED` |
| Ràng buộc người bệnh | `NB-002`, [09:45, 10:15); dùng để chống chồng hẹn, không tính như công suất phòng |
| Liên kết thực tế | `LK-201` được liên kết sau tiếp nhận; tại 08:04:00 chưa có lượt/kết quả được tạo chỉ vì xác nhận hẹn |
| Dấu vết | `REQ-201`, người thao tác, thời điểm máy chủ, phiên bản `v1`, trước/sau và mã tổ hợp; không ghi toàn bộ hồ sơ sức khỏe vào nhật ký |

**Ba quyết định thiết kế và lý do:**

1. Giữ phòng/thiết bị từ 09:40, không từ 09:45, vì phần chuẩn bị cũng tiêu thụ công suất. Biên 09:40 nối với hẹn `H-101` là hợp lệ theo `[a, b)`.
2. Dùng mã tổ hợp cùng các bản giữ thành phần vì một hẹn chỉ có ý nghĩa khi đủ cả ba tài nguyên; nghiệm thu phải kiểm tra không có phần giữ mồ côi sau lỗi.
3. Giữ nguyên mã hẹn và hạn khi gửi lặp, đồng thời lưu phiên bản cấu hình, vì thử lại không được chiếm thêm chỗ hoặc kéo dài hạn; thay cấu hình tương lai không viết lại cam kết cũ.

**Nhánh ngoại lệ:** Với một lượt chạy độc lập, nếu chưa xác nhận trước 08:05:00 thì `G-201` hết quyền giữ. Khi yêu cầu xác nhận đến đúng 08:05:00, trả “giữ chỗ đã hết hạn”; không chuyển sang `COMMITTED`, không tạo `LK-201`. Muốn đặt tiếp phải thử cấp phát mới và kiểm tra công suất hiện tại. Nếu giữ được phòng nhưng bước giữ thiết bị thất bại, toàn bộ lần giữ phải thất bại và phần giữ phòng phải được bù trừ, không thông báo hẹn đã xác nhận.

### 7.3. Kiểm chứng các nhánh biên

1. `NB-002` chọn 09:30, `NV-02`. Có thể xác nhận không? Chỉ rõ tài nguyên gây xung đột và độ dài phần giao nhau.
2. `NB-002` chọn 09:45, `NV-02`. Chỗ có khả dụng không? Tính đủ các khoảng giữ.
3. Không xét `H-101`. Lịch đầu ngày 08:00 có đặt được không? Giờ bắt đầu sớm nhất trên lưới 15 phút là giờ nào?
4. Một bản giữ 09:45 được tạo lúc 08:00:00, hết hạn 08:05:00. Chưa xác nhận. Yêu cầu xác nhận đến lúc 08:05:00 có được dùng lại quyền giữ đó không?
5. Hai nhân viên cùng giữ `DV-A` lúc 09:45 cho hai người bệnh khác nhau, đều thấy lịch trống trước đó. Hệ thống được phép trả bao nhiêu kết quả giữ thành công cho cùng `P-01` và `TB-01`?

<details>
<summary>Đối chiếu 5 nhánh biên của sản phẩm mẫu</summary>

**Câu 1:** Không. Phòng và thiết bị của yêu cầu mới phải được giữ `[09:25, 10:10)`. Hai khoảng này giao với `[08:55, 09:40)` từ 09:25 đến 09:40, tức **15 phút**. Đổi sang `NV-02` không giải quyết thiếu phòng và thiết bị.

**Câu 2:** Có theo dữ kiện đã cho. Dịch vụ và nhân sự mới là `[09:45, 10:15)`; phòng và thiết bị là `[09:40, 10:25)`. Điểm bắt đầu 09:40 trùng điểm kết thúc giữ trước nhưng không tạo giao nhau theo quy ước `[a, b)`. Đây là một tổ hợp hợp lệ, không phải bảo đảm về khả dụng ngoài dữ kiện bài tập.

**Câu 3:** 08:00 không hợp lệ vì phòng và thiết bị phải được giữ từ 07:55, trước giờ mở. Giờ sớm nhất trên lưới là **08:15**, với phòng và thiết bị giữ `[08:10, 08:55)`, nhân sự và người bệnh `[08:15, 08:45)`.

**Câu 4:** Không. Tại đúng hạn, bản giữ đã mất hiệu lực theo quy tắc `now < expires_at`. Chỉ có thể thử cấp phát mới, không tự khôi phục bản giữ cũ.

**Câu 5:** Tối đa **một** kết quả giữ thành công cho khoảng đó khi công suất mỗi tài nguyên là một. Yêu cầu còn lại phải nhận kết quả hết chỗ hoặc phương án giờ khác. Không để cả hai thành công rồi chờ quầy tiếp nhận xử lý.

</details>

Với cấu hình trên, khoảng chiếm dụng phòng và thiết bị của mỗi lần đặt dài **45 phút**, không phải 30 phút. Trong ca 08:00–12:00, khi không có hạn chế khác và chỉ xét `DV-A`, một lịch xếp sát theo lưới có thể bắt đầu 08:15, 09:00, 09:45, 10:30 và 11:15. Năm khoảng giữ lần lượt là 08:10–08:55, 08:55–09:40, 09:40–10:25, 10:25–11:10 và 11:10–11:55: tổng cộng **5 hẹn**. Không thể có 6 hẹn vì cần 270 phút chiếm dụng phòng trong ca 240 phút. Có hai nhân sự không làm tăng giới hạn của phòng và thiết bị dùng chung.

## 8. Công suất nhiều đơn vị: tránh đếm trùng và đếm quá chặt

Xét một tình huống độc lập: dịch vụ tiếp nhận hồ sơ `DV-Q`, mỗi hẹn dùng một đơn vị công suất của `QUAY-A`. Công suất đã mở là 2 trong ca. Không có tài nguyên khác giới hạn và không có phần đệm.

Đang có:

- `Q-01`: [10:00, 10:15), dùng 1 đơn vị.
- `Q-02`: [10:15, 10:30), dùng 1 đơn vị.

Yêu cầu mới `Q-03`: [10:00, 10:30), dùng 1 đơn vị. Yêu cầu này **được phép** theo công suất: 10:00–10:15 tổng bằng 2; 10:15–10:30 cũng bằng 2. Không được tính cả `Q-01` và `Q-02` đồng thời rồi cộng thêm `Q-03` thành 3.

Nếu đã giữ thành công `Q-03`, yêu cầu `Q-04` [10:10, 10:20), dùng 1 đơn vị, sẽ bị từ chối vì cả hai đoạn 10:10–10:15 và 10:15–10:20 đều lên 3. Nếu công suất giảm từ 2 xuống 1 lúc 10:20 do đóng bớt quầy, phải phát hiện `Q-02` và `Q-03` xung đột với cấu hình mới từ 10:20–10:30 và đưa vào điều phối; không tự coi mọi hẹn vẫn hợp lệ vì hợp lệ lúc ban đầu.

Công suất nhóm chỉ đáng tin khi phản ánh nguồn lực thực sự mở. Một quầy có hai vị trí nhưng chỉ một người phục vụ không mặc nhiên có công suất hai. Cách quy đổi phải được đơn vị vận hành xác nhận.

## 9. Đổi lịch, hủy và các ngoại lệ xuyên quy trình

### 9.1. Đổi lịch không làm mất chỗ cũ vô ý

Với một hẹn đã xác nhận, cần tránh chuỗi “xóa chỗ cũ, sau đó thử chỗ mới”. Nếu chỗ mới hết trong lúc thao tác, người bệnh có thể mất cả hai.

Mục tiêu nghiệp vụ là chuyển đổi có kiểm soát:

1. Kiểm tra khả năng đặt mới và quyền đổi.
2. Tạo giữ chỗ mới theo quy tắc, gắn với yêu cầu đổi hẹn.
3. Khi đủ điều kiện, chuyển liên kết hẹn sang tổ hợp mới và giải phóng tổ hợp cũ như một thay đổi nhất quán.
4. Nếu thất bại, bỏ giữ mới và giữ nguyên hẹn cũ.

Trong lúc kiểm tra phải nhận diện các phần giữ thuộc chính hẹn đang được thay thế, tránh tự gây xung đột giả. Việc loại trừ chỉ áp dụng đúng giao dịch đổi và phải được bảo vệ khỏi yêu cầu cạnh tranh khác. Nếu quy trình cần duyệt đổi trước, hạn giữ chỗ mới và thông báo cho người bệnh phải thể hiện đó vẫn là phương án đang chờ, không phải hai hẹn độc lập đã chắc chắn.

### 9.2. Hủy dịch vụ đã thu tiền

Hủy hẹn, hủy chỉ định, giải phóng tài nguyên và hoàn tiền là các hành động khác nhau. Một quy trình hủy cần xác định:

- Hẹn bị hủy ở giai đoạn nào, dịch vụ đã bắt đầu hay đã có thực hiện thực tế chưa?
- Bộ tài nguyên nào được giải phóng và từ thời điểm nào?
- Chỉ định có tiếp tục chờ xếp lịch hay cần một quyết định hủy riêng?
- Khoản đã thu được hoàn, giữ lại hay chuyển sang dịch vụ khác theo chính sách nào, ai duyệt?
- Người bệnh, đơn vị bảo hiểm hoặc bên tài trợ đã trả phần nào? Khoản phải hoàn/điều chỉnh thuộc bên nào?

Ví dụ tài chính giả lập độc lập: giá đã chốt 600.000 đồng, ghi nhận đã thu 200.000 đồng từ người bệnh và 400.000 đồng từ đơn vị bảo lãnh. Nếu hủy trước thực hiện và chính sách cho hoàn toàn bộ, luồng điều chỉnh phải tham chiếu hai khoản thu và đúng bên nhận hoàn. Không hoàn cả 600.000 đồng cho người bệnh. Nếu phần 400.000 đồng mới là dự kiến quyền lợi, chưa phải khoản đã thu, không ghi hoàn tiền cho phần đó; phải điều chỉnh khoản dự kiến hoặc công nợ tương ứng.

Tài nguyên có thể được giải phóng khi quyết định hủy có hiệu lực, dù hoàn tiền còn chờ đối soát. Ngược lại, khoản hoàn hoàn tất không chứng minh tài nguyên đã được giải phóng. Mỗi phần cần trạng thái và bằng chứng riêng; giao diện hiển thị rõ phần còn chờ xử lý.

### 9.3. Hồ sơ người bệnh bị trùng

Nếu `NB-001` và `NB-099` sau xác minh là cùng một người, hai lịch hẹn có thể đã lọt qua kiểm tra trùng người bệnh do khác mã. Luồng gộp hồ sơ phải:

- Do người được cấp quyền thực hiện theo quy trình xác minh; không gộp chỉ vì trùng tên.
- Giữ liên kết từ các mã cũ về hồ sơ đích và lưu lịch sử quyết định.
- Rà soát lại hẹn đang có hiệu lực theo danh tính đã hợp nhất.
- Đánh dấu xung đột để điều phối, không tự xóa hẹn, chỉ định, khoản thu hoặc kết quả.
- Không nhân đôi bản giữ tài nguyên khi chỉ đổi liên kết hồ sơ.

Sau gộp, kiểm tra hẹn mới phải dùng danh tính hợp nhất. Lưu dấu vết giúp giải thích vì sao hai hẹn vốn được chấp nhận nay cần xử lý.

### 9.4. Không đến, đến muộn và quá giờ

Không đến chỉ được xác định theo ngưỡng và thẩm quyền đã thống nhất, không suy ra ngay khi đồng hồ vượt giờ bắt đầu. Việc giải phóng phần thời gian còn lại phải có quy tắc riêng và thông báo phù hợp. Đến muộn không có nghĩa được chen vào khoảng đã cam kết cho người khác.

Khi một dịch vụ kéo dài thực tế, bộ phận vận hành cần thấy các hẹn kế tiếp bị ảnh hưởng và phương án điều phối. Không dùng chức năng “sửa giờ thực tế” để âm thầm đẩy lịch hoặc đổi dữ liệu đã ghi nhận của người bệnh khác.

## 10. Quyền truy cập và dấu vết cần có

Quyền xem lịch không đồng nghĩa quyền xem toàn bộ hồ sơ người bệnh hoặc kết quả. Màn hình tìm chỗ trống chỉ cần dữ liệu khả dụng và thông tin tối thiểu cho điều phối.

| Vai trò minh họa | Quyền phù hợp theo phạm vi được giao | Ranh giới |
|---|---|---|
| Người bệnh | Xem và thao tác hẹn của mình theo chính sách | Không xem định danh người chiếm các chỗ khác |
| Tiếp nhận | Đặt, đổi, hủy theo cơ sở/kênh được cấp quyền | Không tự sửa cấu hình công suất hay kết quả |
| Điều phối | Phân công tài nguyên, xử lý ảnh hưởng đóng lịch | Không tự quyết định hoàn tiền ngoài quyền |
| Quản trị danh mục | Soạn/phát hành cấu hình đã được phê duyệt | Không dùng quyền cấu hình để sửa lịch sử hẹn |
| Thu ngân/đối soát | Xem phần thu, hoàn và trách nhiệm từng bên | Không cần toàn bộ kết quả chuyên môn để hoàn khoản thu |
| Người quản lý hồ sơ | Xác minh và xử lý gộp theo quy trình | Không xóa lịch sử liên kết cũ |
| Người lập/duyệt kết quả | Điều chỉnh kết quả theo vai trò và phạm vi dịch vụ được giao | Không dùng quyền đặt lịch để phát hành hoặc ghi đè kết quả |

Mỗi thao tác quan trọng nên lưu: người hoặc hệ thống thực hiện, vai trò, thời điểm máy chủ, đối tượng bị tác động, trạng thái trước/sau, phiên bản cấu hình, lý do, mã yêu cầu và liên kết đến giao dịch liên quan. Với ngoại lệ như cho phép đặt vượt công suất, nếu cơ sở cho phép thì phải có chính sách riêng, quyền riêng và dấu vết riêng; không bật ngầm như cách xử lý lỗi đặt trùng.

Nhật ký kỹ thuật không nên chứa toàn bộ dữ liệu sức khỏe chỉ để giải thích một lần hết chỗ. Có thể ghi mã tài nguyên và mã xung đột; khi thông báo cho người bệnh, dùng nội dung như “Khung giờ vừa hết chỗ, vui lòng chọn giờ khác”, không lộ tên hay dịch vụ của người khác.

Ví dụ kiểm chứng liên kết kết quả: `KQ-201/v1` đã ban hành cho một dịch vụ đã thực hiện, liên kết `CD-201` và `LK-201`. Tiếp nhận sửa giờ hẹn không được làm thay đổi `KQ-201/v1`. Nếu người được cấp quyền sửa một thông tin hành chính trên kết quả theo quy trình, hệ thống tạo `v2` tham chiếu `v1`, lưu giá trị trước/sau, lý do, người sửa, người duyệt nếu có và thời điểm ban hành; không xóa bản đã phát hành. Quyền xem lịch không được tự mở quyền xem cả hai phiên bản kết quả. Ví dụ này chỉ kiểm tra luồng và dấu vết, không bàn nội dung chẩn đoán hay điều trị.

## 11. Chuyển quy tắc thành yêu cầu có thể nghiệm thu

Các tình huống dưới đây dùng cấu hình giả lập ở mục 7, trừ khi ghi khác. Mỗi ca bắt đầu từ bộ dữ liệu riêng đã nêu, không cộng dồn kết quả giữa các ca.

| Mã | Điều kiện và thao tác | Kết quả quan sát được |
|---|---|---|
| AC-01 | Có `H-101` 09:00; đặt mới 09:30 với nhân sự khác | Từ chối do phòng/thiết bị; không tạo giữ một phần |
| AC-02 | Có `H-101`; đặt 09:45 | Giữ được phòng/thiết bị 09:40–10:25 và một nhân sự 09:45–10:15 |
| AC-03 | Lịch trống; chọn 08:00 | Không được giữ vì phần trước giờ mở |
| AC-04 | Hai yêu cầu đồng thời cho cùng bộ tài nguyên 09:45 | Tối đa một thành công; yêu cầu thua không có bản giữ mồ côi |
| AC-05 | Gửi lại yêu cầu giữ đã thành công với cùng khóa và nội dung | Trả cùng kết quả, không tăng lượng chiếm dụng |
| AC-06 | Bản giữ hết hạn đúng 08:05:00; xác nhận cùng thời điểm | Không xác nhận bằng quyền giữ hết hạn; không giành chỗ đã cấp lại |
| AC-07 | Bản giữ đã thành `COMMITTED` trước hạn | Không bị tiến trình dọn giữ tạm giải phóng nhầm |
| AC-08 | Hủy hẹn đã thu tiền, hoàn tiền còn chờ | Chỗ được giải phóng theo hiệu lực hủy; khoản hoàn có trạng thái riêng |
| AC-09 | Gộp hai hồ sơ trùng có hẹn chồng giờ | Giữ đủ lịch sử, phát hiện xung đột người bệnh; không nhân đôi hoặc xóa bản giữ |
| AC-10 | Đổi hẹn nhưng giữ chỗ mới thất bại | Hẹn và bản giữ cũ còn nguyên; không thông báo đổi thành công |
| AC-11 | Đóng bảo trì thiết bị tại khoảng có hẹn đã xác nhận | Phát hiện hẹn bị ảnh hưởng, chuyển điều phối; không âm thầm xóa hẹn |
| AC-12 | Phát hành thời lượng mới cho dịch vụ | Hẹn cũ giữ phiên bản đã chốt; hẹn mới áp dụng đúng phiên bản hiệu lực |
| AC-13 | Người bệnh xem một giờ đã kín | Không thấy danh tính hoặc hồ sơ của người đang chiếm chỗ |
| AC-14 | Sửa kết quả của dịch vụ đã thực hiện bằng màn hình đặt lịch | Không cho phép; hướng tới luồng có quyền và lưu vết riêng |

Với kiểm thử công suất nhiều đơn vị, bổ sung ca của mục 8 để phân biệt “tổng số bản ghi giao nhau” và “tổng đơn vị đồng thời”. Với đổi lịch nhiều hệ thống, bổ sung điểm lỗi sau từng lần giữ hoặc giải phóng để chứng minh cơ chế phục hồi không tạo mất chỗ hoặc chỗ bị khóa vô hạn.

Yêu cầu tốt phải chỉ ra cả phản hồi trên màn hình và trạng thái dữ liệu. Thông báo “thất bại” là chưa đủ nếu một thiết bị vẫn bị giữ. Thông báo “thành công” cũng chưa đủ nếu thiếu một tài nguyên bắt buộc.

## 12. Câu hỏi chốt với đơn vị vận hành

Trước khi phát hành cấu hình đặt lịch, BA nên có câu trả lời được người phụ trách xác nhận cho các câu hỏi sau:

1. Mã dịch vụ nào mở tự đặt, mã nào chỉ nhân viên được xếp? Việc có chỉ định là điều kiện của bước nào?
2. Bộ tài nguyên tối thiểu là gì? Cần chọn đích danh hay được giữ theo nhóm, và khi nào phải gán cụ thể?
3. Khoảng giữ của từng tài nguyên và khoảng có mặt của người bệnh bắt đầu/kết thúc ở đâu?
4. Lịch mở, thời gian nghỉ, bảo trì và công suất từng ca do ai quản lý? Ai xử lý hẹn bị ảnh hưởng khi thay đổi?
5. Giữ tạm hết hạn khi nào? Xác nhận, thanh toán đến muộn và yêu cầu gửi lặp được xử lý thế nào?
6. Các kênh có cùng nguồn công suất hay có hạn ngạch riêng? Nếu có hạn ngạch, chuyển chỗ giữa kênh có quy tắc nào để không đếm trùng?
7. Đổi/hủy có giữ nguyên chỉ định không? Ai chịu từng phần viện phí, và điều gì chứng minh khoản tiền đã thu khác với quyền lợi mới dự kiến?
8. Gộp hồ sơ trùng có kích hoạt rà soát lịch đang hiệu lực không? Ai giải quyết xung đột sau gộp?
9. Quyền ngoại lệ và dữ liệu được xem của từng vai trò là gì? Nhật ký nào giúp truy lại quyết định nhưng không lộ thông tin quá mức?

Đầu ra phân tích cần gồm cấu hình dịch vụ theo địa điểm/phiên bản, nhu cầu tài nguyên có khoảng giữ, vòng đời giữ chỗ, quy tắc cạnh tranh và bộ ca nghiệm thu. Khi những thành phần này rõ ràng, lời hứa “đã đặt lịch” mới tương ứng với một tổ hợp nguồn lực có thể phục vụ, thay vì chỉ là một dòng tên người bệnh trên lịch.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có mã giá là bật tự đặt cho mọi cơ sở | Bỏ qua địa điểm, tài nguyên và quyền kênh; nhận hẹn không thể phục vụ | Sai: `active = bookable`. Đúng: chỉ phát hành cấu hình cung cấp có thời lượng, nhu cầu tài nguyên, lịch mở và quyền đặt đủ điều kiện |
| Chỉ kiểm tra 30 phút dịch vụ, bỏ đệm | Dịch vụ 09:30 tưởng hợp lệ nhưng phòng còn bị giữ đến 09:40 | Tính riêng từng khoảng giữ; so [09:25, 10:10) với khoảng phòng cũ, không chỉ so giờ bắt đầu |
| Cộng mọi bản ghi giao nhau với yêu cầu mới | Đếm cả các hẹn không đồng thời, từ chối sai khi công suất lớn hơn 1 | Chia theo mốc đầu/cuối và mốc thay công suất; ở mục 8, `Q-01` và `Q-02` không cùng chiếm chỗ tại một thời điểm |
| Hai quầy đọc trống rồi lần lượt ghi mà không kiểm tra lại | Kết quả tìm kiếm bị dùng như cam kết; phòng công suất 1 nhận hai hẹn | Kiểm tra và ghi toàn bộ tổ hợp trong điểm phân xử cạnh tranh; yêu cầu thua không còn giữ một phần |
| Xác nhận bản giữ hết hạn hoặc dọn nhầm bản đã xác nhận | Gộp vòng đời giữ tạm với giữ đã cam kết; chỗ bị chiếm hai lần hoặc mất vô cớ | Áp dụng `now < expires_at` cho `HELD`; `COMMITTED` không bị hết hạn theo hạn giữ tạm cũ; thử lại phải có cấp phát mới |
| Đổi lịch bằng cách xóa chỗ cũ trước | Nếu chỗ mới hết thì mất cả lịch cũ lẫn lịch mới | Giữ tổ hợp mới trước; chuyển liên kết và giải phóng cũ nhất quán; thất bại phải giữ hẹn cũ |
| Hủy hẹn đồng nghĩa hoàn toàn bộ cho người bệnh | Lẫn bản giữ với khoản thu và quyền lợi dự kiến; hoàn nhầm bên đã trả | Giải phóng theo hiệu lực hủy, tạo hồ sơ hoàn riêng tham chiếu từng khoản thu thực tế và đúng bên nhận; dự kiến bảo hiểm chưa thu không là tiền hoàn |
| Gộp hồ sơ hoặc sửa kết quả bằng cách ghi đè liên kết cũ | Mất khả năng phát hiện hẹn trùng và giải thích lịch sử | Giữ mã nguồn/đích sau gộp, rà soát hẹn theo danh tính hợp nhất; kết quả điều chỉnh có phiên bản và quyền riêng, không sửa từ màn hình lịch |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ liệu giả lập **độc lập**, không cộng dồn với sản phẩm mẫu hay với bài khác. Mọi giờ cùng ngày 12/04/2027, múi giờ Asia/Ho_Chi_Minh; không có nghỉ, bảo trì hoặc hẹn khác ngoài dữ kiện đề bài.

### Bài 1. Tính khoảng giữ tại cuối ca

`DV-C` kéo dài 30 phút, chọn giờ trên lưới 15 phút. Phòng `P-C` và thiết bị `TB-C` có công suất 1, mở 08:00–12:00, giữ 5 phút trước và 10 phút sau. Nhân sự `NV-C` và người bệnh cần đúng 30 phút dịch vụ, đều rảnh; không có điều kiện thu trước. Hai phương án 11:15 và 11:30 là hai lần thử độc lập trên lịch trống.

**Đầu ra:** Lập bảng đủ khoảng người bệnh, nhân sự, phòng và thiết bị cho từng phương án; quyết định nhận/từ chối và giải thích bằng một điều kiện cụ thể, không chỉ nói “ngoài giờ”.

### Bài 2. Kiểm tra công suất thay đổi giữa khoảng giữ

`DV-Q2` cần 1 đơn vị của `QUAY-B`, không có phần đệm hay tài nguyên giới hạn khác. Quầy mở 10:00–11:00, công suất 2. Đã xác nhận `B-01` [10:00, 10:20) và `B-02` [10:20, 10:40), mỗi hẹn dùng 1 đơn vị. Người bệnh mới không có hẹn khác, muốn `B-03` [10:10, 10:30).

**Đầu ra:** (a) Chia đoạn, tính công suất sau khi thêm `B-03` và quyết định có thể nhận không. (b) Xét lại cùng bộ dữ liệu nhưng đã biết công suất chỉ còn 1 từ 10:25: có được xác nhận `B-03` không, xung đột xảy ra ở đoạn nào? Không coi phần giảm công suất là một hẹn mới.

### Bài 3. Phân xử cạnh tranh, gửi lặp và hết hạn

`DV-T` cần đúng một phòng `P-T`, công suất 1, giữ [09:40, 10:25); các điều kiện khác đều hợp lệ và cùng nguồn công suất. Lịch ban đầu trống. Hai yêu cầu X và Y của hai người bệnh khác nhau đến lúc 08:00:00. Giả sử X thắng, có bản giữ `G-X` hết hạn 08:05:00; Y nhận hết chỗ. X gửi lại cùng khóa/nội dung lúc 08:01:00; X xác nhận đúng 08:05:00. Y gửi yêu cầu mới với khóa mới lúc 08:05:01, được kiểm tra sau yêu cầu xác nhận của X; giữ tạm luôn dài 5 phút. Tiến trình dọn bản hết hạn chạy lúc 08:06:00.

**Đầu ra:** Viết bảng kết quả từng sự kiện, số đơn vị công suất đang giữ và hạn của bản giữ mới nếu có. Nêu hai điều kiện nghiệm thu để tiến trình dọn không giải phóng nhầm quyền giữ của Y.

### Bài 4. Thiết kế xử lý ngoại lệ xuyên đối tượng

Hai hồ sơ `NB-A` và `NB-B` được người có quyền xác minh là cùng một người. `H-A` của `NB-A` và `H-B` của `NB-B` đều đã xác nhận 09:45–10:15; mỗi hẹn có bộ phòng/thiết bị/nhân sự riêng, nên không xung đột tài nguyên. Chỉ khi gộp danh tính mới phát hiện chồng thời gian người bệnh. Lúc 08:30, người có quyền chọn hủy `H-A` trước thực hiện và giữ `H-B`; không tự hủy chỉ định `CD-A`. Giá `H-A` là 600.000 đồng, **đã thu thực tế** 200.000 đồng từ người bệnh và 400.000 đồng từ đơn vị bảo lãnh; chính sách giả lập cho hoàn toàn bộ về đúng bên đã trả, hoàn tiền cần thu ngân xử lý riêng. Về sau, `H-B` đã thực hiện, có `CD-B`, `LK-B` và `KQ-B/v1` đã ban hành; tiếp nhận yêu cầu sửa thông tin hành chính trên kết quả, không sửa nội dung chuyên môn.

**Đầu ra:** Lập chuỗi tối thiểu 6 sự kiện gồm gộp, phát hiện xung đột, hủy/giải phóng, phân bổ hoàn, chặn sửa sai quyền và điều chỉnh kết quả đúng luồng. Mỗi sự kiện có đối tượng, trạng thái hoặc liên kết cần giữ, vai trò và dấu vết. Chỉ rõ số tiền phải hoàn cho mỗi bên, phần còn chờ và vì sao không tạo giữ chỗ mới khi gộp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Phương án | Người bệnh và `NV-C` | `P-C` và `TB-C` | Kết luận |
|---|---|---|---|
| 11:15 | [11:15, 11:45) | [11:10, 11:55) | Nhận: cả khoảng dịch vụ và khoảng giữ nằm trong giờ mở, không có xung đột |
| 11:30 | [11:30, 12:00) | [11:25, 12:10) | Từ chối: 10 phút giữ sau dịch vụ vượt giờ đóng 12:00 của phòng/thiết bị |

Phần dịch vụ kết thúc đúng giờ đóng chưa đủ điều kiện, vì công suất phải bao phủ cả phần đệm của từng tài nguyên.

**Bài 2.** Nếu nhận `B-03`, tổng đồng thời là: [10:00, 10:10) = 1; [10:10, 10:20) = 2; [10:20, 10:30) = 2; [10:30, 10:40) = 1; sau đó bằng 0. Phương án (a) hợp lệ với công suất 2. Ở (b), phải chèn thêm mốc 10:25; đoạn [10:25, 10:30) có `B-02` và `B-03`, tổng 2 lớn hơn công suất 1, nên không xác nhận `B-03`. Không cộng `B-01` và `B-02` thành hai đơn vị đồng thời trên toàn bộ yêu cầu mới.

**Bài 3.**

| Sự kiện | Kết quả | Đơn vị đang giữ cho khoảng phục vụ |
|---|---|---|
| X thắng 08:00:00, Y thua | `G-X = HELD`, hạn 08:05:00; Y không có giữ một phần | 1 |
| X gửi lặp 08:01:00 | Trả lại đúng `G-X` và hạn 08:05:00, không gia hạn | 1 |
| X xác nhận 08:05:00 | Từ chối vì đúng hạn; `G-X` không còn quyền giữ dù nhãn có thể chưa được dọn | 0 |
| Y gửi yêu cầu mới 08:05:01 | Cấp `G-Y = HELD`, hạn 08:10:01, liên kết hẹn của Y | 1 |
| Dọn lúc 08:06:00 | Ghi nhận `G-X = EXPIRED`; không thay đổi `G-Y` | 1 |

Hai điều kiện nghiệm thu: (1) Dọn dựa trên mã và trạng thái/hạn của **đúng bản giữ**, không đặt cả phòng thành “trống” chỉ vì tìm thấy `G-X` hết hạn. (2) Sau dọn, `G-Y` vẫn liên kết hẹn của Y và chiếm 1 đơn vị; yêu cầu khác giao nhau vẫn bị từ chối. Phép tính khả dụng phải loại `G-X` ngay từ hạn chót, không chờ tiến trình dọn.

**Bài 4.** Một chuỗi xử lý đạt yêu cầu:

| Sự kiện | Đầu ra và dấu vết cần có |
|---|---|
| 1. Gộp theo xác minh | Người quản lý hồ sơ gộp `NB-B` vào `NB-A`; giữ liên kết mã cũ, lý do, bằng chứng xác minh theo quyền và người thực hiện; không nhân đôi bản giữ |
| 2. Rà soát lịch | Hệ thống phát hiện `H-A/H-B` chồng [09:45, 10:15) theo danh tính hợp nhất; điều phối nhận ca, không tự xóa một hẹn |
| 3. Hủy có thẩm quyền lúc 08:30 | `H-A` sang hủy, giải phóng đúng bộ tài nguyên của `H-A`; `H-B` và bộ giữ của nó giữ nguyên. `CD-A` vẫn giữ trạng thái hiện có/chờ quyết định riêng, không bị hủy ngầm |
| 4. Phân bổ hoàn tiền | Thu ngân tạo hồ sơ hoàn 200.000 đồng cho người bệnh và 400.000 đồng cho đơn vị bảo lãnh, tham chiếu hai khoản thu; ghi chờ xử lý cho đến khi có chứng từ hoàn/đối soát, không báo đã hoàn chỉ vì hẹn đã hủy |
| 5. Chặn sửa sai quyền | Khi `KQ-B/v1` đã ban hành, yêu cầu sửa từ màn hình lịch bởi tiếp nhận bị từ chối; ghi người yêu cầu, thời điểm và mã đối tượng, không lộ thêm nội dung ngoài quyền |
| 6. Điều chỉnh đúng luồng | Người được phân quyền kết quả xử lý thông tin hành chính qua quy trình phê duyệt; tạo `KQ-B/v2` liên kết `v1`, `CD-B`, `LK-B`; lưu trước/sau, lý do, người sửa/duyệt và thời điểm; giữ được lịch sử bản ban hành cũ |

Giữ lại liên kết của cả hai hẹn giúp giải thích xung đột sau gộp. Việc gộp chỉ đổi liên kết danh tính, không phát sinh nhu cầu sử dụng tài nguyên mới. Phần bảo lãnh ở đề là tiền thực thu nên có hồ sơ hoàn; nếu mới là quyền lợi dự kiến thì chỉ điều chỉnh dự kiến/công nợ, không tạo tiền hoàn cho phần chưa thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dịch vụ có thể chỉ định nhưng chưa được mở cho người bệnh tự đặt?
2. Lịch hẹn đã xác nhận khác lượt tiếp nhận và kết quả đã ban hành ở điểm nào?
3. Bước chọn giờ 15 phút có buộc thời lượng dịch vụ hoặc khoảng giữ phòng là 15 phút không?
4. Vì sao đổi từ giữ theo nhóm sang gán người cụ thể có thể làm tăng công suất giả nếu thiết kế sai?
5. Điều gì xảy ra nếu chỉ thay thời lượng trong danh mục rồi áp lại ngay cho mọi hẹn cũ?
6. Khi thanh toán đến sau khi chỗ hết hạn, vì sao không được tự khôi phục quyền giữ cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chỉ định là yêu cầu thực hiện, không phải cam kết giờ. Cơ sở có thể chưa đủ cấu hình tài nguyên, lịch mở hoặc chỉ cho nhân viên điều phối nên chưa bật kênh tự đặt.
2. Hẹn ghi kế hoạch thời gian và tài nguyên; lượt tiếp nhận ghi nhận người bệnh được tiếp nhận thực tế; kết quả là đầu ra có trạng thái duyệt và phiên bản. Xác nhận hẹn không chứng minh hai bước sau đã xảy ra.
3. Không. Lưới chỉ giới hạn giờ bắt đầu được chọn; thời lượng dịch vụ và đệm tài nguyên được cấu hình riêng. Ví dụ 30 phút dịch vụ với đệm 5/10 phút chiếm phòng 45 phút.
4. Nếu giữ cả đơn vị nhóm lẫn đơn vị cá nhân như hai quyền độc lập, cùng một người bị tính hai lần. Phân công cụ thể phải chuyển đúng quyền giữ đã có, đồng thời xét các phân công khác của người đó.
5. Các khoảng giữ cũ có thể dài ra, vượt giờ mở hoặc chồng hẹn đã cam kết. Cần lưu phiên bản đã chốt cho hẹn cũ và đánh giá/điều phối tác động riêng thay vì cập nhật ngầm.
6. Tiền đến muộn không tạo công suất; tài nguyên có thể đã được cấp cho người khác. Phải kiểm tra cấp phát mới, hoặc chuyển hoàn/đối soát theo quyền và thông báo chưa xác nhận được hẹn.

</details>

## Checklist nghiệm thu

- [ ] Tách được hiệu lực dịch vụ, quyền chỉ định, quyền đặt theo kênh và điều kiện thanh toán cho từng địa điểm.
- [ ] Một cấu hình phát hành có phiên bản, múi giờ, lịch mở, thời lượng, bước giờ và đủ mọi tài nguyên bắt buộc.
- [ ] Tính đúng phần giữ trước/sau từng tài nguyên; có ca nối biên `[a, b)` và ca vượt giờ mở.
- [ ] Kiểm tra tổng đơn vị đồng thời trên từng đoạn, gồm cả mốc thay công suất và tránh đếm trùng tài nguyên nhóm/cá nhân.
- [ ] Hai yêu cầu cạnh tranh không cùng chiếm tài nguyên công suất 1; yêu cầu thất bại không để lại giữ một phần.
- [ ] Gửi lại cùng khóa/nội dung trả đúng kết quả, không tạo thêm giữ chỗ hoặc kéo dài hạn; cùng khóa khác nội dung bị chặn.
- [ ] Xác nhận đúng hạn chót bị từ chối; bản đã `COMMITTED` không bị dọn như giữ tạm hết hạn.
- [ ] Đổi lịch thất bại giữ nguyên hẹn cũ; đóng lịch/bảo trì phát hiện hẹn bị ảnh hưởng và chuyển điều phối có dấu vết.
- [ ] Gộp hồ sơ giữ liên kết mã cũ, rà soát trùng người bệnh và không tạo/xóa bản giữ ngoài quyết định được duyệt.
- [ ] Hủy dịch vụ đã thu tiền tách giải phóng, quyết định chỉ định và hồ sơ hoàn; số hoàn khớp từng khoản thực thu và đúng bên trả.
- [ ] Quyền xem lịch không làm lộ hồ sơ/kết quả; điều chỉnh kết quả tạo phiên bản có trước/sau, lý do và người chịu trách nhiệm.
- [ ] Các ca nghiệm thu đối chiếu cả thông báo và trạng thái dữ liệu; chỉ định, hẹn, lượt tiếp nhận, bản giữ, kết quả và giao dịch tiền truy vết được nhưng không bị đồng nhất.

## Tài liệu tham khảo

Các nguồn sau được cố định ở **HL7 FHIR R4, phiên bản 4.0.1** để tra cứu khái niệm và dữ liệu trao đổi, không khẳng định đây là phiên bản mới nhất hoặc yêu cầu bắt buộc của mọi cơ sở. Quy tắc giữ 5 phút, công suất, phần đệm, quyền đổi/hủy và hoàn tiền trong bài là cấu hình vận hành giả lập cần cơ sở phê duyệt, không phải quy tắc được FHIR ấn định.

1. [HL7 FHIR R4 — HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html): Tra cứu dịch vụ do tổ chức cung cấp tại địa điểm, quan hệ với `Schedule`, `Appointment` và yêu cầu dịch vụ; phân biệt danh mục với quyết định chấp nhận đặt lịch.
2. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): Tra cứu lịch khả dụng cho dịch vụ/tài nguyên, kiểm tra nhiều lịch khi cần nhiều nguồn lực và tách dữ liệu khả dụng khỏi thông tin hẹn để giới hạn truy cập.
3. [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): Tra cứu khoảng thời gian khả dụng/bận, trường hợp nhiều chỗ và giới hạn của mô hình ô lịch; không mặc định một ô tương đương một cam kết tài nguyên hoàn chỉnh.
4. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra cứu sự kiện đặt hẹn, bên tham gia và quan hệ với lượt thực tế; lưu ý việc nhìn thấy giờ còn trống không bảo đảm yêu cầu đặt sẽ được chấp nhận.
