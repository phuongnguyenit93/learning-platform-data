# Từ bài toán thực tế đến mô hình, thuật toán, chương trình và kết quả

Một chương trình hữu ích bắt đầu từ một nhu cầu trong thế giới thực: cần tìm phòng học còn trống, xử lý đơn hàng, dự báo lượng điện tiêu thụ hoặc tra cứu một tuyến đường. Máy tính không trực tiếp hiểu những nhu cầu ấy. Người thiết kế phải chuyển tình huống thực tế thành một **mô hình đủ rõ**, mô tả **thuật toán giải quyết**, hiện thực thành **chương trình**, rồi kiểm tra xem **kết quả có thực sự đáp ứng nhu cầu ban đầu** hay không.

Đây là một quy trình cốt lõi của khoa học máy tính. Nó kết nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời giải thích vì sao một chương trình trong thực tế còn phải làm việc với hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt bài toán thực tế, mô hình, thuật toán, chương trình và kết quả.
2. Chuyển một yêu cầu bằng ngôn ngữ tự nhiên thành đầu vào, đầu ra, quy tắc và điều kiện kiểm chứng.
3. Chọn cách biểu diễn dữ liệu, xây dựng thuật toán và ước lượng chi phí xử lý.
4. Đọc một ví dụ chương trình hoàn chỉnh và nhận biết những trường hợp cần kiểm thử.
5. Giải thích vai trò của hệ điều hành, mạng và cơ sở dữ liệu khi đưa thuật toán vào ứng dụng thực tế.

## 1. Nhìn toàn cảnh: năm lớp của một lời giải

~~~mermaid
flowchart TD
    A["Bài toán thực tế<br/>Ai cần gì? Trong điều kiện nào?"]
    B["Mô hình<br/>Dữ liệu, giả định, quy tắc, ràng buộc"]
    C["Thuật toán<br/>Các bước xử lý có thể thực thi"]
    D["Chương trình<br/>Mã nguồn chạy trên máy tính"]
    E["Kết quả<br/>Giá trị trả về, tác động thực tế"]
    F{"Đã đáp ứng yêu cầu?"}
    A --> B --> C --> D --> E --> F
    F -- "Chưa" --> B
    F -- "Rồi" --> G["Sử dụng, theo dõi và cải tiến"]
~~~

| Lớp | Câu hỏi cần trả lời | Sản phẩm tạo ra |
| --- | --- | --- |
| Bài toán thực tế | Người dùng gặp khó khăn gì? Thế nào là giải quyết thành công? | Mô tả nhu cầu và tiêu chí thành công |
| Mô hình | Những yếu tố nào quan trọng, được biểu diễn ra sao? | Dữ liệu, giả định, ràng buộc và đặc tả |
| Thuật toán | Biến đầu vào thành đầu ra bằng những bước nào? | Quy trình, giả mã và phân tích độ đúng |
| Chương trình | Làm sao để máy thực hiện quy trình ấy? | Mã nguồn, các thành phần phần mềm |
| Kết quả | Đầu ra có đúng, hữu ích, kịp thời và đáng tin cậy không? | Kết quả, bằng chứng kiểm thử và phản hồi |

Các lớp có liên quan nhưng không đồng nhất. **Mô hình** là cách đơn giản hóa một phần thế giới; **thuật toán** là phương pháp xử lý mô hình; **chương trình** là cách hiện thực phương pháp bằng ngôn ngữ lập trình và môi trường thực thi. Một thuật toán đúng vẫn có thể tạo kết quả sai nếu dữ liệu đầu vào không phản ánh thực tế hoặc chương trình cài đặt sai thuật toán.

## 2. Bài toán xuyên suốt: tìm phòng học còn trống

Giả sử một trường cần chức năng: “Tìm những phòng đủ chỗ, có thiết bị cần dùng và chưa được đặt trong khoảng thời gian yêu cầu”.

Phát biểu trên dễ hiểu với con người nhưng máy tính chưa thể thực hiện ngay. Ta cần làm rõ:

- **Đầu vào:** danh sách phòng; sức chứa; thiết bị của từng phòng; các lịch đã đặt; số người; thiết bị cần có; thời gian bắt đầu và kết thúc.
- **Đầu ra:** danh sách mã phòng thỏa mãn mọi điều kiện, sắp xếp tăng dần theo mã; danh sách rỗng nếu không có phòng phù hợp.
- **Quy tắc:** phòng đủ chỗ khi sức chứa lớn hơn hoặc bằng số người; thiết bị của phòng phải bao gồm tất cả thiết bị bắt buộc; lịch mới không được giao với bất kỳ lịch đặt nào.
- **Tiêu chí thành công:** không đưa phòng bị trùng lịch vào kết quả, không bỏ sót phòng thỏa điều kiện, và trả danh sách theo thứ tự đã công bố.
- **Giới hạn của phiên bản đầu:** các khoảng thời gian thuộc cùng một ngày theo giờ địa phương, lịch đã có được xem là hợp lệ; bài toán chỉ **tìm kiếm** phòng, chưa thực hiện đặt phòng.

Điều kiện cuối cùng rất quan trọng. “Tìm thấy phòng trống” và “đặt được phòng” là hai thao tác khác nhau: trạng thái lịch có thể thay đổi giữa lúc tra cứu và lúc xác nhận đặt.

### Dữ liệu mẫu và kết quả mong đợi

Yêu cầu: **35 người**, cần **máy chiếu**, từ **13:00 đến 14:00**.

| Phòng | Sức chứa | Máy chiếu | Lịch đã đặt trong ngày | Đánh giá |
| --- | ---: | :---: | --- | --- |
| P101 | 40 | Có | 09:00–10:00, 13:30–15:00 | Không hợp lệ: trùng 13:30–14:00 |
| P102 | 32 | Có | 10:00–11:00 | Không hợp lệ: thiếu chỗ |
| P103 | 48 | Không | Không có | Không hợp lệ: thiếu máy chiếu |
| P104 | 45 | Có | 14:00–15:00 | Hợp lệ: lịch bắt đầu ngay khi buổi học kết thúc |

**Kết quả mong đợi:** danh sách chỉ chứa **P104**. Đây là một ví dụ có thể kiểm tra bằng tay trước khi viết mã.

## 3. Từ ngôn ngữ tự nhiên sang mô hình tính toán

### 3.1. Chọn những thông tin cần giữ lại

Trong đời thực, phòng học còn có vị trí, ánh sáng, tình trạng bảo trì, chất lượng mạng và nhiều thuộc tính khác. Ta chỉ đưa thuộc tính vào mô hình khi nó ảnh hưởng đến yêu cầu đang giải. Việc lược bỏ có chủ đích gọi là **trừu tượng hóa**.

Một mô hình dữ liệu tối thiểu:

| Thực thể hoặc giá trị | Cách biểu diễn | Ý nghĩa |
| --- | --- | --- |
| Phòng | Mã, sức chứa, tập thiết bị, danh sách lịch đặt | Thông tin cần để xét khả dụng |
| Lịch đặt | Hai mốc bắt đầu và kết thúc | Khoảng thời gian phòng đã được sử dụng |
| Yêu cầu | Số người, tập thiết bị bắt buộc, khoảng thời gian | Điều kiện tìm kiếm |
| Kết quả | Danh sách mã phòng | Những phòng cùng thỏa các điều kiện |

Ví dụ, máy tính không thể so sánh thời điểm bằng cách “cảm nhận” 13:30 muộn hơn 13:00. Ta có thể biểu diễn thời gian trong một ngày bằng **số phút từ 00:00**: 13:00 thành 780, 13:30 thành 810, 14:00 thành 840. Những giá trị số nguyên này cho phép so sánh chính xác.

Mô hình trên chỉ dùng được trong phạm vi đã nêu. Nếu có lịch kéo dài qua nửa đêm hoặc nhiều múi giờ, phải bổ sung ngày, múi giờ và quy tắc chuyển đổi thời điểm. Sự đơn giản hóa chỉ hợp lệ khi **giả định được nói rõ**.

### 3.2. Xác định thế nào là “trùng lịch”

Quy ước khoảng thời gian dạng **nửa mở**: bao gồm thời điểm bắt đầu nhưng không bao gồm thời điểm kết thúc, ký hiệu [bắt đầu, kết thúc).

Với hai khoảng A = [a₁, a₂) và B = [b₁, b₂), chúng **giao nhau** khi đồng thời:

~~~text
a₁ < b₂  VÀ  b₁ < a₂
~~~

Ví dụ:

- [13:00, 14:00) và [13:30, 15:00) giao nhau.
- [13:00, 14:00) và [14:00, 15:00) không giao nhau: phòng có thể được sử dụng liên tiếp.
- [13:00, 14:00) và [12:00, 13:00) cũng không giao nhau.

Quy ước nửa mở loại bỏ sự nhập nhằng tại ranh giới. Nếu nghiệp vụ cần 10 phút dọn phòng giữa hai lớp, đó là **ràng buộc mới** phải thêm vào mô hình; không nên âm thầm thay đổi định nghĩa trùng lịch.

### 3.3. Diễn đạt điều kiện bằng logic

Một phòng hợp lệ khi **tất cả** mệnh đề sau đều đúng:

1. Sức chứa phòng ≥ số người.
2. Tập thiết bị cần có là tập con của tập thiết bị phòng hiện có.
3. Với **mọi** lịch đã đặt của phòng, khoảng thời gian yêu cầu **không giao nhau** với lịch ấy.

Đây là ví dụ về logic mệnh đề và lượng từ: “và” kết hợp điều kiện; “mọi” yêu cầu kiểm tra toàn bộ lịch của phòng. Nếu chỉ một điều kiện sai, phòng phải bị loại. Đặc tả này đủ cụ thể để hai lập trình viên khác nhau có thể triển khai và so sánh kết quả.

## 4. Từ mô hình sang thuật toán

Một cách giải trực tiếp là xét từng phòng:

~~~text
KẾT_QUẢ ← danh sách rỗng

VỚI MỖI phòng:
    NẾU sức chứa không đủ: chuyển sang phòng tiếp theo
    NẾU thiếu thiết bị bắt buộc: chuyển sang phòng tiếp theo

    BỊ_TRÙNG ← sai
    VỚI MỖI lịch đã đặt của phòng:
        NẾU lịch giao với khoảng yêu cầu:
            BỊ_TRÙNG ← đúng
            DỪNG kiểm tra lịch của phòng này

    NẾU BỊ_TRÙNG là sai:
        THÊM mã phòng vào KẾT_QUẢ

SẮP XẾP KẾT_QUẢ tăng dần theo mã phòng
TRẢ VỀ KẾT_QUẢ
~~~

Đây là **thuật toán**, vì đã xác định được thứ tự thao tác, các nhánh quyết định và điều kiện dừng. Nó không phụ thuộc vào Python, Java hay bất kỳ ngôn ngữ cụ thể nào.

### Vì sao thuật toán trả về đúng phòng?

Ta kiểm tra hai tính chất:

- **Không nhận nhầm:** mã phòng chỉ được thêm sau khi đã vượt qua kiểm tra sức chứa, thiết bị và toàn bộ lịch đặt. Vì vậy mỗi phòng trong kết quả đều thỏa đặc tả.
- **Không bỏ sót:** mọi phòng đều được xét. Nếu một phòng thỏa cả ba điều kiện, không nhánh loại trừ nào được kích hoạt nên mã phòng đó được thêm vào kết quả.

Thuật toán kết thúc nếu danh sách phòng và danh sách lịch đặt đều hữu hạn. Những lập luận này nói về **độ đúng của phương pháp**; ta vẫn cần kiểm thử để phát hiện lỗi trong mã thực tế và dữ liệu.

## 5. Hiện thực thuật toán thành chương trình

Dưới đây là một ví dụ Python tự chứa. Mỗi lịch đặt lưu hai số phút; mỗi phòng lưu sức chứa, tập thiết bị và các lịch đã đặt. Hàm tìm kiếm chỉ tính toán và trả về kết quả, không tự thay đổi lịch.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Booking:
    start_min: int
    end_min: int


@dataclass(frozen=True)
class Room:
    code: str
    capacity: int
    equipment: frozenset[str]
    bookings: tuple[Booking, ...]


