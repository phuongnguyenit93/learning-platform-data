# Đọc thực thể, thuộc tính và khóa định danh trên sơ đồ ERD

Một dòng dữ liệu có mã đơn hàng, mã yêu cầu và số tiền chưa cho biết nó đại diện cho đơn, yêu cầu nghiệp vụ hay một lần gửi thông điệp. Nếu hiểu sai đối tượng, BA có thể đếm trùng khoản hoàn, ghép nhầm hồ sơ hoặc chọn một trường không đủ để nhận diện bản ghi.

ERD, viết tắt của Entity–Relationship Diagram, mô tả các thực thể, thuộc tính và quan hệ giữa chúng. Khi đọc sơ đồ, BA cần hiểu ý nghĩa nghiệp vụ của từng đối tượng, khóa nhận diện cùng các điều kiện liên kết. Sơ đồ không tự chứa mọi quy tắc xử lý; cần đối chiếu với dữ liệu, vòng đời và các ràng buộc liên quan.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thực thể, một trường hợp thực thể, thuộc tính và quan hệ.
- Đọc khóa chính, khóa nghiệp vụ, khóa ghép và khóa ngoại trong phạm vi sơ đồ.
- Đọc số lượng tối thiểu/tối đa của quan hệ bằng ký pháp có chú giải.
- Nhận diện khi số tiền, tên hoặc số lần gửi không đủ để định danh nghiệp vụ.
- Dùng dữ liệu cụ thể để kiểm tra mô hình và phát hiện quy tắc chưa được ERD bảo đảm.

## 1. Thực thể là đối tượng có ý nghĩa và cần nhận diện

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Loại thực thể | Một loại đối tượng nghiệp vụ cần mô tả/nhận diện. | Đơn hàng, yêu cầu hoàn, lần gửi, khoản hoàn. |
| Một trường hợp thực thể | Một đối tượng cụ thể thuộc loại đó. | Đơn O01, yêu cầu R02. |
| Thuộc tính | Đặc điểm hoặc dữ liệu mô tả đối tượng. | Số tiền đã thanh toán của đơn, số tiền đề nghị của yêu cầu. |
| Quan hệ | Mối liên hệ có ý nghĩa giữa các loại đối tượng. | Yêu cầu hoàn thuộc một đơn hàng. |
| Khóa | Một hoặc nhiều thuộc tính dùng nhận diện hoặc liên kết theo ràng buộc. | Mã đơn, mã yêu cầu, mã lần gửi. |

Một thực thể không nhất thiết tương ứng một màn hình. Màn hình chi tiết đơn có thể hiển thị đơn, nhiều yêu cầu hoàn và nhiều lần gửi. Một bản nhận API có thể chứa nhiều thuộc tính liên quan các thực thể khác nhau.

Ở mức khái niệm, ERD giúp làm rõ đối tượng và quan hệ. Ở mức logic/vật lý, sơ đồ có thể thể hiện bảng, kiểu dữ liệu, khóa và chi tiết triển khai. Cần biết đang đọc mức nào; không mặc định mọi ERD đều là cấu trúc cơ sở dữ liệu đã được triển khai.

### Hỏi một hộp đại diện cho điều gì

Nếu hộp tên “Hoàn tiền”, cần hỏi đó là đề nghị, một lần gọi API, kết quả thực hiện hay tổng hợp theo đơn. Các đối tượng có mã, trạng thái và số lượng khác nhau. Một tên chung không đủ để kết luận có thể cộng tiền từ mọi dòng.

Không tạo thực thể chỉ vì thấy một danh từ, cũng không giữ mọi thứ trong một hộp vì cùng xuất hiện trên biểu mẫu. Tiêu chí quan trọng là ý nghĩa, định danh, vòng đời và quan hệ cần quản lý.

## 2. Thuộc tính cần đúng ý nghĩa và đơn vị

| Thuộc tính gợi ý | Câu hỏi đọc sơ đồ |
|---|---|
| `so_tien` | Tiền đã trả, tiền đề nghị, tiền thành công hay số còn lại; đơn vị nào? |
| `trang_thai` | Trạng thái đơn, yêu cầu, lần truyền hay giao dịch; nguồn nào xác nhận? |
| `thoi_diem` | Xảy ra, gửi, nhận, bắt đầu xử lý hay hoàn tất; nguồn/múi giờ nào? |
| `ma_nguoi` | Người đề nghị, người hiện được phân, người đã quyết định hay người đang đăng nhập? |
| `du_chung_tu` | Tình trạng hiện tại hay tại thời điểm quyết định/phân đầu? |

