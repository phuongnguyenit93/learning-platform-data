# Khung giờ, thời lượng dự kiến và khoảng nghỉ giữa hai lịch

> **Trọng tâm:** Phân biệt giờ hẹn được công bố với toàn bộ khoảng chiếm dụng của nhân sự, phòng và thiết bị, bao gồm phần đệm theo từng nguồn lực. **Nguyên tắc cốt lõi:** Chỉ xác nhận lịch khi mọi khoảng chiếm dụng đều hợp lệ và được giữ nhất quán; không xóa đệm hoặc sửa thời gian thực tế để che xung đột.

## Mục tiêu học tập

- Phân biệt khung mở cửa, khung nhận lịch, lưới giờ bắt đầu và khoảng giữ nguồn lực.
- Tính khoảng phục vụ, khoảng giữ và xung đột theo quy ước nửa kín cho từng nguồn lực.
- Kiểm chứng ứng viên ở đầu ca, sát giờ nghỉ và cuối ca bằng dữ liệu lịch cụ thể.
- Thiết kế quy tắc giữ chỗ, xác nhận đồng thời, đổi lịch và áp dụng phiên bản thời lượng.
- Xác định bằng chứng, quyền truy cập và tác động khi hủy lịch đã thu tiền hoặc gộp hồ sơ trùng.
- Viết tiêu chí nghiệm thu tách lịch hẹn, lượt khám, chỉ định và kết quả, không hồi tố lịch sử khi sửa kết quả.

Trong vận hành cơ sở y tế, một lịch hẹn không chỉ chiếm thời gian gặp người bệnh. Nó có thể cần thời gian chuẩn bị, bàn giao, hoàn tất hồ sơ hoặc sắp xếp lại không gian trước lượt kế tiếp. Nếu hệ thống chỉ kiểm tra giờ bắt đầu, lịch có thể không trùng trên màn hình nhưng vẫn tranh chấp nhân sự, phòng hoặc thiết bị.

Bài học này tập trung vào cách phân tích khung giờ nhận lịch, thời lượng dự kiến và khoảng đệm giữa hai lịch trong miền nghiệp vụ y tế. Các thời lượng, nguồn lực và tình huống dưới đây đều là dữ liệu giả lập để kiểm chứng quy tắc hệ thống; không phải chuẩn thời gian chuyên môn, hướng dẫn chẩn đoán hay điều trị. Khi triển khai thực tế, đơn vị vận hành cùng người có thẩm quyền chuyên môn phải phê duyệt cấu hình phù hợp.

## 1. Đặt khung giờ vào đúng quy trình nghiệp vụ

Một quy trình tối giản có thể được nhìn như sau:

```mermaid
flowchart TD
    A["Cấu hình dịch vụ và nguồn lực"] --> B["Công bố khung giờ nhận lịch"]
    B --> C["Giữ chỗ tạm còn hạn"]
    C --> D["Xác nhận lịch hẹn"]
    C --> X["Hết hạn hoặc hủy: giải phóng giữ chỗ"]
    D --> E["Tiếp nhận và tạo hoặc liên kết lượt khám"]
    E --> F["Chỉ định dịch vụ"]
    F --> G["Kiểm tra lịch nguồn lực của dịch vụ phát sinh"]
    G --> H["Thực hiện và ghi nhận mốc thực tế"]
    H --> I["Kết quả có phiên bản"]
    I --> J["Viện phí, quyền lợi và đối chiếu"]
```

Các đối tượng trong chuỗi này không được dùng thay thế cho nhau:

| Đối tượng | Ý nghĩa trong bài toán năng lực phục vụ |
|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ. Một người có thể có nhiều lịch hẹn ở nhiều thời điểm. |
| Lịch hẹn | Cam kết hoặc yêu cầu phục vụ tại một thời điểm dự kiến, gắn với dịch vụ và các nguồn lực cần thiết. |
| Lượt khám | Phiên tiếp nhận, phục vụ thực tế; có thể phát sinh từ lịch hẹn hoặc tiếp nhận trực tiếp. |
| Chỉ định | Yêu cầu thực hiện một dịch vụ trong quy trình phục vụ. Chỉ định không mặc nhiên đồng nghĩa đã có lịch thực hiện. |
| Kết quả | Đầu ra sau khi thực hiện một chỉ định. Thời điểm trả kết quả không nhất thiết chiếm phòng khám hay thiết bị trong suốt thời gian chờ. |

Ví dụ: người bệnh NB-100 có lịch hẹn LH-001 lúc 08:00. Khi đến cơ sở, nhân viên tạo hoặc liên kết lượt khám LK-001. Nếu phát sinh một chỉ định cần thiết bị riêng, hệ thống phải kiểm tra năng lực của nguồn lực thực hiện chỉ định đó; không được giả định lịch hẹn ban đầu đã giữ mọi nguồn lực về sau.

Không nên khóa phòng từ khi đặt lịch đến khi trả kết quả chỉ vì cả hai thuộc cùng một lượt khám. Ngược lại, nếu có bước thực sự chiếm phòng trong thời gian chờ thì phải mô hình hóa rõ khoảng chiếm dụng ấy.

## 2. Phân biệt khung giờ, lưới giờ bắt đầu và khoảng chiếm dụng

### 2.1. Ba lớp thời gian khác nhau

**Khung giờ mở cửa** là khoảng cơ sở có hoạt động, chẳng hạn 07:30–17:30. Nó chưa chứng minh một dịch vụ cụ thể có thể nhận lịch trong toàn bộ khoảng đó.

**Khung giờ có thể nhận lịch** là phần thời gian thỏa đồng thời các điều kiện liên quan: dịch vụ được cung cấp, nhân sự phù hợp có ca làm, phòng và thiết bị sẵn sàng, không có ngoại lệ chặn lịch. Khung của dịch vụ có thể hẹp hơn khung mở cửa.

**Lưới giờ bắt đầu** quy định các mốc có thể đề xuất, chẳng hạn 08:00, 08:10, 08:20. Bước lưới 10 phút không có nghĩa mỗi lịch chỉ kéo dài 10 phút. Một dịch vụ kéo dài 20 phút và cần đệm sau 10 phút có thể chỉ nhận được hai lịch liên tiếp lúc 08:00 và 08:30, dù hệ thống xét ứng viên theo bước 10 phút.

Cần thống nhất điểm neo của lưới: tính từ 08:00 đầu ca, từ đầu từng khung hay theo các mốc tròn trên đồng hồ. Nếu đầu ca là 08:05 mà giao diện luôn làm tròn về 08:00, hệ thống có thể công bố sai mốc đầu tiên.

### 2.2. Thời lượng phục vụ và thời gian đệm

Với một lịch hẹn đơn giản:

- `S`: giờ bắt đầu phục vụ dự kiến.
- `D`: thời lượng phục vụ dự kiến.
- `E = S + D`: giờ kết thúc phục vụ dự kiến.
- `B_truoc`: thời gian chuẩn bị cần giữ trước `S`.
- `B_sau`: thời gian cần giữ sau `E` trước khi nguồn lực sẵn sàng trở lại.

Khoảng phục vụ và khoảng giữ nguồn lực là hai giá trị khác nhau:

```text
Khoảng phục vụ:       [S, E)
Khoảng giữ nguồn lực: [S - B_truoc, E + B_sau)

|--- Đệm trước ---|===== Phục vụ dự kiến =====|--- Đệm sau ---|
                  S                          E
```

