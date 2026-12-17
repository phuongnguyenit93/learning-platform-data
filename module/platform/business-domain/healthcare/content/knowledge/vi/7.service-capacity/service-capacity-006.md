# Giữ chỗ tạm thời và giải phóng khi hết hạn xác nhận

> **Trọng tâm bài học:** Thiết kế quyền giữ một phần năng lực có thời hạn và kiểm chứng việc chuyển quyền đó thành đúng một lịch hẹn trên nhiều kênh. **Nguyên tắc cốt lõi:** Quyền xác nhận chấm dứt ngay tại mốc hết hạn theo nguồn thời gian có thẩm quyền; tác vụ nền chạy muộn hoặc tiền về muộn không được hồi sinh giữ chỗ hay giải phóng suất của một lịch hợp lệ.

## Mục tiêu học tập

- Phân biệt giữ chỗ, lịch hẹn, lượt khám và giao dịch tài chính bằng trạng thái, liên kết và bằng chứng riêng của từng đối tượng.
- Tính đúng `H`, `B`, `A` qua các mốc tạo, xác nhận, nhả và hết hạn, kể cả khi nhãn trạng thái cập nhật muộn.
- Đặc tả điều kiện xác nhận trước hạn, từ chối đúng hạn và xử lý các yêu cầu cạnh tranh mà không cấp trùng năng lực.
- Thiết kế quyết định một lần cho yêu cầu gửi lại, sự kiện hết hạn lặp và phản hồi xác nhận bị mất.
- Đối chiếu tiền đến sau hạn với lịch và năng lực, tách khoản chưa phân bổ, hoàn tiền cùng phần trách nhiệm dự kiến của từng bên.
- Viết tiêu chí nghiệm thu và quy trình xử lý sai lệch có chủ sở hữu, quyền truy cập và nhật ký kiểm chứng được.

## 1. Vì sao giữ chỗ phải là một đối tượng nghiệp vụ riêng?

Khi người bệnh chọn một giờ hẹn nhưng còn đang kiểm tra thông tin hoặc thực hiện bước xác nhận, hệ thống cần quyết định có dành phần năng lực đó cho họ hay không. Nếu chỉ hiển thị giờ trống mà không giữ chỗ, hai kênh có thể cùng bán một phần năng lực. Nếu giữ chỗ vô thời hạn, lịch nhìn như đã kín dù không có lịch hẹn nào được xác nhận.

**Giữ chỗ tạm thời** là quyền dành trước một lượng năng lực xác định, cho một yêu cầu và trong một khoảng thời gian hữu hạn. Nó chưa phải lời cam kết cung cấp dịch vụ đã hoàn tất. Hết thời hạn, quyền xác nhận bằng giữ chỗ đó chấm dứt; phần năng lực được trả lại nếu chưa chuyển thành lịch hẹn hợp lệ.

Bài học này xem xét quy trình vận hành từ chọn khung giờ, tạo giữ chỗ, xác nhận, hết hạn đến đối soát. Các quy tắc và số liệu dưới đây đều là **giả lập để thiết kế và kiểm thử nghiệp vụ**, không phải chuẩn áp dụng cho mọi cơ sở y tế. Bài không hướng dẫn chẩn đoán, điều trị hoặc quyết định ưu tiên chuyên môn.

### Phân biệt các đối tượng liên quan

| Đối tượng | Ý nghĩa trong phạm vi bài | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Định danh người sẽ sử dụng dịch vụ; có thể đang được xác minh | Người đặt hộ, giao dịch thanh toán hoặc giữ chỗ |
| Giữ chỗ | Quyền tạm dùng năng lực cho một yêu cầu cụ thể, có thời hạn | Lịch hẹn đã xác nhận |
| Lịch hẹn | Cam kết về người sử dụng, dịch vụ, cơ sở và thời gian theo chính sách đã chốt | Lượt khám thực tế đã diễn ra |
| Lượt khám | Đối tượng vận hành phát sinh khi người bệnh được tiếp nhận theo quy trình của cơ sở | Mỗi lần mở màn hình đặt lịch |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ được lập bởi vai trò được phép trong quy trình chuyên môn | Dịch vụ đang được người đặt chọn để giữ giờ |
| Kết quả | Bản ghi đầu ra gắn với dịch vụ đã thực hiện | Trạng thái xác nhận lịch hoặc biên nhận thu tiền |
| Giao dịch tài chính | Bằng chứng thu, hoàn, điều chỉnh hoặc phân bổ tiền | Bằng chứng chắc chắn rằng năng lực vẫn còn |

Một người đặt hộ có thể giữ chỗ cho người thân. Do đó cần lưu người thao tác và người dự kiến sử dụng riêng. Nếu cơ sở cho phép giữ chỗ trước khi xác minh hồ sơ, khi xác nhận phải đáp ứng mức định danh đã thống nhất. Không tự tạo lượt khám, chỉ định hay kết quả chỉ vì một giữ chỗ tồn tại hoặc một khoản tiền đã về.

## 2. Phần năng lực nào được giữ?

Giữ chỗ không chỉ là khóa một ô giờ trên giao diện. Nó phải trừ đúng phần năng lực mà một lịch hẹn sau này sẽ sử dụng.

BA cần làm rõ với bộ phận vận hành:

- Đơn vị quản lý năng lực là gì: suất hẹn, nhóm nguồn lực đủ điều kiện phục vụ, phòng, thiết bị hay một tổ hợp?
- Một lịch cần bao nhiêu đơn vị và chiếm những khoảng thời gian nào, gồm cả thời gian chuẩn bị hoặc chuyển tiếp nếu có trong cấu hình vận hành?
- Năng lực có dùng chung giữa website, tổng đài, quầy tiếp nhận và đối tác hay chia hạn mức riêng? Tổng các hạn mức phải khớp với phần năng lực được phép mở bán.
- Năng lực dành cho lịch đặt trước có tách khỏi phần phục vụ khác không? Nhân viên không được tự lấy phần đã được bảo vệ cho mục đích khác để xử lý lỗi đặt lịch.
- Khi nhân sự nghỉ hoặc phòng ngừng hoạt động, ai quyết định phần năng lực có thể tiếp tục cam kết?

### Bộ dữ liệu xuyên suốt

Cơ sở giả lập **CS-A** mở khung **S-A-0900**, ngày **12/08/2026**, từ **09:00 đến 09:20**, múi giờ **Asia/Ho_Chi_Minh**. Đây chỉ là khung vận hành đặt lịch giả lập, không hàm ý thời lượng phù hợp cho một hoạt động chuyên môn.

Khung này có **2 đơn vị năng lực được phép đặt**, dựa trên hai bộ nguồn lực độc lập đã được cơ sở kiểm tra là sẵn sàng. Mỗi lịch hẹn trong ví dụ dùng 1 đơn vị. Không cho phép đặt vượt năng lực. Các tài khoản, mã người bệnh, giữ chỗ và khoản tiền đều là dữ liệu hư cấu.

| Tham số giả lập | Giá trị | Cách hiểu |
|---|---|---|
| Sức chứa được phép đặt của S-A-0900 | 2 suất | Đã loại phần bị đóng hoặc dành riêng |
| Lượng dùng cho mỗi lịch hẹn | 1 suất | Không đồng nghĩa với số người thao tác trên ứng dụng |
| Thời hạn một giữ chỗ | 5 phút | Tính từ lúc tạo thành công, không tính từ lúc mở trang |
| Điều kiện còn hiệu lực | Thời điểm quyết định nhỏ hơn `expires_at` | Đúng thời điểm hết hạn cũng không còn hiệu lực |
| Gia hạn | Không hỗ trợ trong bài | Muốn đặt lại phải kiểm tra năng lực mới |
| Điểm khóa nhận xác nhận | 08:55 cùng ngày | Là tham số giả lập, không phải quy tắc lâm sàng |
| Thu tiền trước | Có thể có hoặc không theo loại yêu cầu | Không mặc định giữ chỗ nào cũng phải trả tiền |

Thời điểm hết hạn thực tế là mốc sớm hơn giữa thời điểm tạo cộng 5 phút và điểm khóa nhận xác nhận. Nếu tạo lúc 08:53, giữ chỗ chỉ có thể đến 08:55. Nếu đã tới 08:55 thì không tạo giữ chỗ mới cho khung này.

### Công thức kiểm soát

Tại thời điểm quyết định nghiệp vụ `t`:

```text
H(t) = tổng đơn vị của giữ chỗ đang hoạt động và t < expires_at
B(t) = tổng đơn vị đã được lịch hẹn giữ hợp lệ
A(t) = C(t) - H(t) - B(t)

C(t): sức chứa được phép đặt tại thời điểm t
A(t): phần năng lực còn có thể cấp
```

Trong vận hành bình thường phải có `H(t) + B(t) <= C(t)` và không tạo giữ chỗ lớn hơn `A(t)`. Không tính một giữ chỗ đã chuyển thành lịch hẹn vào cả `H` và `B`. Một giữ chỗ hết hạn nhưng chưa được tiến trình nền cập nhật nhãn cũng không được tính là giữ chỗ còn hiệu lực.

Nếu giảm `C` khiến các cam kết hiện hữu vượt năng lực, hệ thống đang có **thiếu hụt cần xử lý**, không phải được phép xóa lịch hoặc sửa số để công thức trông hợp lệ. Khóa cấp mới, tạo ngoại lệ và chuyển người có thẩm quyền xử lý các cam kết bị ảnh hưởng.