Tên và kiểu dữ liệu chưa đủ thay định nghĩa. Hai trường cùng kiểu số có thể không được cộng; hai trường cùng tên có thể thuộc các đối tượng hoặc thời điểm khác nhau.

### Thuộc tính lưu và thuộc tính dẫn xuất

Trong ví dụ đơn hàng:

```text
Còn được hoàn = đã thanh toán − tổng các khoản hoàn độc lập đã thành công
```

Số còn được hoàn có thể được tính từ các đối tượng khác, hoặc được lưu/cập nhật theo một thiết kế cụ thể. ERD chỉ có một ô `con_duoc_hoan` chưa cho biết nó là nguồn chính thức hay dữ liệu dẫn xuất, ai cập nhật và cách giữ nhất quán.

Nếu đồng thời lưu tổng cùng chi tiết, cần quy tắc đối chiếu. Không sửa tổng cho khớp mong muốn mà bỏ qua giao dịch thực tế. Cũng không coi dữ liệu thiếu là 0; số 0 là một giá trị có ý nghĩa riêng.

### Một thuộc tính nhiều giá trị có thể gợi quan hệ cần tách

Ô “các mã yêu cầu hoàn” chứa chuỗi `R01,R02,R03` có thể làm việc liên kết và kiểm tra từng yêu cầu khó hơn. Cần hỏi liệu yêu cầu có vòng đời, tiền và kết quả riêng để mô hình hóa thành thực thể liên quan. Không nhất thiết mọi hệ thống phải lưu giống nhau, nhưng ERD phải thể hiện ý nghĩa đủ rõ, không giấu quan hệ trong một chuỗi không có quy tắc.

## 3. Đọc khóa chính và khóa nghiệp vụ

### 3.1. Khóa chính — PK

Khóa chính nhận diện duy nhất mỗi bản ghi của đối tượng trong phạm vi bảng/mô hình được chỉ định. Trong mô hình quan hệ, giá trị của khóa chính phải duy nhất và không rỗng; khóa có thể gồm một hoặc nhiều cột.

Một sơ đồ đánh dấu `ma_don PK` cho biết mã đó nhận diện đơn trong phạm vi đã mô hình hóa. Không có nghĩa mã là thông tin bí mật hoặc ai biết mã đều được phép truy cập đơn.

### 3.2. Khóa ứng viên, khóa được chọn và mã nghiệp vụ

Có thể có nhiều tập thuộc tính đủ để nhận diện duy nhất. Một tập tối thiểu có tính duy nhất là khóa ứng viên; mô hình chọn một khóa chính, các khóa ứng viên khác có thể được quản lý bằng ràng buộc duy nhất phù hợp.

Mã nghiệp vụ là mã có ý nghĩa trong hoạt động, như mã yêu cầu do thiết bị gửi. Khóa kỹ thuật có thể được tạo để quản lý bản ghi. Hai loại không nhất thiết giống nhau, và một khóa kỹ thuật duy nhất không tự ngăn hai bản ghi đại diện cùng một yêu cầu nghiệp vụ.

Ví dụ: tạo `id=101` và `id=102` cho hai lần nhận cùng R02 giúp hai dòng có PK khác nhau, nhưng không chứng minh được phép hoàn hai lần. Vẫn cần định danh yêu cầu và quy tắc kết quả tiền.

### 3.3. Khóa ghép và phạm vi duy nhất

Một mã có thể duy nhất toàn hệ thống hoặc chỉ trong phạm vi một đơn vị/đối tượng. Nếu mã yêu cầu chỉ duy nhất trong từng đơn, cặp `(ma_don, ma_yeu_cau)` có thể là định danh nghiệp vụ cần bảo vệ. Nếu mã đã được xác nhận duy nhất toàn hệ thống, mô hình có thể dùng cách khác.

Không tự chọn cặp khóa chỉ vì trông hợp lý. Hỏi nguồn tạo mã, phạm vi duy nhất, cách gửi lại, khả năng đổi hoặc tái sử dụng và dữ liệu lịch sử. Nếu phạm vi thay đổi khi tích hợp đối tác, phải xem tác động trước ghép dữ liệu.