Ví dụ giả lập: lịch hẹn bắt đầu 08:00, phục vụ 20 phút, không đệm trước, đệm sau 10 phút. Người bệnh được thông báo giờ hẹn 08:00 và thời lượng phục vụ dự kiến 20 phút; nguồn lực được giữ từ 08:00 đến 08:30. Không được trình bày 08:30 thành giờ kết thúc phục vụ nếu phần 08:20–08:30 chỉ là đệm nội bộ.

Nếu cơ sở yêu cầu người bệnh đến sớm để làm thủ tục, đây là một mốc hướng dẫn riêng. Việc đến sớm không tự động tạo đệm chiếm dụng bác sĩ, phòng hoặc thiết bị. Chỉ những bước thực sự dùng nguồn lực nào mới giữ nguồn lực đó.

### 2.3. Dùng quy ước khoảng nửa kín

Bài học dùng quy ước `[bắt đầu, kết thúc)`: có điểm bắt đầu, không bao gồm điểm kết thúc. Vì vậy, nguồn lực đang bị giữ đến 08:30 có thể bắt đầu phục vụ lịch mới lúc 08:30 nếu lịch mới không cần đệm trước.

Hai khoảng A và B chồng lấn khi:

```text
A.start < B.end AND B.start < A.end
```

Phải so sánh **khoảng giữ nguồn lực**, không chỉ khoảng phục vụ. So sánh bằng giờ bắt đầu giống nhau là không đủ: lịch 08:00–08:30 vẫn xung đột với lịch 08:20–08:50 dù hai giờ bắt đầu khác nhau.

Nếu B cần đệm trước 5 phút, giờ phục vụ B sớm nhất là 08:35 khi A giữ cùng nguồn lực đến 08:30. Đệm trước của B khi ấy bắt đầu đúng 08:30.

## 3. Tính sẵn sàng theo từng nguồn lực

### 3.1. Không lấy lịch trống của một người làm lịch trống của cả dịch vụ

Một dịch vụ có thể cần đồng thời một nhân sự, một phòng và một thiết bị. Với từng nguồn lực, hệ thống cần xét:

1. Khung làm việc hoặc hoạt động hiệu lực vào ngày phục vụ.
2. Phạm vi dịch vụ mà nguồn lực được phép tham gia.
3. Nghỉ giữa ca, nghỉ phép, bảo trì, khóa đột xuất hoặc ngoại lệ theo ngày.
4. Các khoảng đã giữ cho lịch khác.
5. Sức chứa tại cùng một thời điểm và các giới hạn công suất đã được duyệt.

Ứng viên chỉ hợp lệ khi toàn bộ khoảng cần giữ trên **mỗi** nguồn lực đều nằm trong thời gian nguồn lực đó khả dụng. Cơ sở còn mở cửa đến 12:00 không có nghĩa phòng nghỉ lúc 11:30 vẫn có thể bị giữ đến 11:40.

Khi có nhiều nguồn lực thay thế, chẳng hạn một trong hai phòng phù hợp, hệ thống được chọn một tổ hợp hợp lệ theo quy tắc phân bổ. Không cần tất cả các phòng thay thế đều trống, nhưng cần lưu chính xác tổ hợp đã được giữ. Không được chỉ hiển thị “có chỗ” rồi để bước xác nhận mới phát hiện không có tổ hợp nào đáp ứng đồng thời.

### 3.2. Khoảng đệm không nhất thiết giống nhau cho mọi nguồn lực

Giả sử dịch vụ DV-A phục vụ người bệnh từ 08:00 đến 08:20:

| Nguồn lực | Đệm trước | Đệm sau | Khoảng giữ giả lập |
|---|---:|---:|---|
| Nhân sự NS-01 | 0 phút | 5 phút | 08:00–08:25 |
| Phòng P-01 | 5 phút | 10 phút | 07:55–08:30 |
| Thiết bị TB-01 | 5 phút | 10 phút | 07:55–08:30 |

Nếu P-01 và TB-01 chỉ hoạt động từ 08:00, giờ hẹn 08:00 trong ví dụ này **không hợp lệ**, dù NS-01 sẵn sàng lúc 08:00. Giờ phục vụ sớm nhất theo điều kiện thời gian là 08:05; còn phải kiểm tra nó có thuộc lưới giờ bắt đầu đã công bố hay không.

Đệm chỉ khóa những nguồn lực được chỉ rõ. Nếu đệm sau phục vụ riêng cho phòng, không được vô tình chặn cả nhân sự khi nghiệp vụ cho phép người đó chuyển sang phòng khác. Tuy nhiên, việc chuyển phòng có thể cần khoảng di chuyển hoặc bàn giao riêng nếu cơ sở đã quy định. Không được suy ra bằng cách tự đặt thời gian chuyên môn.

### 3.3. Đệm cộng dồn hay đệm dùng chung?

Cần thống nhất một trong các cách biểu diễn sau cho từng quy tắc:

- **Đệm độc lập:** A cần 10 phút sau, B cần 5 phút trước trên cùng nguồn lực. Khoảng cách giữa giờ kết thúc phục vụ A và giờ bắt đầu phục vụ B tối thiểu là 15 phút, vì hai khoảng chiếm dụng không được chồng lên nhau.
- **Khoảng chuyển tiếp dùng chung:** cơ sở định nghĩa một công việc chuyển tiếp duy nhất giữa hai loại dịch vụ. Hệ thống áp dụng quy tắc chuyển tiếp đã duyệt một lần, thay vì tự cộng hai bản ghi cùng mô tả một công việc.

Không được tự chọn lấy số lớn nhất hoặc cộng tất cả các trường chỉ để “cho an toàn”. Cách tính phải phản ánh việc gì đang diễn ra, ai thực hiện và nguồn lực nào bị chiếm. Trong phần tình huống bên dưới, chỉ dùng **đệm sau 10 phút, đệm trước bằng 0** nên không phát sinh cách hiểu kép này.

## 4. Định nghĩa thời lượng dự kiến và quản lý thay đổi cấu hình

### 4.1. Thời lượng dự kiến là dữ liệu lập kế hoạch

Thời lượng dự kiến không bảo đảm mọi lượt thực tế kết thúc đúng giờ. Nó phải được xác định theo dịch vụ và điều kiện đặt lịch được cơ sở chấp thuận. Nếu có biến thể, cần dùng tiêu chí rõ ràng, chẳng hạn gói dịch vụ hoặc quy trình tiếp nhận lần đầu đã được định nghĩa, không để nhân viên chọn tùy ý nhằm lấp một khoảng trống.

Một cấu hình nên trả lời được:

| Thuộc tính | Câu hỏi cần chốt |
|---|---|
| Dịch vụ, biến thể | Đặt lịch cho dịch vụ nào? Biến thể nào làm thay đổi thời lượng? |
| Thời lượng dự kiến | Bao nhiêu phút? Có được sửa cho từng lịch không và ai được sửa? |
| Đệm theo nguồn lực | Khóa nguồn lực nào trước hoặc sau phục vụ? |
| Lưới giờ bắt đầu | Bước bao nhiêu phút, neo ở đâu? |
| Khung hoạt động | Ngày nào, ca nào, loại trừ ngoại lệ nào? |
| Hiệu lực và phiên bản | Cấu hình bắt đầu áp dụng từ khi nào? |
| Thời hạn đặt lịch | Nhận trước bao lâu, ngừng nhận trước giờ phục vụ bao lâu? |
| Giới hạn đặt đồng thời | Một nguồn lực nhận tối đa bao nhiêu lịch ở cùng thời điểm? |
| Ngoại lệ được duyệt | Ai có quyền cho phép và cần lưu lý do gì? |