Với lịch cần nhiều nguồn lực, điều kiện phải đúng cho **từng nguồn lực và từng đoạn thời gian giao nhau**. Tổng còn 2 phòng không chứng minh rằng một nhân sự cụ thể còn trống. Phải giữ đủ toàn bộ tổ hợp cần thiết trong cùng một quyết định hoặc không giữ phần nào. Không để người đặt tưởng đã có đủ dịch vụ trong khi mới giữ được phòng nhưng thiếu nguồn lực còn lại.

## 3. Hợp đồng nghiệp vụ của một giữ chỗ

Để các bên thống nhất cách hành xử khi xảy ra lỗi, đặc tả cần mô tả rõ dữ liệu tối thiểu chứ không chỉ có nút “Giữ chỗ”.

| Nhóm thông tin | Nội dung cần có | Mục đích |
|---|---|---|
| Nhận diện | Mã giữ chỗ, mã yêu cầu nghiệp vụ, kênh tạo | Phân biệt yêu cầu mới với lần gửi lại |
| Chủ thể | Người thao tác, người dự kiến sử dụng, quan hệ đặt hộ nếu cần | Không gắn nhầm lịch cho người trả tiền |
| Phạm vi | Cơ sở, loại dịch vụ, khung giờ, phiên bản cấu hình năng lực | Tránh xác nhận sang dịch vụ hoặc địa điểm khác |
| Phân bổ | Các nguồn lực hoặc hạn mức, lượng năng lực sử dụng | Tính đúng tồn khả dụng và phát hiện xung đột |
| Thời gian | Thời điểm tạo, thời điểm hết hạn, múi giờ hiển thị | Một mốc quyết định thống nhất giữa các kênh |
| Trạng thái | Hoạt động, đã chuyển thành lịch, hết hạn, đã nhả, bị thu hồi | Kiểm soát chuyển trạng thái |
| Liên kết kết quả | Mã lịch hẹn được tạo, nếu có | Tra cứu khi người dùng không nhận được phản hồi |
| Tài chính | Mã yêu cầu thu hoặc giao dịch liên quan, nếu có | Đối chiếu mà không lẫn với quyền giữ năng lực |
| Lưu vết | Người/hệ thống thực hiện, lý do, thời điểm, mã đối chiếu | Giải thích quyết định và xử lý tranh chấp |

Không lưu dữ liệu thẻ hoặc nội dung sức khỏe vào mã yêu cầu hay thông báo lỗi. Chỉ lấy thông tin người bệnh cần cho việc đặt lịch. Trường bắt buộc ở bước giữ có thể ít hơn bước xác nhận, nhưng điều đó phải được quy định rõ.

### Các quy tắc nền tảng cần được duyệt

1. Một mã yêu cầu tạo giữ chỗ chỉ sinh tối đa một giữ chỗ thành công trong phạm vi đã định. Gửi lại cùng mã và cùng nội dung trả về kết quả cũ; cùng mã nhưng đổi khung giờ hoặc người sử dụng phải bị từ chối như yêu cầu không nhất quán.
2. Giữ chỗ thành công phải có mã và mốc hết hạn do hệ thống xác nhận. Một màn hình báo “đang xử lý” không phải bằng chứng đã giữ được suất.
3. Mỗi giữ chỗ chỉ chuyển thành tối đa một lịch hẹn. Các lần xác nhận lại phải trả về lịch đã tạo, không sinh lịch thứ hai.
4. Muốn xác nhận phải vừa còn hiệu lực, vừa đúng chủ thể được phép, vừa đủ dữ liệu và điều kiện theo chính sách của loại lịch.
5. Hết hạn không được hồi sinh. Có nhu cầu tiếp tục thì tạo yêu cầu mới và đánh giá năng lực lại.
6. Lỗi gửi SMS hoặc thư xác nhận không làm mất lịch đã được xác nhận thành công. Trạng thái thông báo phải tách khỏi trạng thái lịch.
7. Nhả năng lực hoặc chuyển sang lịch hẹn là thay đổi một lần. Sự kiện gửi lại không được làm tăng suất trống hay trừ suất thêm một lần.

Giới hạn số giữ chỗ đồng thời theo người, dịch vụ hoặc tài khoản cần được chốt riêng để ngăn chiếm chỗ. Không coi số điện thoại là định danh duy nhất của người bệnh: một số có thể dùng cho cả gia đình. Cũng không được tự động hủy nhu cầu hợp lệ chỉ vì hai người dùng chung một số liên hệ.

## 4. Vòng đời và quyền chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> HoatDong: Cấp đủ năng lực
    HoatDong --> DaChuyen: Xác nhận hợp lệ trước hạn
    HoatDong --> HetHan: Đã tới mốc hết hạn
    HoatDong --> DaNha: Chủ thể được phép bỏ yêu cầu
    HoatDong --> BiThuHoi: Nguồn lực không còn khả dụng
    DaChuyen --> [*]
    HetHan --> [*]
    DaNha --> [*]
    BiThuHoi --> [*]