Trong tình huống giao hàng của mô-đun, đối soát theo **mã vận đơn và mã sự kiện**. Bỏ một thành phần có thể làm gộp nhầm sự kiện; thêm mã lần nhận vào định danh sự kiện có thể làm bản gửi lại thành sự kiện mới. Cần phân biệt các đối tượng thay vì chọn khóa theo sự tiện lợi.

### 3.4. Không dùng trường mô tả làm khóa khi chưa có căn cứ

Tên người, tên đơn vị hoặc số tiền không tự duy nhất và có thể thay đổi. Hai yêu cầu độc lập có thể cùng số tiền. Một người có thể có cùng tên với người khác. ERD ghi quan hệ khách hàng cần mã có phạm vi được xác nhận, không ghép theo tên vì các dòng trông giống nhau.

Một giá trị không rỗng chưa chắc là khóa. Một trường thường có vẻ duy nhất trong mẫu nhỏ chưa chứng minh duy nhất trong toàn phạm vi.

## 4. Đọc khóa ngoại và quan hệ

Khóa ngoại, FK, liên kết giá trị ở một đối tượng tới khóa được tham chiếu ở đối tượng khác theo ràng buộc. Trong mô hình quan hệ, nếu FK có giá trị, ràng buộc tham chiếu yêu cầu giá trị phù hợp với đối tượng đích theo định nghĩa; khả năng rỗng hoặc duy nhất là các điều kiện cần xét riêng.

| Dấu hiệu | Có thể đọc | Chưa tự kết luận |
|---|---|---|
| `ma_don FK` ở yêu cầu hoàn. | Yêu cầu liên kết đến đơn bằng mã. | Tự có quyền hoàn đơn đó hoặc số tiền trong giới hạn. |
| FK không rỗng. | Mỗi bản ghi cần một tham chiếu theo mô hình. | Mỗi đơn phải có ít nhất một yêu cầu hoàn. |
| FK kèm duy nhất. | Giá trị liên kết không lặp trong bảng theo phạm vi ràng buộc. | Mọi dòng đã có kết quả tiền thành công. |
| Chỉ thấy một đường nối. | Có quan hệ được mô hình hóa. | Đã có FK thật trong cơ sở dữ liệu, đã đồng bộ hay đang tích hợp tự động. |

FK không mặc nhiên là duy nhất. Nhiều yêu cầu hoàn cùng thuộc một đơn là quan hệ hợp lệ. Nếu yêu cầu chỉ được có tối đa một khoản hoàn thành công trong mô hình đơn giản của bài, phía khoản hoàn phải có cách bảo vệ tính duy nhất theo yêu cầu; chỉ có mã khoản hoàn PK mới là chưa đủ.

ERD cũng chưa quyết định khi xóa hoặc sửa đối tượng cha thì con bị xóa, giữ hay bị chặn. Những hành vi đó cần căn cứ về lịch sử, dữ liệu và vận hành. Không tự yêu cầu xóa giao dịch tiền vì đơn bị đóng.

## 5. Đọc số lượng tối thiểu và tối đa

Sơ đồ có nhiều ký pháp. Bài dùng dạng chân quạ trong Mermaid với chú giải:

| Ký hiệu ở đầu quan hệ | Nghĩa |
|---|---|
| `||` | Đúng một. |
| `o|` | Không hoặc một. |
| `|{` | Một hoặc nhiều. |
| `o{` | Không hoặc nhiều. |

Đọc cả hai đầu. `DON_HANG ||--o{ YEU_CAU_HOAN` nghĩa một đơn có thể chưa có hoặc có nhiều yêu cầu hoàn; mỗi yêu cầu thuộc đúng một đơn theo mô hình. Nó không có nghĩa mỗi đơn bắt buộc đã hoàn hoặc mỗi yêu cầu thành công.

Cần nói rõ số lượng theo đối tượng nào và tại thời điểm nào. Một đơn mới có thể chưa có yêu cầu hoàn; một yêu cầu đã tiếp nhận có ít nhất một lần gửi được ghi trong mô hình ví dụ. Nếu quy trình tạo yêu cầu trước khi gửi, số tối thiểu có thể khác và phải đổi mô hình cho đúng.