Các giới hạn phải có đơn vị thống nhất. “Thời lượng 20” không rõ nghĩa nếu một nơi hiểu phút, nơi khác hiểu số ô 5 phút.

### 4.2. Chốt cấu hình tại thời điểm xác nhận

Lịch đã xác nhận nên lưu bản chụp thời lượng, đệm và phiên bản quy tắc được dùng khi đặt. Ví dụ, phiên bản V1 dùng `D = 20`, `B_sau = 10`. Khi V2 đổi thành `D = 25`, hệ thống không được âm thầm kéo dài tất cả lịch cũ thêm 5 phút.

Việc áp dụng thay đổi cho các lịch tương lai đã xác nhận phải là một quy trình có kiểm tra tác động:

1. Xác định các lịch và khoảng giữ nguồn lực bị ảnh hưởng.
2. Tính lại xung đột, số chỗ còn lại và các chuỗi lịch liên quan.
3. Người có quyền quyết định giữ bản cũ, điều chỉnh nguồn lực hoặc đề xuất dời lịch.
4. Nếu thay đổi giờ hẹn hay cam kết với người bệnh, thực hiện thông báo và xác nhận theo chính sách cơ sở.
5. Lưu trước/sau, lý do, người duyệt và thời điểm thay đổi.

Không sửa lịch sử thời gian dự kiến để làm cho số liệu thực tế trông đúng kế hoạch.

### 4.3. Dữ liệu tối thiểu cần liên kết

Không nhất thiết tất cả thuộc tính nằm trong một bảng, nhưng mô hình phải truy ra được:

```text
LichHen
  ma_lich, ma_nguoi_benh, ma_dich_vu, trang_thai
  bat_dau_du_kien, ket_thuc_du_kien, mui_gio_co_so
  phien_ban_quy_tac, thoi_luong_chot, phien_ban_ban_ghi

GiuNguonLuc
  ma_lich, ma_nguon_luc
  giu_tu, giu_den, so_don_vi_su_dung
  trang_thai_giu, het_han_giu_neu_co

ThucTePhucVu
  ma_luot_kham_hoac_lan_thuc_hien
  bat_dau_thuc_te, ket_thuc_thuc_te, nguon_luc_thuc_te

NhatKyThayDoi
  doi_tuong, gia_tri_truoc, gia_tri_sau, nguoi_thao_tac
  thoi_diem, ly_do, nguoi_duyet_neu_can
```

Giờ dự kiến và giờ thực tế cần tồn tại song song. Nếu lịch hẹn liên quan nhiều chặng, mỗi chặng có khoảng chiếm dụng riêng; không kéo một khoảng chung bao phủ tất cả chặng nếu nguồn lực ở giữa thực sự được giải phóng.

Đối với ví dụ ở Việt Nam, có thể hiển thị theo `Asia/Ho_Chi_Minh`. Hệ thống vẫn cần lưu thời điểm và múi giờ rõ ràng, có ngày tháng đầy đủ, tránh coi chuỗi “08:00” là đủ để xác định một lịch. Ca qua nửa đêm phải có ngày kết thúc tương ứng, không được tính thời lượng âm.

## 5. Quy tắc xét và giữ một lịch hẹn

### 5.1. Các điều kiện không thể bỏ qua

Một yêu cầu đặt lịch được chấp nhận khi đáp ứng đồng thời:

- Dịch vụ còn hiệu lực và được phép nhận lịch tại cơ sở đó.
- Thời điểm phục vụ nằm trong hạn nhận lịch và lưới giờ bắt đầu đã cấu hình.
- Toàn bộ khoảng giữ của từng nguồn lực nằm trong ca khả dụng, không đè lên giờ nghỉ hoặc khóa ngoại lệ.
- Không vượt năng lực nguồn lực trong bất kỳ đoạn thời gian nào của khoảng giữ.
- Không gây xung đột hành trình của cùng người bệnh theo quy tắc đã định nghĩa.
- Người thực hiện có quyền đặt lịch hoặc sử dụng ngoại lệ tương ứng.

Không chỉ cần `S < giờ đóng cửa`. Điều kiện đúng là cả điểm đầu và điểm cuối của khoảng giữ nằm trong một đoạn khả dụng liên tục. Hai khung 08:00–09:30 và 09:45–11:00 không thể ghép thành một khung 08:00–11:00 để nhận lịch xuyên qua giờ nghỉ.

### 5.2. Kiểm tra theo trạng thái

| Trạng thái nghiệp vụ | Có giữ năng lực không? |
|---|---|
| Yêu cầu mới, chưa giữ chỗ | Chưa giữ, trừ khi cơ sở có quy tắc khác được mô tả rõ. |
| Giữ chỗ tạm còn hạn | Có giữ; phải có thời điểm hết hạn và cơ chế giải phóng. |
| Đã xác nhận | Có giữ các khoảng đã chốt. |
| Đã tiếp nhận hoặc đang phục vụ | Có chiếm dụng theo trạng thái vận hành; cần theo dõi cả diễn biến thực tế. |
| Đã hủy | Giải phóng phần năng lực tương lai theo quy tắc hủy và trạng thái thực hiện. |
| Không đến | Chỉ giải phóng khi đạt điều kiện nghiệp vụ đã duyệt, không chỉ vì đã qua giờ hẹn. |
| Hoàn tất | Lưu lịch sử; nguồn lực được mở lại khi các bước và khoảng đệm liên quan thực sự kết thúc. |

Thanh toán là chiều trạng thái khác. “Chưa thu tiền” không mặc nhiên là “không giữ chỗ”, và “đã thu tiền” không được cho phép đặt chồng lịch. Cần ghi rõ gói dịch vụ nào yêu cầu thanh toán để xác nhận, giữ chỗ tạm được bao lâu và xử lý thế nào khi thanh toán hoàn tất đúng lúc giữ chỗ đã hết hạn.

Nếu hủy dịch vụ đã thu tiền, việc giải phóng lịch và việc hoàn/đối trừ tiền phải liên kết nhưng không đánh đồng. Có thể đã hủy lịch thành công, còn hồ sơ hoàn tiền đang chờ duyệt. Viện phí cần xác định phần người bệnh, bên bảo hiểm hoặc bên bảo lãnh chịu theo quyền lợi đã được xác minh; tranh chấp năng lực không tự tạo thêm khoản phải thu cho một bên.

### 5.3. Kiểm tra và ghi giữ phải là một hành động nhất quán

Hai nhân viên có thể cùng thấy 08:30 còn trống. Nếu cả hai chỉ đọc lịch rồi ghi riêng rẽ, cả hai yêu cầu có thể được xác nhận.

```mermaid
flowchart TD
    A["Nhận yêu cầu có khóa chống gửi lặp"] --> B{"Đã xử lý cùng yêu cầu?"}
    B -->|Có| C["Trả kết quả đã lưu, không tạo lịch mới"]
    B -->|Chưa| D["Tính khoảng giữ theo cấu hình và nguồn lực"]
    D --> E["Bắt đầu đơn vị xử lý nhất quán; đọc lại tính sẵn sàng"]
    E --> F{"Đạt ca, ngoại lệ, sức chứa và xung đột?"}
    F -->|Có| G["Ghi giữ nguồn lực và lịch hẹn cùng nhau"]
    G --> H["Hoàn tất; trả mã lịch và các mốc đã chốt"]
    F -->|Không| I["Không lưu thay đổi dở dang hoặc giữ chỗ mồ côi"]
    I --> J["Trả lý do và đề xuất ứng viên khác"]
```