```

Các trạng thái cuối ở đây là kết thúc **giữ chỗ**, không phải kết thúc lượt khám hoặc kết thúc nghĩa vụ tài chính.

| Chuyển đổi | Điều kiện nghiệp vụ | Kết quả năng lực | Bằng chứng cần lưu |
|---|---|---|---|
| Tạo → Hoạt động | Chưa tới điểm khóa; còn đủ năng lực; yêu cầu hợp lệ | Tăng phần đang giữ | Mã yêu cầu, mốc tạo/hết hạn, phân bổ |
| Hoạt động → Đã chuyển | Còn hiệu lực tại điểm xác nhận cuối cùng; đạt các điều kiện đã công bố | Giảm giữ và tăng lịch đúng cùng lượng | Mã lịch duy nhất, thời điểm quyết định |
| Hoạt động → Hết hạn | Thời điểm quyết định từ mốc hết hạn trở đi | Không còn quyền chiếm năng lực | Mốc hiệu lực, thời điểm ghi nhận thực tế |
| Hoạt động → Đã nhả | Người đặt hoặc nhân viên được phép bỏ yêu cầu | Trả lại lượng đã giữ | Chủ thể, lý do, thời điểm |
| Hoạt động → Bị thu hồi | Quyết định hợp lệ khi nguồn lực thay đổi | Bỏ phần giữ; không tự tạo năng lực vật lý mới | Người duyệt, lý do, phạm vi ảnh hưởng |

Từ “Đã chuyển”, không dùng thao tác nhả giữ chỗ để hủy lịch hẹn. Phải đi theo quy trình hủy lịch, kiểm tra chính sách phí và các đối tượng liên quan. Từ các trạng thái còn lại, yêu cầu xác nhận đến sau phải trả kết quả kết thúc hiện tại, không lặng lẽ tạo lịch mới.

Có thể phát sinh trạng thái xử lý kỹ thuật ngắn trong hệ thống, nhưng BA cần chỉ rõ nó có còn chiếm năng lực không, khi nào kết thúc và ai xử lý nếu bị treo. Không dùng nhãn “đang xác nhận” không có giới hạn để thay thế chính sách hết hạn.

## 5. Luồng đặt lịch từ góc nhìn vận hành

### 5.1. Tra cứu và cấp giữ chỗ

1. Người đặt xem năng lực theo cơ sở, dịch vụ và thời gian. Kết quả tra cứu chỉ phản ánh tình trạng lúc được trả về.
2. Khi người đặt chọn tiếp tục, kênh gửi yêu cầu tạo giữ chỗ với mã yêu cầu nghiệp vụ ổn định cho lần thao tác đó.
3. Hệ thống kiểm tra điều kiện, tính lại năng lực tại nguồn có thẩm quyền và cấp toàn bộ phần cần thiết nếu đủ.
4. Nếu thành công, trả mã giữ chỗ, mốc hết hạn và các bước còn thiếu. Nếu không đủ, trả lý do rõ ràng và lựa chọn khác, không tự đổi lịch sang giờ khác.
5. Màn hình bắt đầu đếm ngược dựa trên mốc được trả về. Tải lại trang hoặc đổi thiết bị không kéo dài thời hạn.

Kiểm tra sức chứa và cấp giữ chỗ phải là một quyết định không thể bị yêu cầu khác chen vào làm mất hiệu lực. Đây là yêu cầu nghiệp vụ chống bán trùng; lựa chọn cơ chế triển khai thuộc thiết kế hệ thống. Chỉ “kiểm tra trước rồi ghi sau” mà không có bảo đảm chống xung đột thì không đủ.

### 5.2. Hoàn thành điều kiện và xác nhận

Người đặt hoàn thiện định danh, thông tin liên hệ, đồng ý cần thiết và điều kiện tài chính nếu loại lịch yêu cầu. Tới bước xác nhận cuối cùng, hệ thống phải kiểm tra lại quyền, thời hạn và trạng thái giữ chỗ.

Nếu hợp lệ, hệ thống chuyển giữ chỗ thành đúng một lịch hẹn và chuyển phần năng lực tương ứng từ “đang giữ” sang “đã hẹn” như một thay đổi thống nhất. Không được nhả giữ trước rồi đợi tạo lịch, vì kênh khác có thể lấy mất suất ở giữa. Không được tạo lịch nhưng quên đóng giữ chỗ, vì sẽ đếm đôi năng lực.

Thời điểm bấm nút trên điện thoại không phải mốc quyết định. Nếu người đặt bấm lúc 08:04:59 nhưng yêu cầu chỉ được chấp nhận cuối cùng lúc 08:05:00, phải áp dụng quy tắc hết hạn đã công bố. Nếu cơ sở muốn có thời gian dung sai thì phải thiết kế thành chính sách rõ ràng, không để từng kênh tự cộng thêm.

### 5.3. Kết thúc mà không xác nhận

- Người đặt chủ động bỏ: nhả giữ chỗ sau khi kiểm tra quyền sở hữu và trạng thái.
- Người đặt đóng trình duyệt hoặc mất mạng: không thể dựa vào sự kiện đóng trang; giữ chỗ vẫn theo hạn đã cấp.
- Hết hạn: dừng nhận xác nhận, loại phần giữ khỏi năng lực bị chiếm và ghi nhận kết thúc.
- Nguồn lực bị đóng: thu hồi theo quyền được giao, giải thích cho người đặt và chuyển xử lý riêng khoản tiền nếu có.

Không gửi thông báo kiểu “bạn đã có lịch” ở bước mới giữ chỗ. Khi không chắc thao tác đã thành công hay chưa, hướng người đặt tra cứu trạng thái bằng mã yêu cầu hoặc mã giữ chỗ trước khi yêu cầu đặt lại.

## 6. Quy tắc thời gian và giải phóng khi hết hạn

### Hai mốc thời gian khác nhau

- **Mốc hiệu lực nghiệp vụ:** `expires_at`, kể từ đó giữ chỗ không được xác nhận và không còn chiếm năng lực.
- **Mốc ghi nhận xử lý:** thời điểm tác vụ nền hoặc thao tác trực tuyến lưu trạng thái “Hết hạn”. Mốc này có thể muộn hơn vì hệ thống bận hoặc gián đoạn.

Cần lưu cả hai để giải thích vì sao hồ sơ ghi nhận chuyển trạng thái lúc 08:05:30 nhưng quyền giữ chỗ đã hết từ 08:05:00. Không kéo dài quyền chỉ vì tác vụ nền chạy chậm.

Nguồn thời gian quyết định phải thống nhất ở hệ thống có thẩm quyền. Đồng hồ thiết bị của người đặt chỉ phục vụ hiển thị. Thông báo, nhật ký và báo cáo phải thể hiện được múi giờ; không so sánh các chuỗi giờ địa phương thiếu ngày hoặc thiếu múi giờ.

### Hai đường xử lý bổ trợ nhau

**Tác vụ nền** tìm các giữ chỗ đến hạn để kết thúc, cập nhật sổ theo dõi và kích hoạt thông báo theo chính sách. **Kiểm tra trực tuyến** tại lúc cấp hoặc xác nhận phải tự áp dụng quy tắc hết hạn, kể cả tác vụ nền chưa chạy.

Vì vậy, hai tiêu chí nghiệm thu không được trộn làm một:

1. Sau mốc hết hạn, hệ thống không xác nhận giữ chỗ cũ và có thể cấp lại phần năng lực hợp lệ.
2. Nhãn trạng thái, nhật ký và các màn hình được cập nhật trong thời gian vận hành đã thống nhất.

Ví dụ mục tiêu thử nghiệm của CS-A là nhãn hết hạn được cập nhật trong vòng 30 giây và phát hiện sai lệch đối soát trong 2 phút. Đây là mục tiêu giả lập cần vận hành chấp thuận, không phải tiêu chuẩn chung. Dù chưa qua 30 giây, quyền xác nhận tại mốc hết hạn vẫn phải dừng ngay theo quy tắc nghiệp vụ.

Nếu hệ thống không xác minh được trạng thái tại nguồn có thẩm quyền, kênh không được tự xác nhận từ bản dữ liệu cũ. Cần trả trạng thái “chưa xác định, đang kiểm tra” hoặc ngừng nhận đặt theo phương án gián đoạn đã phê duyệt.

## 7. Tình huống tranh chấp và cách chốt một kết quả duy nhất

### Hai kênh lấy suất cuối

Giả sử còn 1 suất. Website và tổng đài đều đã nhìn thấy suất đó trước khi gửi yêu cầu. Chỉ một yêu cầu được cấp thành công; yêu cầu còn lại phải nhận kết quả không còn chỗ. Không chấp nhận hai mã giữ chỗ hoạt động rồi hẹn nhân viên sửa sau.

### Xác nhận cùng lúc với hết hạn

Tại điểm quyết định, chỉ có một trong hai kết quả hợp lệ:

- Xác nhận được chấp nhận khi thời điểm quyết định còn nhỏ hơn hạn: có một lịch hẹn, giữ chỗ chuyển thành lịch và không nhả thêm năng lực do sự kiện hết hạn đến sau.
- Giữ chỗ đã tới hạn hoặc đã kết thúc: từ chối xác nhận bằng mã cũ; nếu muốn tiếp tục phải tìm năng lực lại.

Không dùng thứ tự SMS đến hoặc thời điểm tiến trình nền đọc hồ sơ để phân xử. Cần dựa vào kết quả tại điểm quyết định nghiệp vụ đã định nghĩa và lưu vết được.

Để kiểm thử cạnh tranh, dùng **hai nhánh độc lập** cho một khung có `C=1`: H-R giữ 1 suất từ 08:00:00 đến 08:05:00, không cần thu trước, đủ điều kiện định danh, chưa tới điểm khóa. Nguồn lực không thay đổi.

| Nhánh | Thời điểm quyết định có thẩm quyền | Kết quả cuối cần chứng minh |
|---|---|---|
| Xác nhận thắng trước hạn | H-R được chấp nhận lúc 08:04:59.900; yêu cầu giữ mới đến lúc 08:05:00 | Một lịch AP-R; `H=0, B=1, A=0`. Yêu cầu mới bị từ chối; sự kiện hết hạn H-R đến sau không nhả năng lực của AP-R |
| Xác nhận đến đúng hạn | Xác nhận H-R và cấp giữ mới đều được xét lúc 08:05:00 | H-R không được xác nhận; yêu cầu mới có thể nhận H-R2, hạn 08:10:00; `H=1, B=0, A=0`. Thứ tự xét hai yêu cầu không làm H-R sống lại |

Trong nhánh thứ hai, nếu chưa có yêu cầu cấp mới thành công thì tạm thời `H=0, B=0, A=1`; đó là trạng thái hợp lệ, không phải thất thoát suất. Cần lưu kết quả từng quyết định chứ không suy ra chỉ từ ảnh cuối màn hình. Các mốc có phần nghìn giây dùng để phân biệt thứ tự trong dữ liệu thử, không yêu cầu mọi kênh hiển thị độ chính xác đó.

### Người dùng bấm nhiều lần hoặc phản hồi bị mất

Mã yêu cầu giúp hệ thống nhận ra lần gửi lại. Nếu lịch đã tạo nhưng kênh không nhận được phản hồi, tra cứu phải trả lịch đó. Nếu hệ thống chưa thể xác định kết quả, không báo thất bại chắc chắn và không khuyến khích tạo giữ chỗ mới ngay. Người hỗ trợ cần một màn hình tra cứu lịch sử yêu cầu thay vì yêu cầu người bệnh thử lại nhiều lần.

### Gộp hồ sơ trùng

Ví dụ giữ chỗ H-M01 gắn hồ sơ giả lập NB-101 và giữ chỗ H-M02 gắn NB-202. Sau xác minh, hai hồ sơ là cùng một người. Việc gộp hồ sơ phải giữ liên kết truy vết về mã cũ, chuyển liên kết định danh theo quy trình có quyền và **không tự biến hai giữ chỗ thành một lịch**.

Sau gộp, kiểm tra lại trùng nhu cầu theo người đã hợp nhất, dịch vụ, thời gian và chính sách. Nếu chỉ được phép một giữ chỗ cho cùng nhu cầu, nhân viên được phép xác minh yêu cầu cần giữ, kết thúc yêu cầu thừa có lý do và giải quyết riêng giao dịch tiền liên quan. Giữ chỗ gần giống nhau chỉ là dấu hiệu cần kiểm tra, không phải bằng chứng đủ để gộp hồ sơ người bệnh.

### Đổi giờ hoặc thay đổi dịch vụ

Giữ chỗ cho giờ A không tự có giá trị ở giờ B. Chính sách cần nêu cách đổi: giữ nguyên A cho tới khi cấp được B, rồi chuyển toàn bộ một lần; hoặc người đặt đồng ý bỏ A trước và chấp nhận rủi ro không còn chỗ. Nếu cho phép giữ A trong lúc tìm B, khoảng chuyển tiếp phải có giới hạn và tránh tạo vòng giữ chỗ vô hạn.

Không thay đổi dịch vụ hoặc thời gian ngay trên một giữ chỗ đang gắn yêu cầu thu tiền mà không đánh giá lại giá, năng lực và điều kiện xác nhận.

## 8. Tiền về không đồng nghĩa với có lịch

Nếu CS-A yêu cầu khoản thu trước cho một loại lịch, BA cần xác định đó là tiền đặt cọc, tiền ứng trước hay khoản phí cụ thể; mỗi loại có quy tắc sử dụng và hoàn khác nhau. Không dùng chung một nhãn “đã thanh toán” cho tất cả.

### Ma trận xử lý tài chính tại bước giữ chỗ

| Tình huống | Quyết định với lịch/năng lực | Xử lý tiền cần có |
|---|---|---|
| Không có điều kiện thu trước | Xác nhận nếu đủ điều kiện còn lại và còn hạn | Không tự tạo khoản thu |
| Tiền hợp lệ được xác minh và giữ chỗ còn hạn | Được xét xác nhận theo chính sách | Liên kết giao dịch với lịch vừa tạo |
| Người đặt báo đã trả nhưng chưa có bằng chứng từ nguồn được chấp nhận | Không coi ảnh chụp hoặc lời báo là đủ để tự xác nhận | Tra cứu đối chiếu; ghi trạng thái chờ xác minh |
| Tiền được ghi nhận sau khi giữ chỗ hết hạn | Không hồi sinh giữ chỗ hoặc lấy suất của người khác | Ghi khoản tiền chưa phân bổ; hoàn hoặc xử lý phương án được người đặt chấp nhận |
| Giữ chỗ bị thu hồi vì nguồn lực thay đổi | Không hứa lịch cũ vẫn khả dụng | Chuyển xử lý nghĩa vụ hoàn/đổi theo chính sách được duyệt |
| Sự kiện thu tiền gửi lại | Không tạo thêm lịch | Không ghi thêm một khoản thu cho cùng giao dịch |

Trong ví dụ này, điều kiện thu trước chỉ được coi là đạt khi hệ thống đã xác minh giao dịch theo nguồn được CS-A chấp thuận **trước điểm xác nhận cuối cùng và trước hạn**. Người dùng bắt đầu thanh toán trước hạn nhưng kết quả được xác minh sau hạn thuộc trường hợp tiền về muộn. Cần công bố điều này trước khi đưa người đặt sang bước trả tiền.

Nếu thời gian thanh toán của một kênh thường dài hơn thời hạn giữ chỗ, phải điều chỉnh thiết kế đã duyệt, chẳng hạn không cho bắt đầu thanh toán khi thời gian còn lại quá ngắn. Không tự kéo dài giữ chỗ cho tất cả yêu cầu đang có nhãn “đang trả tiền”.

### Ví dụ giao dịch muộn

Giữ chỗ H-P01 được cấp lúc 08:10:00, hết hạn 08:15:00 cho 1 suất của S-A-0900. Người đặt bắt đầu chuyển tiền lúc 08:14:40. Nguồn đối chiếu xác nhận khoản **200.000 đồng** lúc 08:15:20. Lúc này suất có thể đã được cấp cho một yêu cầu khác.

Kết quả đúng theo giả định bài học:

- H-P01 vẫn hết hạn, không có lịch hẹn được tạo từ mã đó.
- Giao dịch 200.000 đồng được ghi nhận đúng một lần là khoản cần xử lý, không biến mất và không tự xem là doanh thu dịch vụ đã hoàn thành.
- Tài chính có một hồ sơ xử lý hoàn hoặc phân bổ lại có căn cứ. Nếu người đặt chọn khung khác, phải cấp năng lực mới và có cơ sở đồng ý việc dùng khoản tiền cho lịch mới.
- Người đặt nhận được thông tin riêng về tình trạng lịch và tiền. Chưa có bằng chứng hoàn thành hoàn tiền thì chỉ nói đang xử lý hoàn, không nói đã hoàn.

Quyền lợi bảo hiểm, phần người bệnh tự trả, phần đơn vị bảo lãnh và phần được xác nhận sau không nên suy ra chỉ từ việc đã có giữ chỗ. Cần lưu trạng thái xác minh từng bên và nguồn xác nhận. Ví dụ giá dự kiến giả lập 500.000 đồng có thể gồm 300.000 đồng dự kiến bên bảo lãnh chịu và 200.000 đồng dự kiến người bệnh chịu; đó chưa phải phân bổ cuối cùng nếu quyền lợi chưa được xác nhận. Thu trước 200.000 đồng không chứng minh bên còn lại chắc chắn thanh toán 300.000 đồng.

Khi lịch đã chuyển và phát sinh chỉ định, dịch vụ hoặc khoản thu, việc hủy dịch vụ đã thu tiền phải liên kết với nghiệp vụ hủy/điều chỉnh và hoàn tiền tương ứng. Không sửa nhãn giữ chỗ để xóa nghĩa vụ. Tương tự, giữ chỗ hết hạn không cho phép sửa hoặc xóa kết quả; mọi điều chỉnh kết quả thuộc luồng phân quyền và phiên bản có lưu vết riêng, ngoài phạm vi thao tác của bộ phận đặt lịch.

## 9. Đối soát giữa năng lực, giữ chỗ, lịch hẹn và tiền

Đối soát là tìm các đối tượng đang kể những câu chuyện khác nhau, không phải chỉ chạy lại phép cộng số suất.

### Bốn lớp cần kiểm tra

1. **Năng lực:** sức chứa được phép đặt và phần phân bổ theo từng nguồn lực, khung giờ.
2. **Giữ chỗ:** các giữ chỗ còn hiệu lực, đã kết thúc, đã chuyển; mốc hết hạn thực sự.
3. **Lịch hẹn:** lịch đã xác nhận, đã hủy hợp lệ hoặc bị điều chỉnh; liên kết duy nhất về giữ chỗ nguồn.
4. **Tài chính:** yêu cầu thu, giao dịch thực nhận, khoản chưa phân bổ, yêu cầu hoàn và bằng chứng hoàn thành.

Một lớp bổ sung là trạng thái thông báo. Thông báo thất bại không được dùng làm căn cứ xóa kết quả đã xảy ra ở bốn lớp trên.

### Bảng ngoại lệ vận hành

| Dấu hiệu | Nguy cơ | Hướng xử lý có kiểm soát |
|---|---|---|
| Giữ chỗ quá hạn vẫn bị tính vào phần đang chiếm | Lịch trống bị che mất | Tính lại theo thời hạn, kết thúc nhãn cũ; không cộng lại năng lực hai lần |
| Một giữ chỗ có hai lịch | Cam kết trùng | Khóa xử lý tự động đối với ca đó, xác minh lịch hợp lệ, xử lý lịch thừa có thẩm quyền |
| Giữ chỗ đã chuyển nhưng không tìm thấy lịch | Mất cam kết hoặc liên kết | Tra lịch theo mã yêu cầu và nhật ký; không vội tạo thêm lịch |
| Lịch hợp lệ đồng thời còn giữ chỗ hoạt động | Đếm đôi | Xác minh liên kết rồi sửa phân loại giữ/lịch, không nhả phần lịch đang dùng |
| Đã thu tiền nhưng không có lịch | Tiền treo và khiếu nại | Đưa vào danh sách tài chính xử lý; không tự lấy suất của người khác |
| Có lịch nhưng thiếu điều kiện thu bắt buộc | Cam kết không đúng chính sách | Chuyển ngoại lệ cho vai trò được giao, không âm thầm hủy |
| Tổng phân bổ vượt năng lực sau thay đổi nguồn lực | Thiếu khả năng phục vụ | Ngừng cấp mới, xác định cam kết bị ảnh hưởng và chuyển vận hành quyết định |
| Dữ liệu nguồn và bản hiển thị khác nhau | Kênh báo sai tình trạng | Đồng bộ lại bản hiển thị từ nguồn có thẩm quyền, giữ lịch sử sửa |

Không dùng số đếm lưu tạm để ghi đè danh sách lịch hợp lệ hoặc dùng danh sách giữ chỗ để ghi đè sổ tiền. Mỗi miền dữ liệu phải có nguồn quyết định đã xác định; đối soát so sánh các nguồn qua mã liên kết và thời điểm.

### Quy trình xử lý một ca sai lệch

- Phát hiện, gắn mã vụ việc và lưu phạm vi: khung giờ, giữ chỗ, lịch và giao dịch liên quan.
- Ngăn phát sinh cam kết sai mới trong phạm vi cần thiết. Không đóng toàn cơ sở nếu chỉ một khung bị ảnh hưởng.
- Thu thập chuỗi sự kiện, đặc biệt mốc quyết định và mã yêu cầu; chỉ truy cập dữ liệu cần thiết.
- Xác định chủ sở hữu xử lý: vận hành quyết định năng lực/lịch, tài chính quyết định tiền, bộ phận định danh xử lý hồ sơ trùng.
- Thực hiện thay đổi có lý do và quyền phù hợp. Các bước tự động được phép phải an toàn khi chạy lại.
- Kiểm tra lại kết quả, ghi người xử lý, thông báo người liên quan theo quyền và đóng vụ việc khi các nghĩa vụ đã hoàn tất.

Nếu một vụ việc còn chờ hoàn tiền thì có thể đã xử lý xong năng lực nhưng chưa hoàn tất tài chính. Cần hai trạng thái riêng thay vì một dấu “đã xử lý” che khuất việc còn thiếu.

## 10. Sản phẩm mẫu: sổ năng lực và bộ tiêu chí xác nhận

Dùng S-A-0900 có sức chứa 2 suất. Ban đầu chưa có lịch và giữ chỗ nào. Tất cả thời điểm sau đều vào buổi sáng 12/08/2026, cùng múi giờ đã nêu. Đây là ca độc lập với ví dụ tiền về muộn.

| Thời điểm | Sự kiện | Giữ còn hiệu lực H | Lịch đã xác nhận B | Còn cấp A |
|---|---|---:|---:|---:|
| 08:00:00 | Tạo H-A, 1 suất, hạn 08:05:00 | 1 | 0 | 1 |
| 08:01:00 | Tạo H-B, 1 suất, hạn 08:06:00 | 2 | 0 | 0 |
| 08:02:00 | H-A xác nhận thành AP-A | 1 | 1 | 0 |
| 08:03:00 | Yêu cầu H-C xin 1 suất, bị từ chối | 1 | 1 | 0 |
| 08:06:00 | H-B hết hiệu lực, dù nhãn nền chưa cập nhật | 0 | 1 | 1 |
| 08:06:01 | Cấp H-C2, 1 suất, hạn 08:11:01 | 1 | 1 | 0 |
| 08:06:20 | Tác vụ nền cập nhật H-B thành Hết hạn | 1 | 1 | 0 |
| 08:07:00 | H-C2 xác nhận thành AP-C2 | 0 | 2 | 0 |
| 08:07:05 | Sự kiện hết hạn H-B được gửi lại | 0 | 2 | 0 |

Điểm cần giải thích khi nghiệm thu:

- Từ 08:02:00, H-A không còn trong H vì đã chuyển sang AP-A trong B. Tổng chiếm vẫn là 2 trước khi H-B hết hạn.
- Tại 08:06:00, H-B không còn hiệu lực; không đợi tới 08:06:20 mới cho cấp lại suất.
- Tại 08:06:20, tác vụ nền chỉ hoàn thiện trạng thái đã có hiệu lực. Không được làm A tăng lên 1 trong khi H-C2 đang giữ suất đó.
- Sự kiện gửi lại lúc 08:07:05 không thay đổi tổng. Kết quả cuối là 2 lịch, không có giữ chỗ hiệu lực và không còn suất.
- H-C bị từ chối không phải một giữ chỗ đang hoạt động. H-C2 là yêu cầu cấp mới, không phải hồi sinh một quyền đã từng được cấp cho H-C.

### Một ca sai lệch để đối soát

Sau chuỗi trên, giả sử màn hình tổng đài hiển thị “còn 1 suất”. Nguồn lịch vẫn có AP-A và AP-C2 hợp lệ, cấu hình vẫn là 2, và nhật ký cho thấy sự kiện H-B đã được xử lý hai lần ở bộ đếm hiển thị.

Hành động đúng là ngừng cấp mới dựa trên số hiển thị sai, đối chiếu nguồn phân bổ, sửa số hiển thị về 0 có lưu vết và bảo đảm lần xử lý lặp không cộng thêm suất. Không xóa AP-C2 để làm cho màn hình “đúng”, cũng không tăng sức chứa từ 2 lên 3.

### Bộ đầu ra bàn giao cho vận hành và kiểm thử

Sổ sự kiện trên là đầu ra kỳ vọng của ca đặt lịch đầu-cuối: hai lịch AP-A/AP-C2 hợp lệ, H-A/H-C2 đã chuyển, H-B hết hạn, H-C bị từ chối và không có khoản thu vì ca này không yêu cầu thu trước. Kèm theo sổ là bộ tiêu chí dưới đây; mỗi ca thử độc lập phải lưu mã yêu cầu, thời điểm quyết định, trạng thái trước/sau và tổng phân bổ để kiểm chứng.

| Mã | Given – Điều kiện | When – Thao tác | Then – Kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | S-A-0900 có AP-A và H-B còn hiệu lực, tổng chiếm 2/2 | H-C xin thêm 1 suất lúc 08:03:00 | Không cấp giữ chỗ; `H=1, B=1, A=0` vì H-A đã chuyển lúc 08:02:00; lưu lý do từ chối, không báo thành công rồi hủy sau |
| AC-02 | H-B hạn 08:06:00, tác vụ nền chưa chạy | Xác nhận H-B được xét đúng 08:06:00 | Từ chối do hết hạn, không có lịch từ H-B; trước cấp mới `H=0, B=1, A=1` |
| AC-03 | H-C2 đã chiếm suất lúc 08:06:01; H-B đã hết hiệu lực | Tác vụ nền xử lý H-B lúc 08:06:20 rồi sự kiện gửi lại sau 08:07:00 | Không cộng thêm suất ở cả hai lần; sau H-C2 chuyển thành AP-C2 thì `H=0, B=2, A=0` |
| AC-04 | AP-A đã được tạo hợp lệ nhưng phản hồi cho người đặt bị mất | Gửi lại cùng yêu cầu xác nhận H-A, kể cả sau hạn gốc | Trả AP-A đã có, không xét như yêu cầu tạo lịch mới và không sinh lịch thứ hai |
| AC-05 | Nguồn lịch có AP-A/AP-C2; màn hình tổng đài báo còn 1 suất | Đối soát xác định bộ đếm đã xử lý lặp H-B | Sửa hiển thị về 0 có lưu vết, giữ nguyên hai lịch; chỉ kết thúc vụ việc sau khi kiểm tra yêu cầu mới không được cấp sai |

**Các lựa chọn thiết kế và lý do:**

1. **Tách hiệu lực khỏi nhãn nền:** tính hết hạn ở chính điểm quyết định để ngừng quyền đúng mốc, không che suất trống khi tác vụ nền trễ.
2. **Chuyển giữ thành lịch cùng một quyết định:** bảo toàn tổng chiếm trong lúc xác nhận, tránh cả đếm đôi và khoảng hở để kênh khác lấy suất.
3. **Phân biệt mã yêu cầu và mã sự kiện:** gửi lại cùng yêu cầu trả cùng kết quả; xử lý lại sự kiện chỉ bổ sung thông tin cần thiết, không lặp biến động năng lực.
4. **Đối soát từ nguồn theo từng miền:** nguồn lịch quyết định cam kết, nguồn phân bổ quyết định năng lực, nguồn tài chính quyết định tiền; không dùng bộ đếm giao diện thay thế cả ba.

### Nhánh ngoại lệ tiền về muộn: đầu ra tài chính riêng

Ca H-P01 ở mục 8 là **ca độc lập**, không cộng với hai lịch ở sổ S-A-0900 phía trên. Để khép kín nghiệp vụ ca này, đặt mã giao dịch giả lập TX-P01 và vụ việc FIN-P01: 200.000 đồng được xác minh lúc 08:15:20 sau hạn 08:15:00, H-P01 không tạo lịch. Sự kiện TX-P01 gửi lại vẫn chỉ là một khoản thu.

| Bước | Đầu ra giữ chỗ/lịch | Đầu ra tài chính và trách nhiệm |
|---|---|---|
| Đối chiếu tiền muộn | Giữ H-P01 hết hạn; không lấy lại suất đã cấp cho yêu cầu khác | Ghi TX-P01 thực nhận 200.000 đồng, chưa phân bổ 200.000 đồng; FIN-P01 do tài chính xử lý |
| Người đặt chọn hoàn theo chính sách giả lập hoàn đủ, không có phí | Không tạo lịch mới chỉ vì chọn hoàn | Lập yêu cầu hoàn 200.000 đồng, trạng thái chờ; tại đây tiền hoàn thực tế vẫn là 0 đồng |
| Có bằng chứng hoàn đủ từ nguồn được chấp nhận | Trạng thái lịch không đổi | Ghi hoàn hoàn tất 200.000 đồng liên kết TX-P01; chưa phân bổ còn 0, thực nhận trừ thực hoàn bằng 0; đóng FIN-P01 sau đối chiếu |

Nếu chưa có bằng chứng hoàn, dừng ở bước chờ và tiếp tục theo dõi nghĩa vụ, không đóng FIN-P01. Nếu người đặt muốn dùng tiền cho khung khác, phải cấp giữ chỗ mới từ năng lực hiện tại, có chấp thuận phân bổ lại và không đồng thời hoàn cùng khoản tiền đó. Phần dự kiến bên bảo lãnh 300.000 đồng ở mục 8 vẫn chưa được xem là khoản chắc chắn phải thu; không cộng vào tiền đã nhận. Đây là thiết kế vận hành giả lập, không phải kết luận về quy định hoàn phí hay quyền lợi bảo hiểm.

## 11. Quyền truy cập, trách nhiệm và khả năng giải thích

| Vai trò | Được làm trong phạm vi được giao | Không được mặc nhiên làm |
|---|---|---|
| Người đặt/người được ủy quyền | Xem và bỏ giữ chỗ của mình; xác nhận khi đủ điều kiện | Xem danh tính người đang giữ suất khác |
| Tổng đài, tiếp nhận | Tạo/tra cứu/thay đổi theo phạm vi cơ sở và quyền đặt hộ | Sửa hạn, đổi chủ thể hoặc tăng sức chứa không có quyền |
| Điều phối vận hành | Quản lý năng lực và xử lý thay đổi nguồn lực theo phê duyệt | Đánh dấu hoàn tiền đã xong hoặc sửa kết quả chuyên môn |
| Tài chính | Đối chiếu tiền, xử lý hoàn/phân bổ theo thẩm quyền | Hồi sinh giữ chỗ hết hạn chỉ vì đã nhận tiền |
| Bộ phận định danh | Xác minh và xử lý hồ sơ trùng theo quy trình | Tự suy ra hai lịch là cùng một nhu cầu cần hủy |
| Tác vụ tự động | Kết thúc giữ chỗ đúng quy tắc, phát hiện ngoại lệ | Tự xóa lịch hợp lệ để khớp số đếm |
| Người kiểm soát | Xem nhật ký và báo cáo trong phạm vi được cấp | Truy cập toàn bộ hồ sơ sức khỏe chỉ để kiểm tra hết hạn |

Mỗi thay đổi quan trọng cần để lại: đối tượng, trạng thái trước/sau, lượng năng lực ảnh hưởng, thời điểm hiệu lực, thời điểm ghi nhận, chủ thể thao tác, lý do, mã yêu cầu và các liên kết cần đối chiếu. Không sửa ngược nhật ký để che một lần cấp trùng. Thời hạn lưu, quyền xem và cách che thông tin phải được cơ sở xác lập theo yêu cầu áp dụng cho mình; bài học không đặt một thời hạn pháp lý chung.

Mã giữ chỗ không tự nó là bằng chứng đủ để mọi người xem dữ liệu. Tra cứu cần xác thực hoặc kiểm tra ủy quyền phù hợp. Nội dung thông báo trên màn hình khóa hoặc tin nhắn nên tối thiểu, không lộ thông tin dịch vụ nhạy cảm cho người không được phép.

Nếu có quyền can thiệp ngoại lệ, phải mô tả riêng điều kiện, người duyệt và giới hạn. Quyền “xử lý ngoại lệ” không đồng nghĩa quyền hồi sinh giữ chỗ đã hết hạn. Khi không còn năng lực, phương án hợp lệ là tìm lựa chọn mới hoặc chuyển quy trình điều phối, không vượt sức chứa mà không có thay đổi năng lực được phê duyệt.

## 12. Các tiêu chí kiểm chứng có thể quan sát được

Đây là tập kiểm thử nghiệp vụ cho giữ chỗ và hết hạn. Mỗi ca phải ghi mã yêu cầu, kết quả giữ chỗ/lịch, tổng phân bổ trước sau và nhật ký; chỉ ảnh giao diện chưa đủ chứng minh không cấp trùng.

| Mã ca | Dữ liệu và thao tác | Kết quả mong đợi |
|---|---|---|
| TC-01 | C=1, H=0, B=0; website và tổng đài cùng xin 1 suất | Chính xác 1 giữ chỗ hoạt động; yêu cầu kia bị từ chối; tổng chiếm bằng 1 |
| TC-02 | Gửi lại cùng mã tạo giữ chỗ, cùng nội dung | Cùng kết quả và mã giữ chỗ, không trừ thêm suất |
| TC-03 | Cùng mã yêu cầu nhưng đổi sang khung khác | Báo không nhất quán, không sửa lặng giữ chỗ cũ |
| TC-04 | Hạn 08:05:00; các ca độc lập xác nhận ở 08:04:59 và 08:05:00 | Ca trước hạn có thể thành công nếu đủ điều kiện; ca đúng hạn bị từ chối |
| TC-05 | Hết hạn lúc 08:05:00, tác vụ nền bị dừng; yêu cầu mới lúc 08:05:10 | Giữ cũ không xác nhận được; suất cũ có thể được cấp lại nếu không có cam kết khác |
| TC-06 | Lịch đã tạo nhưng phản hồi về kênh bị mất; gửi lại xác nhận | Trả đúng lịch đã tạo, không tạo lịch thứ hai |
| TC-07 | Sự kiện hết hạn và nhả được gửi lặp sau khi đã kết thúc | Không tăng suất trống nhiều lần |
| TC-08 | Sự kiện hết hạn tới sau khi giữ chỗ đã chuyển hợp lệ | Không nhả phần năng lực của lịch đã tạo |
| TC-09 | Một giao dịch 200.000 đồng được xác minh sau hạn | Không tự tạo lịch; một khoản tiền cần xử lý, có người chịu trách nhiệm |
| TC-10 | Người dùng đổi đồng hồ máy hoặc tải lại trang | Mốc hết hạn do nguồn quyết định không thay đổi |
| TC-11 | Gộp hai hồ sơ cùng người có hai giữ chỗ trùng nhu cầu | Giữ truy vết định danh, phát hiện nhu cầu trùng; không tự gộp lịch/tiền |
| TC-12 | Giảm C từ 2 xuống 1 khi đã có 2 lịch hợp lệ | Khóa cấp mới, báo thiếu hụt; không xóa lịch hay tạo số khả dụng dương |
| TC-13 | Người không được ủy quyền tra mã giữ chỗ của người khác | Không tiết lộ dữ liệu hoặc cho phép nhả/xác nhận |
| TC-14 | Lịch cần đồng thời hai nguồn lực nhưng chỉ còn một | Không cấp giữ chỗ nửa vời; phân bổ của cả hai không thay đổi |
| TC-15 | Xác nhận thành công nhưng gửi thông báo thất bại | Lịch và năng lực vẫn đúng; thông báo được xử lý riêng |
| TC-16 | Tạo lúc 08:53:00, hạn thông thường 5 phút nhưng khóa lúc 08:55:00 | Hạn thực tế là 08:55:00; từ mốc đó không tạo/xác nhận mới cho khung |

Các ca xác nhận sát hạn phải dựa vào thời điểm quyết định được hệ thống ghi nhận, không chỉ thời gian người thử bấm nút. Với ca đồng thời, kiểm tra cả kết quả cuối và lịch sử: việc cấp 2 giữ chỗ rồi âm thầm hủy một cái vẫn là sai nếu đã thông báo thành công cho cả hai.

## 13. Chỉ báo để quản lý hiệu quả giữ chỗ

Chỉ báo phải tách nhu cầu đặt lịch khỏi lượng suất thực sự bị chiếm:

- **Tỷ lệ chuyển đổi giữ chỗ:** số giữ chỗ đã thành lịch chia cho số giữ chỗ được cấp trong cùng nhóm theo thời điểm tạo. Chờ nhóm đủ thời gian kết thúc hoặc chỉ rõ còn yêu cầu đang hoạt động; không trộn với lượt tra cứu.
- **Tỷ lệ hết hạn:** số giữ chỗ hết hạn chia cho số đã cấp của cùng nhóm. Theo dõi riêng hết hạn tự nhiên, người đặt chủ động bỏ và bị thu hồi.
- **Phút-suất bị giữ:** tổng thời gian mỗi giữ chỗ thực sự chiếm năng lực nhân lượng suất. Dùng thời điểm chuyển, nhả hoặc hết hạn có hiệu lực, không lấy thời điểm tác vụ nền chạy muộn.
- **Độ trễ cập nhật nhãn hết hạn:** thời điểm ghi nhận trạng thái trừ mốc hết hạn. Chỉ báo này khác với việc chấp nhận xác nhận sau hạn, vốn là lỗi quy tắc.
- **Sai lệch phân bổ:** số vụ giữ chỗ và lịch không khớp với sổ năng lực; báo riêng số vụ vượt sức chứa và thời gian còn mở.
- **Khoản tiền chưa gắn lịch:** số lượng, tổng tiền và tuổi xử lý của giao dịch liên quan đến giữ chỗ hết hạn hoặc bị thu hồi.

Ví dụ một giữ chỗ 1 suất từ 08:00 đến 08:05 rồi hết hạn tạo 5 phút-suất bị giữ, dù nhãn được cập nhật lúc 08:05:30. Hai giữ chỗ độc lập cùng như vậy tạo 10 phút-suất, không phải 10 phút chiếm trọn toàn bộ cơ sở.

Tỷ lệ hết hạn cao chưa đủ kết luận thời hạn quá ngắn. Cần phân tích theo kênh, thời gian hoàn thành bước xác nhận, giao dịch trả tiền muộn, lỗi giao diện và hành vi giữ nhiều chỗ. Kéo dài hạn có thể tăng tỷ lệ xác nhận nhưng đồng thời giảm suất người khác nhìn thấy; quyết định phải dựa vào cả hai mặt.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chờ tác vụ nền đổi nhãn rồi mới trả suất | Nhầm mốc ghi nhận với mốc hiệu lực, làm suất trống bị che và có thể cho xác nhận quá hạn | Sai: H-B vẫn chiếm tới 08:06:20. Đúng: loại khỏi H từ 08:06:00, kiểm tra thời hạn ở mọi điểm cấp/xác nhận và ghi hai mốc riêng |
| Cộng một suất mỗi lần nhận thông báo hết hạn | Không nhận biết sự kiện đã xử lý; bộ đếm có thể cho bán trùng phần AP-C2 đang chiếm | Sai: H-B gửi lại làm A từ 0 thành 1. Đúng: kiểm tra trạng thái và mã sự kiện; xử lý lại không đổi tổng, đối soát từ nguồn phân bổ |
| Nhả giữ chỗ trước rồi mới tạo lịch | Hai quyết định rời nhau mở khoảng hở để kênh khác lấy suất | Đúng: chuyển H sang B cùng một quyết định có kiểm soát; kiểm thử hai kênh cạnh tranh và bảo đảm chỉ một cam kết được cấp |
| Lấy giờ bấm nút hoặc ảnh chuyển khoản làm bằng chứng đủ để xác nhận | Đồng hồ thiết bị và lời báo không chứng minh thời điểm chấp nhận; có thể hồi sinh giữ chỗ đã hết hạn | Đúng: dùng thời điểm quyết định tại nguồn có thẩm quyền và tiền đã được xác minh theo chính sách; giải thích kết quả bằng nhật ký, không sửa lùi giờ |
| Gửi lại xác nhận sau mất phản hồi thì tạo lịch mới | Nhầm lần gửi lại với nhu cầu mới, gây hai lịch từ một giữ chỗ | Đúng: tra mã yêu cầu và lịch đã liên kết, trả lại AP-A đã tạo dù đã qua hạn gốc; chỉ từ chối tạo mới khi chưa có lịch và giữ chỗ hết hạn |
| Nhận tiền muộn thì tự đặt lại hoặc báo đã hoàn ngay khi lập yêu cầu | Trộn quyền giữ năng lực với tiền thực nhận và ý định hoàn; vừa có thể lấy suất người khác vừa che nghĩa vụ chưa trả | Đúng: ghi một khoản chưa phân bổ, giao tài chính xử lý; chỉ báo hoàn tất sau bằng chứng hoàn. Phân bổ lại cần năng lực mới và chấp thuận, không hoàn lẫn dùng lại cùng tiền |
| Gộp hồ sơ định danh rồi tự gộp lịch hoặc xóa tiền của yêu cầu thừa | Quan hệ cùng người không chứng minh cùng nhu cầu và không xóa nghĩa vụ tài chính | Đúng: xác minh trùng có phê duyệt, giữ mã cũ và truy vết; xử lý nhu cầu dư theo quyền, đối chiếu từng giao dịch riêng |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập**, không cộng số suất hay tiền giữa các bài. Dùng dữ liệu hư cấu ngày 12/08/2026, múi giờ Asia/Ho_Chi_Minh; mỗi yêu cầu dùng 1 suất, không gia hạn và không thay đổi nguồn lực trừ khi đề nói khác.

### Bài 1 — Tính sổ năng lực khi nhãn hết hạn cập nhật muộn

Một khung giả lập khác có C=3, ban đầu chưa có lịch hay giữ chỗ. Không có thu tiền trong bài tính này. Tất cả yêu cầu chiếm 1 suất, thời hạn giữ 5 phút, không gia hạn và chưa tới điểm khóa đặt.

1. 08:20:00 cấp H-1; 08:21:00 cấp H-2; 08:22:00 cấp H-3.
2. 08:23:00 H-2 được xác nhận thành AP-2.
3. 08:24:00 chủ thể hợp lệ bỏ H-3.
4. H-1 hết hạn 08:25:00 nhưng tác vụ nền chưa cập nhật nhãn.
5. 08:25:00 có yêu cầu xác nhận H-1 và yêu cầu tạo H-4. Các yêu cầu được quyết định theo nguồn thời gian thống nhất; không có người đặt nào khác.
6. 08:25:30 tác vụ nền xử lý H-1, sau đó sự kiện này được gửi lại thêm một lần.

Hãy xác định H, B, A sau từng mốc; kết quả xác nhận H-1; hạn của H-4 nếu được cấp đúng 08:25:00; và thông tin cần có để chứng minh không nhả suất hai lần. Nêu cách giải quyết nếu người đặt H-1 nói “tôi đã bấm trước lúc hết giờ”.

### Bài 2 — Phân xử xác nhận sát hạn trên hai kênh

Khung S-R-1000 có C=1, không thu trước, chưa tới điểm khóa. H-G được cấp lúc 08:30:00, hạn 08:35:00; không có lịch khác. Người đặt hợp lệ và đủ dữ liệu xác nhận. Chạy **hai nhánh thử độc lập**, mỗi nhánh khởi tạo lại cùng trạng thái:

- Nhánh A: quyết định xác nhận H-G thành công lúc 08:34:59.900; kênh khác xin giữ 1 suất lúc 08:35:00.
- Nhánh B: quyết định xác nhận H-G diễn ra đúng 08:35:00; kênh khác xin giữ lúc 08:35:00.001 và được xét ngay. Nếu được cấp thì hạn giữ mới bằng thời điểm cấp cộng 5 phút.
- Cả hai nhánh đều nhận tác vụ hết hạn H-G lúc 08:35:10 và một lần gửi lại lúc 08:35:11.

Yêu cầu đầu ra: lập bảng kết quả từng quyết định cho hai nhánh, nêu `H, B, A` cuối nhánh, hạn của giữ mới nếu có và một bộ bằng chứng giúp phát hiện lịch trùng. Giải thích vì sao không được dùng thứ tự thông báo tới máy người đặt để phân xử.

### Bài 3 — Tiền muộn, hoàn chưa xong và trách nhiệm từng bên

Khung S-T-1000 có C=1. H-T được cấp lúc 08:40:00, hạn 08:45:00, loại lịch yêu cầu xác minh thu trước 240.000 đồng trước khi xác nhận. Người đặt bấm trả tiền lúc 08:44:50. Lúc 08:45:01 một yêu cầu khác đã nhận H-N, hạn 08:50:01. Nguồn được chấp nhận xác minh TX-T thực nhận 240.000 đồng lúc 08:45:20, gửi lặp cùng mã giao dịch lúc 08:45:21. Tài chính đã lập yêu cầu hoàn đủ 240.000 đồng theo chính sách giả lập nhưng chưa có bằng chứng hoàn. Giá dự kiến là 600.000 đồng, gồm 240.000 đồng dự kiến người bệnh chịu và 360.000 đồng dự kiến bảo lãnh chịu; phần bảo lãnh chưa được xác nhận.

Yêu cầu đầu ra tại 08:46:00: xác định trạng thái H-T, H-N, số lịch, `H, B, A`; lập bảng tiền thực nhận, tiền hoàn thực tế, tiền chưa phân bổ và yêu cầu hoàn đang chờ. Tách rõ phần dự kiến với phần đã xác nhận, đề xuất thông tin trả lời người đặt và nêu điều kiện đóng hồ sơ tài chính.

### Bài 4 — Thiết kế đối soát và kiểm soát quyền

Lúc 09:10:00, khung S-Q-1000 có C=2, điểm khóa 09:55:00. Nguồn lịch có AP-K và AP-L hợp lệ, mỗi lịch chiếm 1 suất; nguồn phân bổ xác nhận cả hai. H-K đã chuyển thành AP-K nhưng màn hình theo dõi cũ vẫn hiện nhãn hoạt động. H-Z đã hết hiệu lực trước khi cấp phần năng lực cho AP-L; bộ đếm hiển thị đã xử lý sự kiện hết hạn H-Z hai lần nên đang báo còn 1 suất. Một nhân viên được quyền đặt lịch xin thêm 1 suất. Người không được ủy quyền cũng dùng mã H-K để tra cứu chi tiết. Một vụ FIN-Q riêng có thực nhận 150.000 đồng, yêu cầu hoàn đủ đã được duyệt nhưng chưa có bằng chứng hoàn.

Yêu cầu đầu ra: tính số khả dụng từ nguồn đúng; lập bảng sai lệch, chủ sở hữu, hành động và bằng chứng đóng việc cho ba mảng năng lực/lịch, truy cập, tiền. Viết ba tiêu chí Given–When–Then để ngăn cấp thêm, từ chối tra cứu trái quyền và không đóng nhầm FIN-Q. Nêu kết quả nào có thể hoàn tất trước, kết quả nào còn phải theo dõi.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1 — Sổ năng lực**

| Sau mốc | H | B | A | Giải thích |
|---|---:|---:|---:|---|
| 08:20:00 | 1 | 0 | 2 | H-1 được cấp |
| 08:21:00 | 2 | 0 | 1 | Cấp thêm H-2 |
| 08:22:00 | 3 | 0 | 0 | Ba giữ chỗ còn hiệu lực |
| 08:23:00 | 2 | 1 | 0 | H-2 chuyển thành AP-2, không đếm đôi |
| 08:24:00 | 1 | 1 | 1 | H-3 đã nhả |
| 08:25:00, trước cấp H-4 | 0 | 1 | 2 | H-1 không còn quyền giữ |
| 08:25:00, sau cấp H-4 | 1 | 1 | 1 | H-4 chiếm 1 trong 2 suất còn lại |
| 08:25:30 và sau sự kiện lặp | 1 | 1 | 1 | Chỉ cập nhật và xử lý lặp, không nhả lại |

H-1 bị từ chối xác nhận vì đúng mốc hết hạn. H-4 có hạn 08:30:00 nếu được cấp đúng thời điểm đã cho. Cần xem mã yêu cầu, trạng thái trước/sau, mốc hết hạn H-1, thời điểm quyết định xác nhận, lịch liên kết nếu có và lịch sử biến động năng lực. Lời báo bấm sớm cần được tiếp nhận và giải thích bằng bằng chứng; nó không cho phép nhân viên tạo lịch ngoài sức chứa hoặc sửa nhật ký. Nếu người đặt vẫn cần lịch, thực hiện yêu cầu mới dựa trên năng lực hiện tại.

**Bài 2 — Hai kết quả loại trừ nhau**

| Nhánh | Quyết định với H-G | Yêu cầu mới | Sau tác vụ nền và lần gửi lại |
|---|---|---|---|
| A | Tạo một lịch hợp lệ trước hạn; H-G đã chuyển | Từ chối vì suất đã thuộc lịch | `H=0, B=1, A=0`; không nhả phần của lịch |
| B | Từ chối vì đúng hạn, không có lịch từ H-G | Cấp giữ mới lúc 08:35:00.001, hạn 08:40:00.001 | `H=1, B=0, A=0`; không cộng thêm suất từ H-G |

Bộ bằng chứng gồm mã yêu cầu/xác nhận, H-G và hạn gốc, thời điểm quyết định thống nhất, mã lịch nếu có, liên kết giữ–lịch, phân bổ trước/sau và mã sự kiện đã xử lý. Trước yêu cầu mới ở nhánh B có `H=0, B=0, A=1`. Thời điểm thông báo không phản ánh thứ tự cam kết; thông báo có thể trễ hoặc gửi lại. Một kết quả cuối đúng mà nhật ký từng cấp thành công cho hai người vẫn không đạt.

**Bài 3 — Giữ chỗ hết hạn, tiền còn nghĩa vụ**

- H-T hết hạn, không tạo lịch; H-N còn hiệu lực lúc 08:46:00. Kết quả `H=1, B=0, A=0`, số lịch bằng 0; không được lấy suất H-N để giải quyết TX-T.
- Tiền thực nhận 240.000 đồng, hoàn thực tế 0 đồng, chưa phân bổ 240.000 đồng; yêu cầu hoàn 240.000 đồng đang chờ. Yêu cầu hoàn chưa phải dòng tiền chi ra; sự kiện lặp không tăng thực nhận thành 480.000 đồng.
- 240.000 đồng người bệnh và 360.000 đồng bảo lãnh là phân chia dự kiến của giá 600.000 đồng; tiền đã nhận 240.000 đồng không chứng minh bên bảo lãnh đã xác nhận nghĩa vụ. Không ghi 360.000 đồng là tiền đã thu hay khoản chắc chắn phải thu.
- Thông tin phù hợp cho người đặt: giữ chỗ đã hết hạn, chưa có lịch; đã đối chiếu khoản 240.000 đồng và đang xử lý hoàn, chưa xác nhận hoàn thành. Không tiết lộ danh tính người giữ H-N.
- Chỉ đóng hồ sơ khi có bằng chứng hoàn đủ, giao dịch hoàn liên kết TX-T và đối soát chưa phân bổ về 0. Nếu chuyển sang dùng tiền cho lịch mới thì phải có năng lực mới, chấp thuận và kiểm soát không hoàn đồng thời.

**Bài 4 — Đóng từng mảng, không đóng thay nghĩa vụ**

| Mảng | Chủ sở hữu và hành động | Bằng chứng kết thúc |
|---|---|---|
| Năng lực/lịch | Vận hành và quản trị phân bổ: xác định `H=0, B=2, A=0`; từ chối cấp thêm; sửa nhãn H-K và hiển thị A từ 1 về 0 theo nguồn, không xóa lịch hay nhả lại H-Z | Nhật ký sửa, hai lịch giữ nguyên, lần xử lý lặp không đổi tổng và ca cấp mới bị từ chối đúng |
| Truy cập | Bộ phận kiểm soát truy cập: từ chối người không được ủy quyền, chỉ ghi nhật ký tối thiểu phục vụ kiểm tra; mã H-K không thay thế quyền | Không lộ chi tiết/danh tính; nhật ký quyết định và kiểm thử quyền phù hợp |
| Tiền | Tài chính: FIN-Q vẫn chờ, thực nhận 150.000 đồng, thực hoàn 0 và chưa phân bổ 150.000 đồng; theo dõi nguồn hoàn | Bằng chứng hoàn đủ, đối chiếu về 0 và trạng thái FIN-Q cập nhật đúng mới được đóng |

Ba tiêu chí mẫu: (1) Given hai lịch chiếm đủ 2/2, When nhân viên hợp lệ xin thêm 1 suất, Then từ chối và tổng chiếm không đổi dù giao diện cũ báo còn 1. (2) Given người không được ủy quyền có mã H-K, When tra chi tiết, Then từ chối và không tiết lộ hồ sơ. (3) Given FIN-Q chỉ có yêu cầu hoàn được duyệt, When kết thúc đối soát năng lực, Then FIN-Q vẫn chờ và không thông báo đã hoàn. Có thể đóng sửa sai năng lực và xử lý truy cập sau kiểm chứng trong khi mảng tài chính tiếp tục mở, vì ba loại bằng chứng độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ chỗ cần là đối tượng riêng thay vì chỉ một nhãn của lịch hẹn?
2. Vì sao tác vụ nền hết hạn chạy muộn không được kéo dài quyền xác nhận?
3. Khi một giữ chỗ chuyển hợp lệ thành lịch, H và B thay đổi thế nào, và tổng chiếm phải ra sao?
4. Một yêu cầu xác nhận được gửi lại sau hạn gốc nhưng lịch đã tạo trước hạn. Có nên từ chối chỉ vì thời điểm gửi lại đã muộn không?
5. Vì sao thu trước đủ phần người bệnh dự kiến vẫn không chứng minh bên bảo lãnh đã chấp thuận phần còn lại?
6. Nếu cùng một người có hai hồ sơ được gộp, điều gì phải được kiểm tra thêm trước khi kết thúc một giữ chỗ hay hoàn một khoản tiền?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Giữ chỗ chỉ cấp quyền hữu hạn trên năng lực và có thể kết thúc không thành lịch; lịch là cam kết đã xác nhận. Tách đối tượng giúp lưu được hạn, chủ thể và kết quả chuyển mà không tạo nhầm lượt khám hay nghĩa vụ tài chính.
2. Hạn là mốc hiệu lực đã công bố, còn tác vụ nền chỉ ghi nhận và thông báo. Phụ thuộc thời điểm tác vụ chạy sẽ làm mỗi kênh áp dụng hạn khác nhau, gây che suất hoặc cấp trùng khi suất cũ đã được cấp lại.
3. H giảm đúng lượng đã giữ, B tăng đúng lượng đó trong cùng quyết định; tổng H+B không đổi nếu không có thay đổi nguồn lực khác. Đếm cả hai hoặc nhả trước rồi tạo sau đều phá quy tắc phân bổ.
4. Không. Đây là truy hồi kết quả cũ: tra liên kết và trả đúng lịch đã tạo, không tạo mới hay nhả suất. Chỉ yêu cầu chưa có kết quả chuyển hợp lệ mới phải bị từ chối tạo lịch từ giữ chỗ đã hết hạn.
5. Bằng chứng thu từ người bệnh xác nhận dòng tiền đó, không xác nhận quyền lợi, phạm vi hay cam kết trả của bên khác. Cần trạng thái xác minh và nguồn xác nhận riêng cho mỗi bên để tránh ghi nhầm khoản dự kiến thành khoản chắc chắn.
6. Cần xác minh hai yêu cầu có thực sự trùng nhu cầu, chính sách cho phép giữ nào, người có thẩm quyền và từng giao dịch liên quan. Gộp định danh giữ truy vết mã cũ, không tự gộp lịch, triệt tiêu tiền hay cho phép sửa kết quả ngoài quy trình phiên bản có lưu vết.

</details>

## Checklist nghiệm thu

- [ ] Xác định được đơn vị giữ, lượng suất và tổ hợp nguồn lực cho từng dịch vụ; tổng phân bổ không vượt C ở mỗi nguồn lực/khoảng thời gian.
- [ ] Lưu mã yêu cầu, chủ thể thao tác/người sử dụng, mã giữ, thời điểm tạo/hết hạn, múi giờ và liên kết lịch riêng biệt.
- [ ] Kiểm thử trước hạn, đúng hạn và sau hạn theo nguồn thời gian quyết định; đúng hạn không tạo lịch mới từ giữ cũ.
- [ ] Khi tác vụ nền dừng, giữ quá hạn không còn trong H và không xác nhận được; nhãn muộn không làm kéo dài quyền.
- [ ] Hai kênh cùng xin suất cuối chỉ nhận một lần cấp thành công; nhật ký không từng báo thành công cho cả hai.
- [ ] Chuyển giữ thành lịch giữ nguyên tổng chiếm và tạo tối đa một lịch; gửi lại xác nhận sau mất phản hồi trả lịch cũ.
- [ ] Sự kiện hết hạn/nhả lặp không tăng A thêm lần nữa; sự kiện tới sau xác nhận không nhả phần lịch đang chiếm.
- [ ] Kiểm thử điểm khóa, thiếu một nguồn lực và giảm C gây thiếu hụt; không tự tăng C hoặc xóa lịch để khớp số.
- [ ] Tiền về muộn được ghi một lần, tách chưa phân bổ/hoàn chờ/hoàn thực tế; lịch không tự hồi sinh và không hoàn lẫn phân bổ lại cùng khoản.
- [ ] Tách phần người bệnh, bảo hiểm/bảo lãnh dự kiến với phần đã xác nhận; không suy nghĩa vụ thanh toán của bên khác từ khoản đã thu.
- [ ] Đối soát liên kết năng lực–giữ–lịch–tiền từ nguồn có thẩm quyền; có chủ sở hữu và bằng chứng đóng riêng từng sai lệch.
- [ ] Tra cứu/xác nhận/nhả giữ kiểm tra ủy quyền, không lộ danh tính người khác; gộp hồ sơ và sửa kết quả đi theo quyền cùng lưu vết riêng.

## 14. Kết luận vận hành

Một cơ chế giữ chỗ đúng phải trả lời được ba câu hỏi ở mọi thời điểm: **ai đang có quyền dùng phần năng lực nào, quyền đó còn tới khi nào, và bằng chứng nào cho thấy quyền đã chuyển hoặc chấm dứt?**

Giải phóng khi hết hạn không chỉ là một tác vụ chạy định kỳ. Đó là quy tắc hiệu lực được áp dụng ở mọi điểm cấp và xác nhận; tác vụ nền, đối soát, thông báo và xử lý tiền cùng hỗ trợ quy tắc ấy. Tách giữ chỗ khỏi lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch tài chính giúp cơ sở tránh cấp trùng, tránh che suất trống và giải thích được cho người bệnh khi một bước xảy ra muộn hoặc gặp lỗi.

## Tài liệu tham khảo

- [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): Tra khung khả dụng, trạng thái `free`, `busy`, `busy-tentative` và khả năng nhiều lịch dùng một khung; dùng để đối chiếu khái niệm, không xem `busy-tentative` là toàn bộ hợp đồng giữ chỗ có hạn.
- [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): Tra lịch nguồn lực, phối hợp nhiều nguồn lực và việc tách thông tin khả dụng khỏi chi tiết lịch hẹn để giới hạn tiết lộ dữ liệu.
- [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra quy trình tìm khả dụng, yêu cầu/xác nhận lịch và quan hệ với lượt tiếp nhận; một kết quả tra còn trống không bảo đảm đặt thành công.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra bản ghi kiểm toán, chủ thể, thời điểm và kết quả quyết định truy cập để thiết kế bằng chứng xử lý. Nhật ký kiểm toán không thay thế sổ phân bổ năng lực hay sổ tiền.

Các trang chính thức trên đã được mở đối chiếu khi biên soạn. Bài chọn phiên bản R4 để tham khảo nhất quán, không khẳng định đó là bản FHIR mới nhất. Thời hạn 5 phút, mốc khóa, mục tiêu cập nhật, quy tắc đúng hạn, giá và chính sách hoàn trong bài là giả định của CS-A; không phải yêu cầu bắt buộc do FHIR hay quy định pháp luật đặt ra.