Một quan hệ nhiều–nhiều ở mô hình khái niệm có thể cần thực thể liên kết khi đi xuống mô hình quan hệ. Không ép mọi ERD chỉ có các quan hệ một–nhiều; cần hiểu ý nghĩa trước khi triển khai.

## 6. ERD minh họa: một yêu cầu, nhiều bản gửi, tối đa một khoản hoàn

### 6.1. Giả định mô hình hóa

Dữ liệu giả lập của mô-đun: đơn hàng 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Để đọc ERD, bài dùng các tên O01, R01, R02 và S01–S03.

Mô hình đơn giản này giả định:

- Mã đơn, mã yêu cầu và mã lần gửi trong từng loại được xác nhận duy nhất trong bộ dữ liệu mô hình.
- Yêu cầu trong sơ đồ là đối tượng đã được tiếp nhận nên có ít nhất một lần gửi ghi nhận.
- `KHOAN_HOAN` chỉ chứa khoản hoàn nghiệp vụ đã thành công; tối đa một khoản cho một yêu cầu trong phạm vi mô hình này.
- Một yêu cầu chưa có khoản thành công có thể có không bản ghi `KHOAN_HOAN`; trạng thái cùng xử lý ngoài phạm vi cần nguồn khác.
- Mỗi khoản thành công liên kết đúng một yêu cầu; yêu cầu liên kết đúng một đơn.

Đây là mô hình để học, không khẳng định mọi cổng thanh toán hoặc hệ thống thật chỉ có một bản ghi kỹ thuật cho một khoản hoàn. Nếu có nhiều lần thử thực hiện, khoản đang xử lý hoặc điều chỉnh, cần mô hình thêm các đối tượng đúng nghĩa; không đếm mỗi lần thử thành tiền thành công.

### 6.2. Sơ đồ

```mermaid
erDiagram
    DON_HANG ||--o{ YEU_CAU_HOAN : "co"
    YEU_CAU_HOAN ||--|{ LAN_GUI : "duoc_gui_qua"
    YEU_CAU_HOAN ||--o| KHOAN_HOAN : "co_khoan_thanh_cong"

    DON_HANG {
        string ma_don PK
        decimal da_thanh_toan
        string tinh_trang_giao
    }
    YEU_CAU_HOAN {
        string ma_yeu_cau PK
        string ma_don FK
        decimal tien_de_nghi
    }
    LAN_GUI {
        string ma_lan_gui PK
        string ma_yeu_cau FK
        decimal tien_trong_ban_gui
        datetime thoi_diem_nhan
    }
    KHOAN_HOAN {
        string ma_khoan_hoan PK
        string ma_yeu_cau FK, UK
        decimal tien_thanh_cong
    }
```

`UK` trong sơ đồ biểu thị ràng buộc duy nhất ở trường đã nêu. Các kiểu `string`, `decimal`, `datetime` dùng để minh họa loại dữ liệu logic, chưa chọn kiểu/kích thước của một cơ sở dữ liệu cụ thể. Tên trường không có dấu để dễ tham chiếu; định nghĩa và đơn vị vẫn cần từ điển dữ liệu.

Đọc lần lượt:

- Đơn có thể chưa có hoặc có nhiều yêu cầu; mỗi yêu cầu bắt buộc thuộc một đơn.
- Yêu cầu có một hoặc nhiều lần gửi; mỗi lần gửi thuộc đúng một yêu cầu.
- Yêu cầu có không hoặc một khoản thành công; mỗi khoản thành công thuộc đúng một yêu cầu.
- FK `ma_yeu_cau` ở `KHOAN_HOAN` còn phải duy nhất theo mô hình, nên hai mã khoản khác không được cùng đại diện hai khoản thành công cho cùng yêu cầu.

### 6.3. Dữ liệu đúng với câu chuyện

| Đơn | Đã thanh toán | Tình trạng giao |
|---|---:|---|
| O01 | 900.000 đồng | Giao thành công. |

| Yêu cầu | Đơn | Tiền đề nghị |
|---|---|---:|
| R01 | O01 | 300.000 đồng |
| R02 | O01 | 200.000 đồng |