Đây là yêu cầu nghiệp vụ về tính nhất quán; giải pháp kỹ thuật có thể khác nhau. Tiêu chí bắt buộc là không có hai giao dịch cùng xác nhận vượt năng lực. Yêu cầu gửi lại do mất mạng phải trả về lịch đã tạo hoặc kết quả phù hợp, không tạo thêm một lịch giống hệt.

Với nguồn lực có sức chứa lớn hơn một, không thể chỉ kiểm tra “có lịch chồng lấn hay không”. Phải cộng số đơn vị sử dụng đồng thời trên từng đoạn giao nhau và bảo đảm tổng không vượt sức chứa. Việc cho phép một số nguồn lực nhận nhiều người không có nghĩa mọi nhân sự, phòng và thiết bị trong tổ hợp đều có cùng sức chứa đó.

## 6. Ví dụ hoàn chỉnh: tìm và xác nhận giờ hẹn hợp lệ

### 6.1. Dữ kiện

Cơ sở giả lập CS-01 phục vụ một dịch vụ DV-01 vào một ngày làm việc theo giờ Việt Nam:

- NS-01 và P-01 cùng khả dụng từ 08:00 đến 11:00.
- Cả hai cùng nghỉ 09:30–09:45. Hai đoạn khả dụng liên tục là 08:00–09:30 và 09:45–11:00.
- Mỗi nguồn lực có sức chứa một; mỗi lịch cần đồng thời NS-01 và P-01.
- Thời lượng dự kiến `D = 20 phút`, đệm trước `0`, đệm sau `10 phút` trên cả hai nguồn lực.
- Lưới giờ bắt đầu bước 5 phút, neo tại 08:00.
- Không cho phép khoảng giữ vượt ca hoặc lấn giờ nghỉ; không có ngoại lệ đặt vượt năng lực.
- Hai lịch đã xác nhận: LH-A bắt đầu 08:00, LH-B bắt đầu 08:30.
- Chưa có giữ chỗ tạm hay giới hạn hành trình người bệnh ảnh hưởng các ứng viên đang xét.

| Lịch có sẵn | Phục vụ dự kiến | Giữ NS-01 và P-01 |
|---|---|---|
| LH-A | 08:00–08:20 | 08:00–08:30 |
| LH-B | 08:30–08:50 | 08:30–09:00 |

### 6.2. Thử các ứng viên

| Giờ phục vụ ứng viên | Khoảng giữ | Kết quả | Giải thích |
|---|---|---|---|
| 08:20 | 08:20–08:50 | Từ chối | Đè đệm sau LH-A và khoảng giữ LH-B. |
| 08:55 | 08:55–09:25 | Từ chối | Đè đệm sau LH-B đến 09:00. |
| 09:00 | 09:00–09:30 | Chấp nhận | Kết thúc giữ đúng lúc nghỉ bắt đầu. |
| 09:05 | 09:05–09:35 | Từ chối | Phục vụ kết thúc 09:25 nhưng đệm sau lấn giờ nghỉ. |
| 09:30 | 09:30–10:00 | Từ chối | Bắt đầu trong giờ nghỉ. |
| 09:45 | 09:45–10:15 | Chấp nhận | Nằm trọn trong đoạn khả dụng sau nghỉ. |
| 10:30 | 10:30–11:00 | Chấp nhận | Khoảng giữ kết thúc đúng cuối ca. |
| 10:35 | 10:35–11:05 | Từ chối | Khoảng giữ vượt cuối ca 5 phút. |

Các kết quả “chấp nhận” là những phương án xét **độc lập trên cùng ảnh chụp lịch ban đầu**, không phải tất cả đã được đặt. Sau mỗi lần đặt thành công, phải kiểm tra lại mọi ứng viên còn lại.

Ví dụ, sau khi xác nhận lịch 09:45–10:05 và giữ đến 10:15, ứng viên bắt đầu 10:00 không còn hợp lệ dù ban đầu chưa có lịch ở khu vực này.

### 6.3. Tính số lịch tối đa trong ca này

Trong tình huống đơn giản, mọi lịch đều giữ cùng hai nguồn lực trong `20 + 10 = 30 phút`. Không có đệm trước, không có quy tắc chuyển tiếp riêng và mỗi đoạn được xếp kín từ đầu:

```text
Đoạn 08:00–09:30: 90 phút → floor(90 / 30) = 3 lịch
Đoạn 09:45–11:00: 75 phút → floor(75 / 30) = 2 lịch
Tổng năng lực lý thuyết theo giả định: 5 lịch
```

Một cách xếp đạt được là: **08:00, 08:30, 09:00, 09:45, 10:15**. Khoảng giữ cuối cùng kết thúc 10:45; còn dư 15 phút, không đủ cho một lịch mới. Hai lịch đã có chiếm hai chỗ, nên với cách xếp này có thể bổ sung ba lịch.

Nếu cộng 90 và 75 thành 165 phút rồi chia 30, tình cờ vẫn ra 5 trong ví dụ này. Tuy nhiên, cách làm đó không bảo đảm đúng. Chẳng hạn, hai đoạn độc lập dài 45 phút chỉ chứa được một lịch 30 phút mỗi đoạn, tổng hai lịch, không phải `floor(90 / 30) = 3`. Phần dư hai bên giờ nghỉ không thể ghép lại thành một khoảng phục vụ liên tục.

Công thức chia nguyên không phải thuật toán chung cho mọi lịch. Khi thời lượng khác nhau, có đệm trước, nguồn lực nhiều loại hoặc lưới giờ bắt đầu không khớp đầu đoạn, cần dựng các ứng viên và kiểm tra tổ hợp thực sự khả thi.

### 6.4. Sản phẩm đầu ra đầu-cuối cho yêu cầu REQ-C01

Giữ nguyên cấu hình CS-01 và hai lịch LH-A, LH-B ở trên. Bổ sung ngày giả lập **09/04/2030**, múi giờ `Asia/Ho_Chi_Minh`, phiên bản quy tắc **V1**, người bệnh **NB-300**, yêu cầu **REQ-C01** xin giờ phục vụ 09:00. Nhân viên đặt lịch **NV-01** có quyền tạo lịch nhưng không có quyền sửa thời lượng chuẩn. Các ứng viên trong mục 6.2 chưa được đặt thêm.

Bộ quy tắc bàn giao cho nhóm phát triển và kiểm thử:

| Mã | Quy tắc quyết định | Đầu ra kiểm chứng |
|---|---|---|
| QT-01 | Dùng V1: phục vụ 20 phút, đệm sau 10 phút trên NS-01 và P-01; bước lưới 5 phút neo 08:00. | 09:00 thuộc lưới; phục vụ 09:00–09:20; giữ cả hai nguồn lực 09:00–09:30. |
| QT-02 | Mỗi khoảng giữ phải nằm trọn trong một đoạn khả dụng liên tục và không vượt sức chứa một. | Không chồng LH-A, LH-B; kết thúc đúng 09:30 nên không lấn giờ nghỉ. |
| QT-03 | Đọc lại và ghi giữ NS-01, P-01 cùng lịch trong một đơn vị xử lý nhất quán; không ghi nửa tổ hợp. | Hoặc có LH-C và đủ hai bản ghi giữ, hoặc không có thay đổi dở dang. |
| QT-04 | Khóa REQ-C01 nhận diện cùng yêu cầu, gắn với nội dung yêu cầu; không coi nội dung khác là cùng một lần gửi. | Gửi lại cùng yêu cầu trả LH-C; nếu tái dùng khóa với nội dung khác thì báo xung đột yêu cầu. |
| QT-05 | Chốt bản chụp V1 và lưu người thao tác; không tạo sẵn lượt khám, chỉ định hay kết quả chỉ vì lịch được xác nhận. | LH-C liên kết NB-300; các đối tượng thực hiện chỉ được tạo theo bước nghiệp vụ tương ứng. |