def overlaps(a_start: int, a_end: int,
             b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def find_available_rooms(
    rooms: list[Room],
    start_min: int,
    end_min: int,
    participants: int,
    required_equipment: frozenset[str],
) -> list[str]:
    if not 0 <= start_min < end_min <= 24 * 60:
        raise ValueError("Khoảng thời gian không hợp lệ")
    if participants <= 0:
        raise ValueError("Số người phải lớn hơn 0")

    available = []
    for room in rooms:
        if room.capacity < participants:
            continue
        if not required_equipment.issubset(room.equipment):
            continue

        has_conflict = any(
            overlaps(start_min, end_min, b.start_min, b.end_min)
            for b in room.bookings
        )
        if not has_conflict:
            available.append(room.code)

    return sorted(available)


rooms = [
    Room("P101", 40, frozenset({"may_chieu"}), (
        Booking(9 * 60, 10 * 60),
        Booking(13 * 60 + 30, 15 * 60),
    )),
    Room("P102", 32, frozenset({"may_chieu"}), (
        Booking(10 * 60, 11 * 60),
    )),
    Room("P103", 48, frozenset(), ()),
    Room("P104", 45, frozenset({"may_chieu"}), (
        Booking(14 * 60, 15 * 60),
    )),
]

result = find_available_rooms(
    rooms,
    start_min=13 * 60,
    end_min=14 * 60,
    participants=35,
    required_equipment=frozenset({"may_chieu"}),
)

print(result)  # ['P104']
~~~

Một số quyết định trong đoạn mã có ý nghĩa rộng hơn ví dụ:

- **Kiểu dữ liệu:** số nguyên cho phút và sức chứa; chuỗi cho mã; tập hợp cho thiết bị; danh sách hoặc bộ cho tập bản ghi. Chọn biểu diễn phù hợp giúp phép toán dễ viết và ít nhập nhằng.
- **Điều kiện logic:** phép so sánh, kiểm tra tập con và kiểm tra có ít nhất một lịch giao nhau thể hiện trực tiếp các quy tắc đã mô hình hóa.
- **Phân rã:** hàm kiểm tra giao nhau được tách khỏi hàm tìm phòng để có thể đọc, kiểm thử và tái sử dụng riêng.
- **Dữ liệu bất biến:** các bản ghi minh họa không được sửa tại chỗ, giúp giới hạn tác dụng phụ trong quá trình tìm kiếm.
- **Kiểm tra đầu vào:** thời gian bắt đầu phải nhỏ hơn thời gian kết thúc và số người phải dương. Chương trình giả định dữ liệu phòng, lịch đặt đã được hệ thống nguồn kiểm tra tính hợp lệ; ứng dụng thật cần kiểm tra cả dữ liệu nguồn.

Mã nguồn không phải là bản thân thuật toán: đó là **một hiện thực** của thuật toán, với kiểu dữ liệu, cú pháp và hành vi lỗi cụ thể của Python.

## 6. Kiểm chứng kết quả: nhiều hơn việc thấy chương trình chạy

Một lần chạy cho ra P104 chưa đủ chứng minh phần mềm đúng. Cần so sánh đầu ra với **kết quả mong đợi độc lập** trên các trường hợp khác nhau.

| Trường hợp kiểm thử | Đầu vào hoặc tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Tình huống mẫu | 35 người, có máy chiếu, 13:00–14:00 | Chỉ P104 |
| Hai lịch liền nhau | Hỏi phòng P104 từ 13:00–14:00, lịch cũ bắt đầu 14:00 | Không bị xem là trùng |
| Giao nhau một phần | Hỏi P101 từ 13:00–14:00, lịch cũ bắt đầu 13:30 | Bị loại |
| Không có lịch đã đặt | Phòng đủ chỗ, đủ thiết bị, danh sách lịch rỗng | Được đưa vào kết quả |
| Thiếu thiết bị | Phòng đủ chỗ nhưng không có máy chiếu | Bị loại |
| Không có phòng phù hợp | Yêu cầu quá nhiều người so với mọi phòng | Danh sách rỗng |
| Khoảng thời gian sai | 14:00–13:00 hoặc 13:00–13:00 | Báo lỗi đầu vào |
| Số người sai | 0 hoặc số âm | Báo lỗi đầu vào |

Có thể chuyển các trường hợp này thành các phép kiểm tra tự động, ví dụ:

~~~python
assert result == ["P104"]
assert overlaps(780, 840, 810, 900) is True
assert overlaps(780, 840, 840, 900) is False

try:
    find_available_rooms(
        rooms, 840, 780, 35, frozenset({"may_chieu"})
    )
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối khoảng thời gian sai")
~~~

Các phép kiểm tra trên là **mẫu kiểm thử để thực hành**, không thay thế việc chạy bộ kiểm thử trong môi trường dự án. Khi kiểm thử ứng dụng thật, cần thêm dữ liệu trùng mã phòng, lịch đặt sai định dạng, ngày khác nhau, thời gian chuyển múi giờ và lỗi khi truy vấn cơ sở dữ liệu.

Phân biệt ba lớp kiểm chứng:

1. **Đúng theo thuật toán:** các bước xử lý có thỏa đặc tả đã viết không?
2. **Đúng theo triển khai:** mã nguồn có thực hiện đúng các bước ấy cho các dữ liệu hợp lệ và biên không?
3. **Đúng theo nhu cầu:** đặc tả có phản ánh điều người dùng thực sự cần không? Chẳng hạn trường có bắt buộc thời gian dọn phòng hoặc giới hạn khu nhà không?

Một chương trình có thể đạt hai lớp đầu nhưng vẫn thất bại ở lớp thứ ba nếu mô hình bỏ sót quy tắc nghiệp vụ.

## 7. Cấu trúc dữ liệu và độ phức tạp quyết định khả năng mở rộng

Đối với vài phòng, thuật toán duyệt lần lượt rất dễ hiểu và đủ nhanh. Với hàng trăm nghìn phòng và hàng triệu lịch đặt, cách lưu trữ và truy vấn dữ liệu có thể chi phối thời gian phản hồi.

Gọi **R** là số phòng, **B** là số lịch đặt lớn nhất của một phòng và **K** là số phòng được chọn (K ≤ R).

- Mỗi phòng cần kiểm tra sức chứa và thiết bị. Kiểm tra thiết bị có chi phí phụ thuộc số lượng thiết bị; nếu danh mục thiết bị nhỏ, có thể xem đây là phần việc nhỏ so với số lịch.
- Trong trường hợp xấu nhất, thuật toán xem tối đa B lịch của mỗi phòng: khoảng **O(R × B)** phép kiểm tra giao nhau.
- Sắp xếp K mã phòng mất **O(K log K)** thời gian với cách sắp xếp so sánh thông dụng.
- Bộ nhớ phụ cho danh sách kết quả là **O(K)**, chưa tính dữ liệu đầu vào và bộ nhớ tạm do sắp xếp.

Vì vẫn phải duyệt R phòng kể cả khi không có lịch đặt nào, có thể ước lượng thời gian tổng quát là **O(R × (B + 1) + K log K)** nếu xem việc kiểm tra một tập thiết bị nhỏ là chi phí hằng số. Đây là **độ phức tạp tiệm cận**: nó mô tả xu hướng tăng chi phí khi dữ liệu lớn lên, không cho biết chính xác số mili giây sẽ chạy.

| Cách tổ chức | Ý tưởng | Khi nào đáng cân nhắc |
| --- | --- | --- |
| Danh sách phòng, mỗi phòng có danh sách lịch | Duyệt tuần tự như ví dụ | Dữ liệu nhỏ, cần cách giải đơn giản, dễ kiểm tra |
| Lịch đã sắp xếp theo thời điểm | Dùng tìm kiếm nhị phân hoặc cấu trúc phù hợp để thu hẹp những lịch có khả năng giao nhau | Một phòng có nhiều lịch và thường xuyên tra cứu |
| Chỉ mục trong cơ sở dữ liệu | Lọc theo ngày, phòng, sức chứa hoặc trường có thể đánh chỉ mục trước khi tải dữ liệu | Dữ liệu lớn, nhiều người sử dụng |
| Cấu trúc chuyên biệt cho khoảng thời gian | Lưu và truy vấn các đoạn thời gian giao nhau hiệu quả | Cần xử lý nhiều truy vấn khoảng thời gian, dữ liệu phức tạp |

Đổi cấu trúc dữ liệu thường làm thay đổi chi phí thuật toán. Tuy nhiên, tối ưu hóa phải dựa trên dữ liệu thực tế: một truy vấn cơ sở dữ liệu chậm hoặc đường truyền mạng không ổn định có thể tốn thời gian hơn toàn bộ vòng lặp Python.

## 8. Chương trình thực sự chạy ở đâu?

Ví dụ Python trên nhận sẵn dữ liệu trong bộ nhớ. Trong một ứng dụng đặt phòng, dữ liệu có thể nằm ở cơ sở dữ liệu trên máy chủ và yêu cầu được gửi từ trình duyệt qua mạng.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Trình duyệt
    participant A as Máy chủ ứng dụng
    participant DB as Cơ sở dữ liệu
    U->>C: Chọn ngày, giờ, số người, thiết bị
    C->>A: Gửi yêu cầu tìm phòng
    A->>A: Kiểm tra dữ liệu đầu vào
    A->>DB: Đọc phòng và lịch đã đặt
    DB-->>A: Dữ liệu liên quan
    A->>A: Chạy thuật toán lọc phòng
    A-->>C: Trả danh sách phòng phù hợp
    C-->>U: Hiển thị kết quả hoặc thông báo rỗng
~~~

Mỗi thành phần góp một phần vào kết quả cuối:

- **Hệ điều hành:** quản lý tiến trình chạy ứng dụng, cấp phát bộ nhớ, lập lịch CPU, cung cấp thao tác đọc ghi và kết nối mạng. Các lệnh trong chương trình cuối cùng được thực thi trên phần cứng thông qua nhiều tầng phần mềm.
- **Mạng:** chuyển yêu cầu và phản hồi giữa trình duyệt với máy chủ. Kết nối có thể chậm, mất hoặc gửi yêu cầu lặp lại; ứng dụng phải xử lý lỗi và thời gian chờ.
- **Cơ sở dữ liệu:** lưu các phòng và lịch đặt lâu dài, cho phép truy vấn, ràng buộc dữ liệu và hỗ trợ giao dịch khi cập nhật.
- **Chương trình ứng dụng:** kiểm tra dữ liệu, áp dụng quy tắc nghiệp vụ, chạy thuật toán và tạo kết quả có định dạng dễ sử dụng.

**Một tình huống đặc biệt:** hai người cùng tra cứu và cùng thấy P104 trống. Nếu cả hai nhấn “Đặt phòng” gần như đồng thời, hệ thống không thể chỉ tin vào kết quả tra cứu cũ. Bước đặt phòng phải kiểm tra lại điều kiện và ghi lịch bằng cơ chế đồng thời phù hợp, chẳng hạn giao dịch có khóa hoặc ràng buộc chống đặt trùng trong cơ sở dữ liệu. Đây là ví dụ điển hình cho thấy **thuật toán tìm kiếm đúng** chưa đủ bảo đảm **hệ thống vận hành đúng**.

Trong môi trường thật, cần xác định thêm dữ liệu nào người dùng được phép xem, cách xác thực quyền đặt phòng, thông báo khi máy chủ không phản hồi và cách ghi nhật ký để điều tra sự cố. Những yêu cầu này phát sinh khi biến lời giải tính toán thành một dịch vụ đáng tin cậy.

## 9. Từ kết quả tính toán đến giá trị thực tế

Kết quả có thể đúng về mặt logic nhưng chưa hữu ích. Ví dụ, hệ thống tìm được 50 phòng hợp lệ nhưng người dùng muốn phòng ở tòa nhà gần nhất. Ta cần quay lại bước **xác định yêu cầu** và thêm tiêu chí xếp hạng hoặc lọc theo vị trí.

Một vòng cải tiến thực tế thường gồm:

1. **Quan sát vấn đề:** người dùng mất nhiều thời gian tìm phòng hoặc thường gặp lịch trùng.
2. **Xác định thước đo:** tỷ lệ đề xuất phòng hợp lệ; thời gian phản hồi; tỷ lệ đặt thành công; số lần phải chọn lại phòng.
3. **Mô hình hóa và giải bài toán:** chọn dữ liệu, quy tắc, thuật toán và công nghệ phù hợp.
4. **Kiểm thử và triển khai:** so với trường hợp mẫu, trường hợp biên và yêu cầu nghiệp vụ.
5. **Đo lường sau triển khai:** dựa vào lỗi, phản hồi và số liệu để điều chỉnh yêu cầu hoặc cách cài đặt.

Chẳng hạn nếu phải tính thời gian di chuyển giữa các tòa nhà, mô hình có thể mở rộng từ danh sách phòng sang **đồ thị** gồm các tòa nhà và các đoạn đường. Khi ấy các thuật toán trên đồ thị có thể phù hợp hơn phép lọc danh sách đơn thuần. Một thay đổi trong bài toán thực tế có thể kéo theo thay đổi từ dữ liệu đến thuật toán.

## 10. Các sai lầm thường gặp khi chuyển bài toán thành chương trình

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Viết mã ngay khi yêu cầu còn mơ hồ | Các thành viên hiểu “phòng trống” khác nhau | Viết đầu vào, đầu ra, ràng buộc và ví dụ trước |
| Chọn biểu diễn dữ liệu không phù hợp | So sánh thời gian hoặc thiết bị sai | Thống nhất đơn vị, kiểu dữ liệu và quy ước |
| Bỏ qua trường hợp biên | Hai lịch chạm ranh giới bị xem là trùng | Kiểm thử thời điểm bằng nhau và khoảng rỗng |
| Chỉ thử một ví dụ “đẹp” | Lỗi chỉ lộ ra khi dữ liệu đặc biệt | Thiết kế kiểm thử bình thường, biên và không hợp lệ |
| Chỉ quan tâm tốc độ vòng lặp | Chậm vì truy vấn dữ liệu hoặc mạng | Đo từng công đoạn trước khi tối ưu |
| Nhầm kết quả tra cứu với cam kết đặt chỗ | Hai người có thể đặt cùng phòng | Kiểm tra và cập nhật nguyên tử trong bước đặt |
| Cho rằng dữ liệu đầu vào luôn đúng | Đưa ra kết quả sai hoặc làm ứng dụng lỗi | Kiểm tra dữ liệu tại ranh giới hệ thống |

## 11. Tự luyện tập

**Bài 1 — Thay đổi yêu cầu.** Với bảng phòng ở phần 2, nếu yêu cầu 45 người, không bắt buộc máy chiếu, từ 13:00 đến 14:00, hãy tự xác định kết quả. Giải thích lần lượt theo sức chứa, thiết bị và lịch.

*Đáp án tham khảo:* P103 và P104 phù hợp. P101 và P102 không đủ 45 chỗ. P103 không có lịch đặt; P104 có lịch bắt đầu lúc 14:00 nên không giao với khoảng yêu cầu.

**Bài 2 — Lỗi ranh giới.** Có người sửa điều kiện giao nhau thành “bắt đầu A ≤ kết thúc B và bắt đầu B ≤ kết thúc A”. Hãy tạo một ví dụ cho thấy điều kiện ấy không phù hợp với quy ước khoảng nửa mở. Bạn sẽ sửa thế nào?

**Bài 3 — Đổi mô hình.** Một buổi học kết thúc lúc 14:00, phòng cần dọn trong 15 phút. Hãy bổ sung quy tắc mới và nêu rõ điều kiện tìm phòng lúc 14:00 thay đổi ra sao.

**Bài 4 — Phân tích hiệu năng.** Nếu số phòng tăng gấp 10 lần và mỗi phòng vẫn có tối đa B lịch, số phép so sánh lịch trong trường hợp xấu nhất thay đổi thế nào? Điều gì có thể xảy ra nếu đồng thời số lịch mỗi phòng cũng tăng gấp đôi?

**Bài 5 — Thiết kế hệ thống.** Nêu một tình huống cho thấy cần cơ sở dữ liệu và cơ chế giao dịch trong thao tác đặt phòng, ngay cả khi hàm tìm phòng trả kết quả hoàn toàn đúng.

## Ghi nhớ

- **Bài toán thực tế** quyết định mục tiêu; **mô hình** xác định những gì máy cần biết; **thuật toán** xác định cách xử lý; **chương trình** cho phép máy thực hiện; **kết quả** cần được đối chiếu với nhu cầu thực tế.
- Tư duy tính toán bao gồm phân rã, nhận diện quy luật, trừu tượng hóa và thiết kế quy trình rõ ràng. Những bước này đi trước cú pháp lập trình.
- Biểu diễn dữ liệu, điều kiện logic và cấu trúc dữ liệu ảnh hưởng đồng thời đến tính đúng và hiệu năng.
- Kiểm thử cần xác minh cả trường hợp bình thường, ranh giới, đầu vào sai và các quy tắc nghiệp vụ bị bỏ sót.
- Khi chương trình trở thành dịch vụ, hệ điều hành, mạng, cơ sở dữ liệu, xử lý đồng thời và chất lượng vận hành đều là một phần của lời giải.

**Câu hỏi tự kiểm tra:** Nếu một ứng dụng tính toán đúng theo thuật toán nhưng vẫn đưa ra đề xuất không dùng được trong thực tế, bạn sẽ kiểm tra lại lớp nào của quy trình trước, và bằng chứng nào giúp bạn xác định nguyên nhân?