| Lần gửi | Yêu cầu | Tiền trong bản gửi | Ý nghĩa |
|---|---|---:|---|
| S01 | R01 | 300.000 đồng | Gửi yêu cầu thứ nhất. |
| S02 | R02 | 200.000 đồng | Gửi yêu cầu thứ hai. |
| S03 | R02 | 200.000 đồng | Gửi lại cùng yêu cầu thứ hai. |

| Khoản hoàn thành công | Yêu cầu | Tiền thành công |
|---|---|---:|
| H01 | R01 | 300.000 đồng |
| H02 | R02 | 200.000 đồng |

Hai khoản độc lập thành công tổng **500.000 đồng**, phần giá trị đơn hàng chưa hoàn **400.000 đồng**. Ba lần gửi không thành ba khoản hoàn. Không cộng `tien_trong_ban_gui` của cả ba dòng làm tổng tiền đã hoàn; đó là dữ liệu lần truyền, không phải nguồn tiền thành công.

Một bản gửi cùng R02 nhưng tiền khác cần được nhận diện là xung đột và kiểm tra theo quy tắc được xác nhận. Không ghi đè `tien_de_nghi` gốc hoặc tạo khoản mới chỉ vì có bản gửi thêm. ERD giữ được hai lớp yêu cầu/lần gửi để giải thích khác biệt, nhưng cơ chế xử lý vẫn cần đặc tả riêng.

## 7. Những quy tắc ERD chưa tự bảo đảm

| Quy tắc | Vì sao chỉ khóa/quan hệ chưa đủ? |
|---|---|
| Tiền là số nguyên dương. | Kiểu số hoặc PK/FK không tự diễn đạt điều kiện nguyên dương; cần ràng buộc/kiểm tra phù hợp. |
| Tổng hoàn không vượt đã thanh toán. | Liên quan tổng nhiều khoản và trạng thái/đồng thời; FK chỉ giữ tham chiếu. |
| Cùng yêu cầu không ghi tiền hai lần. | Khóa nghiệp vụ cùng tính duy nhất hỗ trợ, nhưng phải bảo vệ toàn bộ việc thực hiện và nguồn tiền, kể cả bên ngoài. |
| Cùng mã/khác nội dung phải được xác minh. | Cần định nghĩa nội dung cùng luồng xung đột, không tự giải quyết bằng ghi đè. |
| Người gọi được phép truy cập đơn. | Biết hoặc tham chiếu được mã không tự cấp quyền. |
| Không cập nhật lùi trạng thái vì sự kiện đến muộn. | Cần ý nghĩa trạng thái, thời điểm và nguồn quy tắc. |

Một FK được vẽ nhưng chưa có ràng buộc triển khai cũng chưa chứng minh dữ liệu thật không có bản mồ côi. Khi khảo sát hiện trạng, cần phân biệt mô hình mong muốn, thiết kế khai báo và dữ liệu/hoạt động thực tế.

Đối với API giao hàng, có thể tách `SU_KIEN_GIAO_HANG` theo cặp mã vận đơn/mã sự kiện và `LAN_NHAN` theo mã lần nhận trong một mô hình phù hợp. Sự kiện có thể gửi lại, sai thứ tự hoặc thất lạc so nguồn tham chiếu. Không bỏ thời điểm xảy ra/nhận, không tự tạo sự kiện thiếu hoặc đếm bản gửi lại như hoạt động mới.

## 8. Liên hệ ERD với phiếu và dữ liệu đo

Bối cảnh độc lập của mô-đun có quy tắc:

1. Trong luồng nghiệp vụ, trước tiên tiền là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Số tiền tính bằng đồng Việt Nam; không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Không dùng ngưỡng này làm quy tắc hoàn tiền ở mô hình trên.

Khi đọc ERD của luồng phiếu, cần biết `PHIEU`, `LAN_PHAN_CONG` và sự kiện xử lý có được tách không. Nếu chỉ có cấp hiện tại, có thể chưa đối chiếu được lần phân đầu sau khi sửa. Nếu chỉ có chứng từ hiện tại, có thể không biết phiếu thiếu ở thời điểm phân đầu.

Trong bài có thể dùng:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung nằm ngoài hàng đợi, cần nguồn riêng nếu đo toàn hành trình. ERD có trường thời gian chưa chứng minh đúng ý nghĩa mốc hoặc đủ dữ liệu; cần đối chiếu từ điển, sự kiện và dữ liệu thật trong quyền phù hợp.