**Kết quả sau lần xác nhận thành công:**

| Đối tượng | Giá trị đã chốt |
|---|---|
| Lịch hẹn | LH-C, NB-300, DV-01, trạng thái Đã xác nhận, ngày 09/04/2030 |
| Mốc cho người bệnh | Bắt đầu 09:00, kết thúc phục vụ dự kiến 09:20, múi giờ Asia/Ho_Chi_Minh |
| Bản chụp cấu hình | V1, thời lượng 20 phút, đệm trước 0, đệm sau 10 phút |
| Giữ nguồn lực | Hai bản ghi cho NS-01 và P-01, mỗi bản ghi giữ [09:00, 09:30), sử dụng một đơn vị |
| Kiểm soát | REQ-C01 liên kết LH-C; nhật ký tạo có NV-01, thời điểm hệ thống và phiên bản bản ghi |
| Năng lực còn lại | Với cách xếp kín ở mục 6.3, còn có thể bổ sung hai lịch 09:45 và 10:15, phải kiểm tra lại khi thực sự đặt. |

Khi NB-300 đến, nhân viên tiếp nhận tạo hoặc liên kết **LK-C** với LH-C và ghi mốc đến thực tế; giờ hẹn đã chốt không bị ghi đè bằng giờ đến. Chỉ định phát sinh sau đó có mã riêng và được kiểm tra nguồn lực riêng nếu cần. Thời điểm trả hoặc sửa kết quả của chỉ định không kéo dài khoảng giữ LH-C. Nhánh này chưa có yêu cầu thu tiền nên kết quả xác nhận lịch không khẳng định đã thu, được bảo hiểm chấp thuận hay hoàn tất phục vụ.

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** hai lịch gốc và V1, **When** NV-01 xác nhận REQ-C01 lúc phục vụ 09:00, **Then** tạo đúng LH-C với hai khoảng giữ [09:00, 09:30) và thông báo kết thúc phục vụ dự kiến 09:20.
2. **Given** LH-C đã tạo nhưng phản hồi bị mất, **When** gửi lại nguyên REQ-C01, **Then** trả LH-C, số lịch mới vẫn là một và số bản ghi giữ vẫn là hai.
3. **Given** hai yêu cầu khác nhau cùng xin NS-01, P-01 lúc 09:00, **When** cả hai hoàn tất xử lý, **Then** tối đa một lịch được xác nhận; yêu cầu thua không giữ lại riêng một nguồn lực và không được xem danh tính người đang chiếm chỗ.
4. **Given** ảnh chụp gốc và yêu cầu mới lúc 09:05, **When** tính khoảng giữ [09:05, 09:35), **Then** từ chối do lấn giờ nghỉ, không tự rút đệm xuống 5 phút và không ghi lịch xác nhận.

**Vì sao chọn thiết kế này?**

- Tách giờ phục vụ và giờ giữ giúp không hứa sai với người bệnh, đồng thời vẫn bảo vệ đệm vận hành của cả phòng lẫn nhân sự.
- Bản chụp V1 giữ được căn cứ của lịch đã xác nhận khi cấu hình đổi; việc thay đổi lịch cũ cần đánh giá tác động thay vì tính lại âm thầm.
- Ghi nhất quán cả tổ hợp xử lý được tranh chấp đồng thời; khóa yêu cầu xử lý riêng lỗi gửi lặp. Hai cơ chế giải quyết hai nguyên nhân khác nhau, không thay thế nhau.
- Tách lịch hẹn khỏi lượt khám, khoản thu và kết quả tránh tạo dữ liệu thực hiện hoặc tài chính chưa xảy ra chỉ để hoàn tất đặt lịch.

**Ngoại lệ cuối ca:** nếu yêu cầu xin 10:35, phục vụ kết thúc 10:55 nhưng khoảng giữ kết thúc 11:05, nên phải từ chối. Điều phối có thể tìm nguồn lực hoặc giờ khác đã được phép, không có quyền mặc định bỏ đệm; nếu tạo cấu hình ngoại lệ phải được phê duyệt, kiểm tra lại tác động và lưu vết.

## 7. Xử lý khi vận hành lệch khỏi dự kiến

### 7.1. Người bệnh đến muộn hoặc phục vụ kéo dài

Cần phân biệt ba thời điểm: giờ hẹn, giờ người bệnh được tiếp nhận và giờ bắt đầu phục vụ thực tế. Chỉ nhìn thời điểm tiếp nhận không đủ để kết luận lịch sau sẽ đúng giờ.

Nếu lượt đang phục vụ kéo dài qua khoảng đã giữ, hệ thống cần hiển thị xung đột dự báo và cho người được phân quyền xử lý. Các lựa chọn nghiệp vụ có thể gồm đổi nguồn lực tương đương được phép, điều chỉnh giờ hoặc liên hệ xác nhận lại lịch bị ảnh hưởng. Không tự động cắt ngắn thời gian phục vụ thực tế hay xóa đệm để làm mất cảnh báo.

Nếu cơ sở có chính sách nhận muộn hoặc giải phóng chỗ khi không đến, phải có ngưỡng và người chịu trách nhiệm rõ ràng. Chỗ trống dự báo không được công bố cho người khác khi lượt cũ vẫn còn quyền sử dụng theo chính sách.

### 7.2. Đổi lịch hoặc đổi nguồn lực

Đổi từ 09:00 sang 09:45 cần kiểm tra lịch mới cùng toàn bộ đệm, không chỉ đổi nhãn giờ trên lịch cũ. Quy trình nên bảo đảm một trong hai kết quả nhất quán:

- Đổi thành công: giữ được phương án mới, giải phóng phương án cũ, lưu vết và xử lý thông báo liên quan.
- Đổi thất bại: lịch cũ vẫn còn hiệu lực, không mất chỗ chỉ vì phương án mới vừa bị người khác đặt.

Nếu một nguồn lực bị khóa đột xuất, trạng thái lịch phải phản ánh “cần xử lý” hoặc trạng thái tương đương, không thể vẫn coi toàn bộ là lịch thực hiện bình thường. Với lịch cần nhiều nguồn lực, đổi một nguồn lực không được làm mất các giữ chỗ còn lại ngoài ý muốn.

### 7.3. Hồ sơ trùng và thông tin trả kết quả

Gộp hai hồ sơ người bệnh trùng không được tự gộp hoặc xóa các lịch hẹn. Sau gộp, cần rà soát xung đột hành trình vì hai lịch từng mang hai mã người bệnh có thể thực chất thuộc cùng một người. Các mã lịch, lượt khám và nguồn gốc thay đổi phải còn truy vết được.

Tương tự, điều chỉnh một kết quả phải có phiên bản và lưu vết theo quy trình kết quả. Không được hồi tố thời gian thực hiện hay đệm đã ghi nhận chỉ vì kết quả được sửa hoặc trả lại vào ngày khác. Nếu cần thực hiện lại một dịch vụ, đó là nhu cầu năng lực mới phải được xét lịch theo quy định, không phải kéo dài vô hạn lịch cũ.

## 8. Quyền truy cập và bằng chứng kiểm soát

Lịch phục vụ là dữ liệu vận hành gắn với thông tin người bệnh. Màn hình tìm chỗ trống chỉ cần công bố thời gian và nguồn lực phù hợp, không cần tiết lộ tên hay dịch vụ nhạy cảm của người đang chiếm lịch.

Một cách phân quyền nghiệp vụ có thể gồm:

| Vai trò | Quyền liên quan cần xác định |
|---|---|
| Nhân viên đặt lịch | Xem chỗ trống, tạo và đổi lịch trong phạm vi được giao; không tự sửa thời lượng chuẩn. |
| Điều phối | Xử lý xung đột, phân bổ nguồn lực, duyệt một số ngoại lệ theo thẩm quyền. |
| Quản trị cấu hình | Quản lý ca, thời lượng và đệm có phiên bản; không dùng quyền này để sửa lịch sử không có dấu vết. |
| Nhân sự thực hiện | Xem lịch được phân công, cập nhật mốc thực tế và trạng thái theo quyền. |
| Thu ngân, đối soát | Xem dữ liệu cần cho khoản thu, hoàn/đối trừ và phần từng bên chịu; không mặc nhiên xem toàn bộ hồ sơ chuyên môn. |
| Người bệnh | Xem lịch của mình, đề nghị đổi hoặc hủy theo chính sách, không xem lịch danh tính của người khác. |

Cần ghi nhật ký khi thay đổi thời lượng cho một lịch, bỏ qua cảnh báo, sửa giờ thực tế, hủy giữ nguồn lực hoặc thay đổi ca có lịch đã xác nhận. Nhật ký cần cho biết người thao tác, giá trị trước/sau, lý do, thời điểm và phê duyệt nếu có. Chỉ lưu dòng “đã cập nhật” không đủ để giải thích vì sao hai lịch bị chồng lên nhau.

Thông báo lỗi nên hỗ trợ xử lý mà không lộ thông tin người khác, ví dụ: “Nguồn lực không còn trống cho toàn bộ khoảng 09:00–09:30. Vui lòng chọn lại giờ.” Người có thẩm quyền có thể được xem chi tiết xung đột trong màn hình nội bộ riêng.

## 9. Bằng chứng kiểm chứng và đo lường

Không chỉ kiểm tra thông báo trên giao diện. Với mỗi ca, cần đối chiếu mã lịch, trạng thái, giờ dự kiến, các khoảng giữ theo nguồn lực và nhật ký. Với ca đồng thời, kiểm tra trạng thái sau khi cả hai yêu cầu đã hoàn tất. Với ca gửi lặp, kiểm tra chỉ có một lịch được tạo. Với ca hủy đã thu tiền, kiểm tra riêng năng lực được giải phóng và hồ sơ hoàn/đối trừ, không lấy thành công của một nhánh làm bằng chứng cho nhánh còn lại.

Các chỉ số theo dõi sau vận hành có thể gồm tỷ lệ lịch xung đột, mức sử dụng khoảng khả dụng, chênh lệch thời lượng thực tế so với dự kiến, số lần đổi lịch do thiếu nguồn lực và thời gian giải phóng giữ chỗ quá hạn. Khi tính mức sử dụng, cần nói rõ tử số gồm thời gian phục vụ hay toàn bộ thời gian giữ; không trộn hai cách tính rồi so sánh trực tiếp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ cấm hai lịch có cùng giờ bắt đầu. | Bỏ qua độ dài khoảng giữ; 08:00 và 08:20 vẫn tranh chấp dù khác giờ bắt đầu. | So sánh từng khoảng giữ bằng `A.start < B.end AND B.start < A.end`, theo từng nguồn lực và sức chứa. |
| Cho nhận 09:10 vì phục vụ xong 09:30. | Đánh đồng kết thúc phục vụ với sẵn sàng; đệm kéo đến 09:40 và lấn nghỉ. | Tính thêm đệm; với V1 từ chối 09:10, không tự giảm đệm để vừa khung. |
| Coi bước lưới 5 phút là thời lượng một lịch. | Sinh quá nhiều chỗ “trống” và hứa quá năng lực. | Lưới chỉ tạo mốc ứng viên; mỗi ứng viên vẫn giữ 30 phút trong CS-01. |
| Nhân sự trống nên xác nhận mà không giữ phòng. | Kiểm tra một phần tổ hợp; lịch đã hứa nhưng không có phòng cùng giờ. | Kiểm tra và ghi toàn bộ nguồn lực bắt buộc nhất quán; thiếu một nguồn lực thì không xác nhận. |
| Cộng phút trống ở hai bên giờ nghỉ rồi chia một lần. | Ghép phần dư không liên tục thành một chỗ không thể thực hiện. | Xét từng đoạn liên tục và khả năng xếp thật; hai đoạn 45 phút chỉ chứa hai lịch 30 phút. |
| Áp V2 cho lịch cũ bằng cách ghi đè thời lượng. | Mất căn cứ V1 và gây chồng lịch mà người điều phối không biết. | Giữ bản chụp, lập danh sách tác động, kiểm tra lại và chỉ thay lịch theo quyết định có lưu vết. |
| Đọc chỗ trống rồi ghi lịch riêng, hoặc gửi lặp tạo mã mới. | Hai kiểu lỗi khác nhau đều làm vượt chỗ hoặc sinh lịch trùng. | Kiểm tra–ghi nhất quán để chặn tranh chấp; khóa yêu cầu để lần gửi lại trả cùng mã lịch. |
| Hủy lịch là xóa luôn khoản thu, hoặc gộp hồ sơ là tự xóa lịch trùng. | Đánh đồng đối tượng nghiệp vụ, mất bằng chứng đối soát và lịch sử. | Hủy/giải phóng riêng với hoàn/đối trừ; gộp định danh nhưng giữ mã lịch và chuyển xung đột cho người có quyền xử lý. |

## Bài thực hành

Dùng nguyên dữ kiện CS-01 và cấu hình V1 ở mục 6. Mỗi bài xét **độc lập** từ hai lịch ban đầu LH-A và LH-B, trừ dữ kiện bổ sung nói rõ khác đi; không mang lịch đã đặt ở bài trước sang bài sau. Đầu ra mỗi bài phải có quyết định, lý do và dữ liệu/bằng chứng cần đối chiếu. Các con số thời gian, nguồn lực và tài chính đều giả lập, không phải thời lượng chuyên môn, bảng giá hay quy tắc quyền lợi thực tế.