## 9. Quy trình đọc một ERD chưa quen

1. Xác định mức mô hình, phạm vi, phiên bản và chú giải ký pháp.
2. Chọn một giao dịch để lần từ đối tượng gốc sang các quan hệ liên quan.
3. Giải thích mỗi thực thể bằng một câu, phân biệt đối tượng với lần truyền hoặc trạng thái.
4. Đọc PK/khóa nghiệp vụ, nguồn và phạm vi duy nhất; hỏi khả năng đổi/tái sử dụng.
5. Đọc FK, tối thiểu/tối đa hai đầu và điều kiện bắt buộc/rỗng/duy nhất.
6. Xem thuộc tính quan trọng về nghĩa, đơn vị, thời điểm, trạng thái và nguồn chính thức.
7. Dùng dữ liệu hợp lệ/không hợp lệ để tìm khoảng trống.
8. Liên kết quy tắc, yêu cầu, quyền và phép đo chưa được sơ đồ thể hiện đầy đủ.

Ghi câu hỏi thay vì tự suy cấu trúc cơ sở dữ liệu hoặc quy tắc xóa. Phối hợp BA nghiệp vụ, chủ dữ liệu, người hệ thống và người có thẩm quyền theo câu hỏi. Mô hình cần được đối chiếu, không chỉ được đọc đúng các ký hiệu.

## 10. Bài thực hành: khóa đúng chưa chắc tiền đúng

### Đề bài

Dùng mô hình cùng dữ liệu O01/R01/R02 ở mục 6; hai khoản đúng H01 300.000 đồng, H02 200.000 đồng. Các tình huống dưới đây là **ca độc lập để rà ràng buộc**, không cùng cộng vào dữ liệu chuẩn.

| Ca | Thay đổi/nhận định cần kiểm tra |
|---|---|
| T1 | Thêm một dòng `DON_HANG` có mã O01 lần nữa. |
| T2 | Thêm yêu cầu R03 tham chiếu đơn O99, nhưng không có O99. |
| T3 | Thêm lần gửi S04 cho R02, tiền 200.000 đồng; coi là yêu cầu hoàn thứ ba. |
| T4 | Thêm khoản H03 có PK mới nhưng cùng FK R02, tiền 200.000 đồng. |
| T5 | Tạo một yêu cầu mới mã R04 và khoản thành công liên quan 500.000 đồng cho O01, sau H01/H02. Mọi PK mới, FK đều tìm thấy và mỗi yêu cầu chỉ có một khoản. |
| T6 | Một đơn khác O02 có yêu cầu độc lập R05 tiền 200.000 đồng, đầy đủ tham chiếu. Thành viên muốn gộp nó với R02 vì cùng tiền. |
| T7 | Một sơ đồ giao hàng chỉ dùng mã lần nhận làm khóa sự kiện; cùng W01/E03 nhận hai lần sẽ tạo hai sự kiện nghiệp vụ. |
| T8 | Một phiếu đủ chứng từ đúng 20 triệu có mã phiếu và FK cấp duyệt đều tồn tại, nhưng phân trưởng bộ phận. Thành viên kết luận đúng vì FK hợp lệ. |

Thực hiện:

1. Giải thích PK/FK và bội số của bốn thực thể trong ERD; nêu giả định nào của mô hình phải được xác nhận khi áp dụng thật.
2. Đánh giá T1–T8: vi phạm khóa, tham chiếu, quan hệ, quy tắc tiền, định danh hoặc thẩm quyền nào? Không coi mọi ca sai đều do FK.
3. Tính số đơn, yêu cầu, lần gửi và khoản hoàn trong bộ dữ liệu chuẩn mục 6; tính tổng hoàn và phần giá trị chưa hoàn.
4. Viết ba câu hỏi về phạm vi mã yêu cầu, trạng thái khoản hoàn và nguồn thời điểm/đối soát.
5. Nêu ràng buộc nào sơ đồ đã thể hiện, ràng buộc nào cần quy tắc và kiểm tra bổ sung.
6. Giải thích vì sao một ERD đúng chưa chứng minh hệ thống thật không hoàn trùng hoặc không có dữ liệu thiếu.

Hãy tự đọc và đối chiếu trước khi xem phần giải.

### Tự đối chiếu