1. **Khoảng giữ sát giờ nghỉ:** Một nhân viên đề nghị nhận lịch 09:10 vì phục vụ kết thúc đúng 09:30. Lập bảng giờ bắt đầu, kết thúc phục vụ, kết thúc giữ của từng nguồn lực và quyết định chấp nhận/từ chối.
2. **Giữ chỗ tạm:** GT-01 giữ cả hai nguồn lực [09:00, 09:30), hết hạn tại 08:50 ngày phục vụ nếu chưa xác nhận; thời điểm kiểm tra từ 08:50 trở đi được coi là hết hạn. Người khác xin cùng giờ trước hạn, rồi thử lại khi hết hạn. Xác định hai kết quả mong đợi và bằng chứng cần có, kể cả khi thanh toán/xác nhận đua với hết hạn giữ chỗ.
3. **Xác nhận đồng thời:** Từ lịch gốc, hai nhân viên cùng xác nhận 09:45 cho hai yêu cầu khác nhau. Viết tiêu chí kết quả cuối chứng minh không vượt năng lực; nêu cần kiểm tra mã lịch, bản ghi giữ và nhật ký nào, thay vì chỉ nhìn màn hình thông báo thành công.
4. **Hủy đã thu tiền:** LH-B chưa thực hiện, đã thu người bệnh 300.000 đồng và ghi 200.000 đồng dự kiến bên bảo lãnh chịu; phần bên bảo lãnh chưa gửi yêu cầu thanh toán. Người có quyền duyệt hủy toàn bộ dịch vụ, không thu phí hủy; hoàn tiền cần phê duyệt riêng. Lập bảng thay đổi lịch, giữ nguồn lực, khoản thu, phần bên bảo lãnh và nhật ký ngay sau hủy; phân biệt với kết quả sau khi hoàn tiền thành công.
5. **Thay phiên bản thời lượng:** V2 tăng từ 20 lên 25 phút, đệm sau vẫn 10 phút. Tính khoảng phục vụ và giữ của lịch mới xin 09:00; quyết định có hợp lệ trước giờ nghỉ không. Liệt kê cách xử lý các lịch đã xác nhận theo V1 mà không âm thầm sửa cam kết cũ.
6. **Đổi lịch sát biên:** Với V1, thêm hai lịch mới 09:45 và 10:15. Lập bảng khoảng giữ để quyết định có thể cùng xác nhận không. Sau đó đề nghị đổi lịch thứ hai sang 10:10 trong khi lịch thứ nhất giữ nguyên: quyết định là gì và phải bảo toàn đối tượng nào khi đổi thất bại?
7. **Gộp hồ sơ và lưu vết kết quả:** NB-100 có LH-X 09:45–10:05 tại NS-X/P-X; NB-200 có LH-Y cùng giờ tại NS-Y/P-Y. Hai tổ hợp độc lập đều đủ năng lực nhưng hai hồ sơ đã được xác minh là cùng một người. Đồng thời KQ-01 phiên bản 1 thuộc CD-01/LK-01 hoàn tất ngày trước cần sửa lỗi hành chính, không thực hiện lại dịch vụ. Nêu cách rà soát LH-X/LH-Y sau gộp, những mã/liên kết không được xóa, tối thiểu năm thành phần lưu vết khi tạo phiên bản kết quả mới và có cần giữ nguồn lực mới hay không.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. **Từ chối.** Phục vụ [09:10, 09:30), giữ cả NS-01 và P-01 [09:10, 09:40), lấn giờ nghỉ 09:30–09:45. Bảng bằng chứng phải ghi cả đệm sau chứ không chỉ giờ kết thúc phục vụ.
2. **Trước hạn: không được xác nhận vượt giữ chỗ còn hiệu lực. Từ 08:50: chỉ có thể nhận nếu GT-01 vẫn chưa xác nhận, đã được giải phóng và toàn bộ điều kiện vẫn đạt.** Việc hết hạn phải nhất quán với xác nhận hoặc thanh toán đang diễn ra; kiểm tra trạng thái cuối, mốc hết hạn, mã yêu cầu, mã lịch và cả hai bản ghi giữ. Thanh toán đến muộn không tự hồi sinh chỗ đã được cấp cho người khác; cần chuyển xử lý theo chính sách. Sau giải phóng vẫn phải kiểm tra lại ca, sức chứa, quyền và xung đột, không dùng ảnh chụp lịch cũ làm bằng chứng còn chỗ.
3. **Tối đa một yêu cầu giữ được cùng tổ hợp tại 09:45.** Yêu cầu còn lại phải được từ chối hoặc chọn phương án khác; không có hai lịch xác nhận cùng chiếm nguồn lực sức chứa một. Sau khi cả hai hoàn tất, đối chiếu mã yêu cầu, mã lịch, trạng thái, các khoảng giữ [09:45, 10:15) và nhật ký. Yêu cầu thất bại không được để lại giữ riêng một phòng/nhân sự hoặc lịch xác nhận mồ côi. Điều này kiểm chứng kết quả nhất quán, không chỉ thứ tự phản hồi trên giao diện.
4. **Ngay sau hủy:** LH-B chuyển Đã hủy, giải phóng giữ [08:30, 09:00) theo quy tắc vì dịch vụ chưa thực hiện; giữ chứng từ đã thu 300.000 đồng, tạo đề nghị/nghĩa vụ hoàn 300.000 đồng ở trạng thái Chờ duyệt. Hủy phân bổ dự kiến 200.000 đồng cho bên bảo lãnh theo quy trình, không ghi thành nợ người bệnh và không “hoàn” khoản tiền chưa nhận. **Sau duyệt và chi thành công:** hồ sơ hoàn tham chiếu khoản thu, số tiền, người duyệt, thời điểm, bằng chứng chi và trạng thái hoàn tất. Nhật ký lưu lý do, người thao tác, giá trị trước–sau. Phần người bệnh đã nộp và phần bên bảo lãnh dự kiến phải được đối chiếu riêng; hủy lịch thành công không có nghĩa tiền đã được trả.
5. **Không hợp lệ cho lịch mới:** phục vụ [09:00, 09:25), giữ [09:00, 09:35), vượt vào giờ nghỉ. Lịch cũ giữ bản chụp V1 cho đến khi có quy trình điều chỉnh được duyệt: xác định lịch bị ảnh hưởng, tính lại xung đột, quyết định giữ bản cũ/đổi nguồn lực/đề xuất dời, xử lý thông báo và lưu trước–sau. Không tự kéo dài lịch cũ để khớp V2 vì sẽ tạo chồng lịch ngoài ý muốn.
6. **Có thể cùng xác nhận:** khoảng giữ lần lượt [09:45, 10:15) và [10:15, 10:45), không chồng theo quy ước nửa kín. Nếu lịch thứ hai bắt đầu 10:10, khoảng giữ [10:10, 10:40) chồng lịch thứ nhất 5 phút nên phải từ chối. Khi đổi thất bại, lịch thứ hai vẫn ở 10:15 với các giữ chỗ cũ, không giải phóng trước rồi làm mất chỗ. Mọi quyết định vẫn cần kiểm tra ảnh chụp hiện tại tại thời điểm xác nhận.
7. **Kiểm tra nguồn lực chưa đủ vì còn hành trình cùng người bệnh.** Giữ LH-X/LH-Y cùng nguồn gốc mã người bệnh cũ sau gộp, cảnh báo hai lịch đồng thời và chuyển người có quyền xác minh phương án đổi/hủy; không tự xóa một lịch hay tạo lượt khám trùng. KQ-01 tạo phiên bản 2 liên kết phiên bản 1, CD-01 và LK-01, lưu giá trị trước–sau, lý do sửa, người sửa, thời điểm, người duyệt theo quyền và thông tin phát hành lại nếu có. Phiên bản cũ còn truy vết. Sửa lỗi hành chính không thay mốc thực hiện, không kéo dài đệm lịch cũ và không tạo nhu cầu giữ nguồn lực mới; nếu thực sự thực hiện lại dịch vụ thì phải xét chỉ định/lịch mới theo quy định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giờ mở cửa đến 11:00 chưa đủ để cho đặt dịch vụ bắt đầu lúc 10:50?
2. Bước lưới, thời lượng phục vụ và thời lượng giữ khác nhau thế nào?
3. Hai khoảng [08:00, 08:30) và [08:30, 09:00) có chồng nhau không? Nếu lịch sau cần đệm trước 5 phút thì điều gì đổi?
4. Vì sao không luôn cộng đệm sau lịch trước với đệm trước lịch sau, cũng không luôn lấy số lớn hơn?
5. Một ô thời gian đang hiển thị “còn trống” có phải cam kết xác nhận thành công không?
6. Vì sao cần lưu cả giờ dự kiến, giờ thực tế và phiên bản cấu hình thay vì sửa chúng thành một giá trị?
7. Màn hình tra chỗ trống nên cho người bệnh khác biết gì khi một giờ đã bận? Vì sao?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Phải kiểm tra toàn bộ khoảng giữ của từng nguồn lực, không chỉ giờ bắt đầu hoặc khung cơ sở mở cửa. Chẳng hạn thời lượng 20 phút và đệm sau 10 phút khiến 10:50 giữ đến 11:20, vượt ca 11:00 trong CS-01.
2. Bước lưới tạo các mốc ứng viên; thời lượng phục vụ tạo khoảng tương tác dự kiến; thời lượng giữ bao gồm phần chiếm dụng trước/sau theo nguồn lực. Trong CS-01, lưới 5 phút không làm cho một lịch giữ 30 phút biến thành lịch 5 phút.
3. Không chồng nhau vì 08:30 không thuộc khoảng đầu. Nếu giờ phục vụ lịch sau vẫn là 08:30 và cần đệm trước 5 phút thì giữ bắt đầu 08:25, gây chồng 5 phút; muốn tránh xung đột cần phục vụ từ 08:35 trở đi, đồng thời kiểm tra lại lưới và ca.
4. Đệm độc lập có hai công việc thực sự nên phải bảo đảm đủ cả hai khoảng; một công việc chuyển tiếp dùng chung chỉ được tính theo quy tắc đã duyệt một lần. Cộng hay lấy lớn nhất chỉ từ tên trường có thể tính trùng công việc hoặc thiếu thời gian cần giữ.
5. Không. Dữ liệu có thể đã đổi, còn cần quyền đặt, nguồn lực khác và ràng buộc người bệnh. Phải kiểm tra lại và ghi giữ nhất quán tại xác nhận; [HL7 FHIR R5 Appointment](https://hl7.org/fhir/R5/appointment.html) cũng phân biệt kiểm tra khả dụng với hành động đặt lịch thực sự.
6. Ba loại dữ liệu trả lời ba câu hỏi khác nhau: đã hứa gì, thực tế xảy ra gì, theo quy tắc nào. Giữ chúng riêng giúp đánh giá lệch kế hoạch và truy vết thay đổi mà không sửa lịch sử để làm đẹp số liệu.
7. Chỉ cần trạng thái không còn chỗ và phương án thay thế phù hợp, không cần tên, hồ sơ hay dịch vụ nhạy cảm của người chiếm chỗ. Quyền xem chi tiết xung đột thuộc màn hình nội bộ có phân quyền; tra lịch trống không tạo quyền xem hồ sơ của người khác.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả bằng mã/liên kết riêng; không tạo đối tượng thực hiện sớm chỉ vì có lịch.
- [ ] Mọi mốc có ngày và múi giờ rõ ràng; thời lượng có đơn vị phút; ca qua nửa đêm có ngày kết thúc đúng.
- [ ] Lưới giờ bắt đầu có bước và điểm neo; giờ đề xuất thực sự thuộc lưới đã công bố.
- [ ] Tính đệm theo từng nguồn lực, chỉ rõ độc lập hay chuyển tiếp dùng chung; không cộng trùng hoặc tự rút đệm.
- [ ] Kiểm tra toàn bộ khoảng giữ trong một đoạn khả dụng; có ca sát đầu ca, giờ nghỉ và cuối ca với kết quả mong đợi.
- [ ] Kiểm tra sức chứa ở mọi đoạn giao nhau và tất cả nguồn lực bắt buộc; không chỉ kiểm tra một người hoặc giờ bắt đầu bằng nhau.
- [ ] Ca tranh chấp đồng thời cho tối đa số lịch được phép; ca gửi lặp trả cùng mã và không sinh giữ chỗ mồ côi.
- [ ] Giữ chỗ có hạn và cơ chế giải phóng; cuộc đua với xác nhận/thanh toán có kết quả cuối nhất quán, không tự hồi sinh chỗ hết hạn.
- [ ] Đổi lịch thất bại giữ nguyên lịch/nguồn lực cũ; lịch xác nhận lưu phiên bản thời lượng và quy trình đánh giá tác động khi đổi cấu hình.
- [ ] Hủy dịch vụ đã thu tiền có bằng chứng giải phóng năng lực riêng với hoàn/đối trừ; xác định riêng phần người bệnh và bên chi trả, không xóa chứng từ thu.
- [ ] Gộp hồ sơ giữ mã và nguồn gốc lịch, rà soát hành trình; sửa kết quả giữ phiên bản và không hồi tố thời gian thực hiện/đệm.
- [ ] Màn hình chỗ trống không lộ người bệnh khác; quyền sửa cấu hình/ngoại lệ và nhật ký trước–sau được kiểm thử bằng vai trò cụ thể.

## Ghi nhớ

Một mốc giờ chỉ thật sự đặt được khi toàn bộ khoảng chiếm dụng của mọi nguồn lực cần thiết đều hợp lệ. Thời lượng dự kiến phục vụ việc lập kế hoạch; khoảng đệm bảo vệ tính khả thi của chuỗi lịch; còn diễn biến thực tế phải được ghi nhận và xử lý riêng, không bị sửa để khớp kế hoạch.

## Tài liệu tham khảo

Các nguồn sau là tài liệu mô hình trao đổi dữ liệu, không phải quy định thời lượng chuyên môn. Các công thức xung đột, lưới 5 phút, thời lượng 20/25 phút và đệm 10 phút trong bài là quy tắc mô phỏng để phân tích/kiểm thử; cấu hình thực tế cần được cơ sở và người có thẩm quyền phê duyệt. Các đường dẫn chính thức dưới đây đã được kiểm tra khi biên soạn.

1. [HL7 FHIR R5 — Schedule](https://hl7.org/fhir/R5/schedule.html): Tra phạm vi lịch nguồn lực, khung lập kế hoạch và lý do tách thông tin khả dụng khỏi danh tính/thông tin cuộc hẹn; dùng đối chiếu mô hình khung nhận lịch ở mục 2–3.
2. [HL7 FHIR R5 — Slot](https://hl7.org/fhir/R5/slot.html): Tra khoảng thời gian trống/bận, trạng thái và khả năng phân bổ nhiều chỗ; dùng làm điểm tham chiếu khi phân tích sức chứa, không mặc định một Slot tương đương một lịch duy nhất hay bao trùm thuật toán đệm.
3. [HL7 FHIR R5 — Appointment](https://hl7.org/fhir/R5/appointment.html): Tra start/end, thời lượng dự kiến, thành phần tham gia và luồng trạng thái đặt lịch; đối chiếu việc phân biệt lịch hẹn với lượt phục vụ và việc kiểm tra khả dụng chưa bảo đảm đặt thành công.