**1. Ràng buộc theo từng ca**

T1 trùng khóa chính O01. T2 không có đơn đích nên vi phạm ràng buộc FK đã giả định. T3 có thể là một lần gửi bổ sung hợp lệ trong quan hệ một–nhiều, nhưng cách diễn giải thành yêu cầu thứ ba là sai: vẫn cùng R02; cần trả kết quả cũ theo quy tắc gửi lại trong phạm vi.

T4 có PK H03 mới không trùng, nhưng FK R02 vi phạm tính duy nhất đã ghi ở `KHOAN_HOAN.ma_yeu_cau`, trái quan hệ tối đa một khoản thành công cho yêu cầu. Chỉ có PK riêng không đủ nếu bỏ mất ràng buộc này.

T5 có thể thỏa PK, FK và quan hệ một khoản/yêu cầu, nhưng tổng sẽ là 300.000 + 200.000 + 500.000 = 1.000.000 đồng, vượt 900.000 đồng đã thanh toán. Quy tắc giới hạn tổng cần được bảo vệ, không suy từ khóa.

T6 không được gộp vì cùng 200.000 đồng; khác đơn và yêu cầu độc lập. Cần giữ đúng định danh/khách cùng nguồn, không dùng số tiền làm khóa nghiệp vụ. Bài chưa yêu cầu cộng tiền của O02 vào O01.

T7 nhầm lần nhận với sự kiện. Theo dữ kiện, đối soát sự kiện bằng mã vận đơn và mã sự kiện; cần mô hình riêng cho các lần nhận nếu giữ lịch sử. Không tạo hoạt động giao hàng mới chỉ vì thông báo được gửi lại.

T8 thỏa tham chiếu tồn tại chưa thỏa quy tắc phân cấp: đúng 20 triệu, đủ chứng từ phải đến giám đốc. FK đến một cấp có thật không tự xác nhận cấp đó có đúng thẩm quyền cho phiếu.

**2. Bộ dữ liệu chuẩn và tiền**

```text
Số đơn = 1, O01
Số yêu cầu = 2, R01 và R02
Số lần gửi = 3, S01–S03
Số khoản hoàn thành công = 2, H01 và H02
Tổng hoàn = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn hàng chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Không cộng T1–T8 vào bộ chuẩn: đó là ca độc lập để tìm ràng buộc. Không lấy ba lần gửi tính 700.000 đồng hoàn hoặc coi lần gửi lại là một đơn khác.

**3. Những câu hỏi cần giữ**

Có thể hỏi mã yêu cầu duy nhất toàn hệ thống hay theo đơn/đối tác, ai tạo, có giữ khi gửi lại và có được tái dùng không; `KHOAN_HOAN` chỉ là thành công nghiệp vụ hay gồm lần thử/đang xử lý/thất bại, một yêu cầu có bao nhiêu đối tượng từng loại; nguồn nào xác nhận thời điểm/trạng thái, mã nào nối tra cứu và xử lý thiếu/xung đột ra sao.

Nếu có nhiều khoản tiền thành công hợp lệ cho một yêu cầu theo chính sách thật, mô hình tối đa một khoản trong bài phải được xem lại có căn cứ; không âm thầm áp vào mọi hệ thống. Cần tách đối tượng và tổng tiền đúng nghĩa, vẫn bảo vệ không thực hiện trùng một ý định.

**4. Sơ đồ và việc thực thi**

ERD thể hiện định danh, quan hệ và một số điều kiện rỗng/duy nhất đã được ghi. Quy tắc tiền nguyên dương, tổng không vượt, quyền truy cập, nội dung xung đột, thứ tự sự kiện và tính an toàn khi nhiều yêu cầu đồng thời cần đặc tả/kiểm tra bổ sung. Khóa hỗ trợ nhưng không tự bảo vệ mọi hành vi bên ngoài nơi lưu dữ liệu.

Cần biết mô hình là mong muốn hay đã được triển khai, kiểm tra ràng buộc thật cùng dữ liệu và hành vi trên bản/môi trường phù hợp. Giữ mã, nguồn, phiên bản và bằng chứng khi đối chiếu. Đọc ERD có ích khi BA giải thích được một dòng đại diện cho đối tượng nào, nó liên kết bằng gì và quy tắc nào vẫn chưa được sơ đồ trả lời.