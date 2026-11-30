# Tái sử dụng phù hợp và tránh trừu tượng hóa khi chưa có nhu cầu rõ ràng

Một nền tảng học tập có hai màn hình cùng hiển thị tiến độ hoàn thành bài học. Người lập trình nhìn thấy công thức giống nhau, nên tạo ngay một hàm dùng chung. Sau đó, nhóm sản phẩm quyết định màn hình học viên chỉ tính những bài **bắt buộc**, còn màn hình quản trị phải tính cả bài **tự chọn**. Nếu hàm dùng chung đã gộp cả cách lấy dữ liệu, tính toán, phân quyền và định dạng giao diện, một thay đổi nhỏ có thể kéo theo nhiều tham số cờ, nhiều nhánh điều kiện và lỗi trên những nơi gọi khác.

Ngược lại, nếu quy tắc «mã khóa học được chuẩn hóa thế nào» xuất hiện ở tám điểm nhập dữ liệu khác nhau mà mỗi điểm viết một cách, hệ thống có thể lưu `"CS101"` và `" cs101 "` thành hai khóa khác nhau, dù nghiệp vụ xem đó là một mã. **Không tái sử dụng** khi cần cũng gây sai lệch.

Vì thế, câu hỏi quan trọng không phải «làm sao để không còn dòng mã nào trùng nhau?», mà là:

> **Phần nào thật sự biểu diễn cùng một quy tắc có thể thay đổi cùng nhau, và phần nào chỉ trông giống nhau ở thời điểm hiện tại?**

Bài học thuộc chương **Hàm và mô-đun** của nền tảng khoa học máy tính. Ta sẽ đi từ chức năng của hàm và mô-đun đến thiết kế hợp đồng, phân tách trách nhiệm, độ kết dính/phụ thuộc, kiểm thử, hiệu năng và các tình huống thực tế trong ứng dụng liên quan đến hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thế nào là **tái sử dụng có mục đích** và thế nào là **trừu tượng hóa quá sớm** (*premature abstraction*).
2. Phân biệt **lặp mã**, **lặp quy tắc nghiệp vụ**, **sự giống nhau ngẫu nhiên** và **sự biến đổi độc lập**.
3. Áp dụng đúng ý nghĩa của **DRY**, **YAGNI**, **KISS**, **cohesion** và **coupling** mà không biến chúng thành khẩu hiệu máy móc.
4. Quyết định khi nào nên **giữ mã riêng**, **tách hàm nhỏ**, **tạo mô-đun dùng chung** hoặc **thiết kế một giao diện mở rộng**.
5. Thiết kế hàm với **tham số, kiểu trả về, tiền điều kiện, ngoại lệ và tác động phụ** đủ rõ để tái sử dụng an toàn.
6. Tránh những hàm tổng quát có quá nhiều cờ, callback, cấu hình hoặc nhiều lớp trung gian không mang lại lợi ích đo được.
7. Sử dụng kiểm thử và các bước refactor nhỏ để trích xuất phần chung sau khi đã hiểu các điểm biến thiên thực tế.
8. Nhận diện tác động của tái sử dụng tới **hiệu năng, truy vấn cơ sở dữ liệu, I/O và ranh giới mô-đun**.

## 1. Tái sử dụng là gì, và không phải là gì?

**Tái sử dụng** (*reuse*) là dùng lại một đơn vị tri thức, hành vi hoặc hiện thực trong những ngữ cảnh mà nó **có cùng ý nghĩa và hợp đồng**.

Đơn vị được tái sử dụng có thể là:

- Một **hàm** thuần như tính khoảng cách hay kiểm tra định dạng mã.
- Một **mô-đun** chứa các phép toán thuộc cùng miền dữ liệu.
- Một **giao diện** hay giao thức để thay thế các hiện thực cùng trách nhiệm.
- Một **thư viện** đã giải quyết đúng một năng lực dùng ở nhiều nơi.
- Một **quy tắc được kiểm tra tập trung**, chẳng hạn ràng buộc `UNIQUE` ở cơ sở dữ liệu.

Tái sử dụng không nhất thiết đồng nghĩa với **ít dòng mã nhất**. Một chương trình có thể ngắn hơn nhưng khó hiểu, khó kiểm thử và khó thay đổi hơn nếu phải truyền quá nhiều cờ vào một hàm «dùng cho mọi trường hợp».

### 1.1. Ba câu hỏi trước khi dùng chung

1. **Có cùng ý nghĩa không?** Hai đoạn mã đều chia hai số, nhưng «tỷ lệ hoàn thành bài học» và «tỷ lệ hoàn tiền» có thể có quy tắc làm tròn, dữ liệu rỗng và hiệu lực khác nhau.
2. **Có cùng lý do thay đổi không?** Khi chính sách sản phẩm đổi, hai nơi đó có luôn phải đổi đồng thời không?
3. **Hợp đồng có ổn định không?** Ta đã biết rõ loại đầu vào, đầu ra, lỗi, tác động phụ và những phần được phép biến thiên chưa?

Nếu chỉ chắc chắn chúng **giống cú pháp**, chưa đủ căn cứ để đưa chúng vào một trừu tượng chung.

### 1.2. Tái sử dụng ở cấp nào?

| Cấp | Ví dụ | Lợi ích | Chi phí cần xét |
| --- | --- | --- | --- |
| Biểu thức | Công thức tính tổng | Đơn giản, dễ nhìn | Đôi khi lặp lại vẫn rõ hơn |
| Hàm riêng trong mô-đun | `chuan_hoa_ma_khoa_hoc` | Gom một quy tắc và kiểm thử được | Thêm một bước gọi/tìm định nghĩa |
| Hàm công khai dùng chung | `tinh_tong_tien` | Một giao diện ổn định cho nhiều nơi gọi | Ràng buộc tương thích khi sửa API |
| Mô-đun hoặc gói | `course_codes`, `progress_rules` | Tập trung năng lực cùng miền | Phụ thuộc giữa các mô-đun |
| Thư viện/nền tảng | Bộ xác thực dữ liệu dùng nhiều dịch vụ | Giảm lặp hiện thực lớn | Phiên bản, cấu hình, triển khai, hỗ trợ |
| Framework tổng quát | Bộ máy quy tắc tự cấu hình | Linh hoạt khi có nhiều nhu cầu đã chứng minh | Rủi ro trừu tượng hóa và chi phí học cao |

**Mức nhỏ nhất đáp ứng nhu cầu hiện tại** thường là điểm khởi đầu dễ kiểm soát.

## 2. Trừu tượng hóa: giữ lại điều ổn định, che đi chi tiết biến đổi

**Trừu tượng hóa** (*abstraction*) là chọn những đặc điểm cần thiết cho một mục tiêu và tạm thời che đi chi tiết triển khai. Một hàm:

```python
def la_ma_khoa_hoc_hop_le(ma: str) -> bool:
    return ma.isascii() and ma.isalnum() and 3 <= len(ma) <= 12
```

cho nơi gọi một câu hỏi có nghĩa: **mã có hợp lệ theo quy tắc này không?** Người dùng hàm không cần sao chép điều kiện mỗi lần.

Nhưng đây mới là một quy tắc **minh họa**, không phải tiêu chuẩn chung cho mọi mã khóa học: nó chấp nhận chuỗi chữ/số ASCII độ dài từ 3 đến 12. Nếu mã thực tế có dấu gạch ngang hoặc Unicode, phải sửa quy tắc và kiểm thử theo hợp đồng nghiệp vụ.

### 2.1. Trừu tượng tốt che chi tiết nào?

Trừu tượng tốt thường che những chi tiết **không cần thiết đối với người gọi**, nhưng vẫn để lộ những lựa chọn **ảnh hưởng đến kết quả quan sát được**:

- Hàm kiểm tra mã nên cho biết **đúng/sai**, nhưng cần tài liệu về **quy tắc được kiểm tra**.
- Hàm tính tiền nên trả giá trị và thông báo lỗi; quy tắc **làm tròn** không được âm thầm thay đổi.
- Hàm lấy dữ liệu qua mạng cần công bố **có I/O, có thể timeout và trả lỗi**; không nên giả làm một phép tính luôn sẵn có.

### 2.2. Trừu tượng không làm biến mất sự phức tạp

Nếu phía dưới một giao diện vẫn có:

- Kết nối mạng có thể bị gián đoạn.
- Truy vấn cơ sở dữ liệu có độ trễ.
- Dữ liệu có thể không tồn tại hoặc thay đổi đồng thời.
- Bộ nhớ và số lượt gọi bị giới hạn.

thì việc đổi tên thành `lay_du_lieu()` **không xóa những giới hạn này**. Một trừu tượng tốt giúp người gọi **không phải biết mọi chi tiết**, nhưng phải công bố đủ chi tiết để dùng **đúng và an toàn**.

## 3. DRY không đồng nghĩa «cấm hai dòng mã giống nhau»

**DRY — Don't Repeat Yourself** hướng tới tránh **nhiều nguồn tri thức có thể mâu thuẫn** về cùng một quy tắc. Một diễn giải hữu ích:

> Một quy tắc có một nơi chịu trách nhiệm chính; những nơi cần quy tắc đó nên dùng nguồn đã được xác định.

Điều này khác với việc cố gắng xóa mọi **đoạn văn bản/cú pháp lặp lại**.

### 3.1. Trùng quy tắc nghiệp vụ: nên cân nhắc gom

Một nền tảng quy định mã khóa học:

- Bỏ khoảng trắng ở đầu/cuối.
- So sánh không phân biệt hoa/thường.
- Không chấp nhận mã rỗng sau chuẩn hóa.

Nếu màn hình tạo khóa, API nhập khóa và tác vụ đồng bộ đều viết lại quy tắc riêng, chúng có thể lệch nhau. Có thể tập trung thành:

```python
def chuan_hoa_ma_khoa_hoc(ma: str) -> str:
    if not isinstance(ma, str):
        raise TypeError("Mã khóa học phải là chuỗi")

    ket_qua = ma.strip().casefold()
    if not ket_qua:
        raise ValueError("Mã khóa học không được rỗng")
    return ket_qua


print(chuan_hoa_ma_khoa_hoc(" CS101 "))  # cs101
print(chuan_hoa_ma_khoa_hoc("cs101"))    # cs101
```

Các nơi gọi dùng cùng hàm khi **cùng chịu hợp đồng chuẩn hóa mã khóa học**. Trong cơ sở dữ liệu, cần phối hợp với cơ chế bảo đảm tính duy nhất tương ứng; dùng hàm trong một tiến trình **không tự ngăn** hai yêu cầu đồng thời tạo bản ghi trùng.

### 3.2. Trùng cú pháp nhưng khác quy tắc: không nên vội gom

Ví dụ:

```python
def du_dieu_kien_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_dieu_kien_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 50
```

Hai hàm hiện cùng dùng ngưỡng 50, nhưng **«qua môn»** và **«nhận học bổng»** có thể do hai nhóm nghiệp vụ quyết định và thay đổi độc lập. Một học kỳ sau, ngưỡng học bổng có thể thành 85 trong khi ngưỡng qua môn vẫn là 50.

Ép chúng gọi chung một hàm tên `du_dieu_kien(diem)` với ngưỡng được cố định bên trong sẽ làm **hai quy tắc khác nhau phụ thuộc vô lý vào nhau**.

Nếu cần chia sẻ một phép so sánh cơ bản, ta có thể dùng hàm rất nhỏ nhận `nguong`, nhưng chưa chắc nó đem lại lợi ích hơn biểu thức `diem >= nguong`. Việc tạo hàm chỉ để bọc một toán tử phổ biến có thể làm chương trình **khó đọc hơn**.

### 3.3. Hai loại trùng lặp

| Loại | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Trùng tri thức/quy tắc** | Cùng một luật phải sửa đồng thời ở nhiều nơi | Gom về một nguồn trách nhiệm đáng tin cậy |
| **Trùng hiện thực ngẫu nhiên** | Đang giống cú pháp nhưng lý do thay đổi khác | Có thể giữ riêng; theo dõi sự phát triển |

Vì vậy, **đôi khi nhân đôi một đoạn ngắn là quyết định có chủ ý**, nhằm tránh liên kết những chính sách độc lập.

## 4. YAGNI và KISS: chưa cần thì đừng xây trước

**YAGNI — You Aren't Gonna Need It** nhắc người lập trình không nên hiện thực năng lực **chỉ vì tưởng tượng rằng tương lai có thể cần**. **KISS — Keep It Simple** nhấn mạnh chọn giải pháp dễ hiểu, vừa đủ để giải bài toán.

Giả sử hiện tại chỉ có một định dạng báo cáo tiến độ được trả dưới dạng JSON:

```python
def tao_bao_cao_tien_do(da_xong: int, tong: int) -> dict[str, int]:
    if not 0 <= da_xong <= tong:
        raise ValueError("Số bài không hợp lệ")
    return {"completed": da_xong, "total": tong}
```

Nếu yêu cầu chỉ là tạo bản ghi dữ liệu, chưa có lý do rõ để lập tức viết:

```text
AbstractReportFormatter
  ├── JsonFormatter
  ├── XmlFormatter
  ├── CsvFormatter
  ├── BinaryFormatter
  └── PluginFormatterRegistry
```

Một kiến trúc như vậy có thể có lý khi sản phẩm đã có **nhiều định dạng thật**, cần plugin từ đối tác hoặc có hợp đồng mở rộng dài hạn. Nhưng ở bài toán một định dạng, nó tạo thêm tên, lớp, điểm cấu hình và kiểm thử mà **chưa đem lại giá trị**.

### 4.1. YAGNI không có nghĩa bỏ qua khả năng thay đổi

Đừng xây trước tính năng chưa được xác nhận, nhưng vẫn nên:

- Đặt tên rõ ràng.
- Viết hợp đồng đầu vào/đầu ra.
- Giữ logic thuần tách khỏi I/O nếu hợp lý.
- Viết kiểm thử cho hành vi hiện tại.
- Tránh ràng buộc các chính sách độc lập vào nhau.

Các việc này giúp **thay đổi sau dễ hơn** mà không cần một «framework dự phòng cho mọi tương lai».

### 4.2. Cái giá của tổng quát hóa trước nhu cầu

| Thứ được thêm trước | Chi phí có thể phát sinh |
| --- | --- |
| Nhiều tham số mặc định | Khó hiểu tổ hợp cấu hình hợp lệ |
| Cờ Boolean điều khiển nhiều nhánh | Nhiều trạng thái và đường thực thi cần thử |
| Giao diện/lớp trừu tượng không có biến thể thật | Thêm bước điều hướng khi đọc mã |
| Plugin registry chỉ dùng một plugin | Cơ chế khởi tạo, lỗi đăng ký, cấu hình |
| Hệ thống sự kiện nội bộ quá sớm | Khó truy vết dữ liệu và thứ tự thực thi |
| Bộ máy quy tắc tự cấu hình | Logic nghiệp vụ bị phân tán vào cấu hình |

Tổng quát hóa là **một khoản đầu tư**; nên có một nhu cầu đủ cụ thể để biện minh cho chi phí đó.

## 5. Khi nào hai đoạn mã nên cùng gọi một hàm?

Ta có thể đánh giá bằng **ngữ nghĩa** và **hướng thay đổi**, thay vì dùng tiêu chí «giống nhau bao nhiêu dòng».

### 5.1. Dấu hiệu đáng trích xuất

Một phần chung là ứng viên tốt khi:

1. Hai nơi thực hiện **cùng một quy tắc** và kỳ vọng kết quả giống nhau.
2. Khi quy tắc đổi, **cả hai nơi bắt buộc cùng đổi**.
3. Giao diện phần chung có **tên và tham số mang ý nghĩa miền nghiệp vụ**.
4. Đầu vào/đầu ra và xử lý lỗi có thể định nghĩa rõ.
5. Nó có thể được kiểm thử độc lập.
6. Phân tách giúp giảm sai lệch hoặc giảm đáng kể chi phí bảo trì.

### 5.2. Dấu hiệu nên giữ tách biệt

Nên thận trọng khi:

- Hai nơi có **chủ sở hữu hoặc quy tắc thay đổi khác nhau**.
- Việc gom phải bổ sung nhiều cờ như `for_admin`, `strict`, `legacy_mode`.
- Hàm chung phải biết **chi tiết giao diện của nhiều tầng** khác nhau.
- Độ phức tạp của việc gọi chung lớn hơn phần mã được thay thế.
- Khác biệt thật sự còn chưa rõ, hoặc mới có một trường hợp sử dụng.

### 5.3. Không có số lần trùng «thần kỳ»

Một kinh nghiệm thường được nhắc tới là «đợi có ba trường hợp rồi mới trừu tượng hóa» (*rule of three*). Đây **không phải định lý**, cũng không phải quy tắc bắt buộc. Hai trường hợp có quy tắc pháp lý/tài chính **phải thống nhất** có thể đủ để gom ngay. Ngược lại, năm đoạn mã hình thức giống nhau nhưng năm chính sách độc lập có thể nên giữ riêng.

Thứ cần theo dõi là **bằng chứng về sự ổn định của phần chung**, không đơn thuần là bộ đếm số lần sao chép.

## 6. Tình huống minh họa: hai màn hình tiến độ

Một nền tảng khoa học máy tính có:

- Màn hình **học viên**: hiển thị tỷ lệ hoàn thành các bài bắt buộc.
- Màn hình **quản trị**: thống kê tỷ lệ hoàn thành theo một tập bài được cấu hình cho báo cáo.

Ban đầu cả hai đều chia «số bài đã hoàn thành / tổng số bài». Ta sẽ thiết kế theo từng mức để tránh gom nhầm chính sách.

### 6.1. Mức 1 — Hai chức năng vẫn độc lập

```python
def tien_do_hoc_vien(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None  # Chưa có bài bắt buộc: chưa tính được tỷ lệ.

    done = len(required_ids & completed_ids)
    return done / len(required_ids)


def tien_do_bao_cao(
    selected_ids: set[int],
    completed_ids: set[int],
) -> float:
    if not selected_ids:
        return 0.0  # Quy ước riêng cho báo cáo.

    done = len(selected_ids & completed_ids)
    return done / len(selected_ids)
```

Hai hàm có logic tương tự nhưng **quy ước tập rỗng khác nhau**:

- Màn hình học viên trả `None` khi không có bài bắt buộc.
- Báo cáo quản trị trả `0.0` để tính toán thống kê theo chính sách của báo cáo.

Đây là **hai hợp đồng khác nhau**. Không nên xóa khác biệt bằng cách ép cả hai dùng chung quy tắc tập rỗng mà không xin xác nhận nghiệp vụ.

### 6.2. Mức 2 — Trích xuất phần toán học có hợp đồng ổn định

Phần chung thực sự: cho **tập bài cần xét không rỗng**, số bài hoàn thành phải được tính bằng **giao hai tập** rồi chia cho tổng số bài cần xét.

```python
def ty_le_tap_hop(
    target_ids: set[int],
    completed_ids: set[int],
) -> float:
    """Tỷ lệ hoàn thành trên tập mục tiêu không rỗng.

    Không xử lý chính sách khi tập mục tiêu rỗng.
    Không thay đổi hai đối số.
    """
    if not target_ids:
        raise ValueError("Tập mục tiêu phải có ít nhất một mục")

    done = len(target_ids & completed_ids)
    return done / len(target_ids)


def tien_do_hoc_vien(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None
    return ty_le_tap_hop(required_ids, completed_ids)


def tien_do_bao_cao(
    selected_ids: set[int],
    completed_ids: set[int],
) -> float:
    if not selected_ids:
        return 0.0
    return ty_le_tap_hop(selected_ids, completed_ids)
```

Giờ có **một nguồn sự thật cho quy tắc toán học**, nhưng hai **chính sách dữ liệu rỗng** vẫn thuộc đúng nơi chịu trách nhiệm.

**Chú ý:** phép toán dựa trên `set` phù hợp khi ID bài học cần được **đếm duy nhất**. Nếu sản phẩm muốn đếm từng lần làm bài, số lượt nộp hoặc lịch sử học lại, cần một mô hình dữ liệu khác. Không nên dùng hàm này chỉ vì tên «tiến độ» nghe tương tự.

### 6.3. Mức 3 — Khi nào đưa phần chung vào mô-đun?

Nếu hàm `ty_le_tap_hop` chỉ được gọi trong một mô-đun, có thể để nó làm **hàm hỗ trợ nội bộ**.

Nếu một nhóm chức năng ổn định dùng chung nó ở nhiều nơi, có thể đặt:

```text
learning/
  progress_rules.py       Hàm tính và hợp đồng tiến độ
  student_view.py         Chính sách hiển thị học viên
  admin_report.py         Chính sách thống kê quản trị
```

Đây là **sơ đồ tổ chức ví dụ**, không phải yêu cầu tạo các tệp trên đĩa.

### 6.4. Vì sao không gom toàn bộ hai màn hình thành một hàm?

Một thiết kế đáng nghi là:

```python
# Minh họa kiểu API KHÓ BẢO TRÌ; không phải phương án đề xuất.
def progress(
    target_ids,
    completed_ids,
    for_admin=False,
    zero_if_empty=False,
    include_optional=False,
    percent=False,
    legacy=False,
):
    ...
```

Hàm này đẩy **các quyết định không liên quan** vào một điểm: nguồn bài học, đối tượng sử dụng, cách xử lý tập rỗng, định dạng phần trăm và chế độ tương thích. Người gọi phải nhớ tổ hợp cờ nào có nghĩa; người sửa phải kiểm thử những nhánh có thể tương tác.

**Giải pháp đơn giản hơn** là dùng chung hạt nhân ổn định, còn chính sách riêng được giữ ở hàm gọi.

## 7. Nhân đôi có chủ ý: giống cú pháp nhưng khác lý do thay đổi

Xét hai quy tắc:

```python
def du_diem_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 50
```

Ngày hôm nay hai biểu thức bằng nhau. Nhưng trong kế hoạch tương lai:

- Quy tắc qua môn thuộc đội xây dựng nội dung và đánh giá.
- Quy tắc học bổng thuộc đội phụ trách tài trợ và chính sách.

Nếu đội học bổng nâng ngưỡng lên 85 thì:

```python
def du_diem_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 85
```

Đây là một **thay đổi hợp lệ**. Hai nơi có cùng cú pháp trước đó không có nghĩa chúng phải chia sẻ một **hằng số nghiệp vụ**.

### 7.1. Dạng sai: dùng chung vì cùng con số

```python
# Ví dụ thiết kế sai về trách nhiệm:
COMMON_PASS_THRESHOLD = 50

def du_diem_qua_mon(diem: int) -> bool:
    return diem >= COMMON_PASS_THRESHOLD

def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= COMMON_PASS_THRESHOLD
```

Nếu một nhóm đổi `COMMON_PASS_THRESHOLD` để sửa học bổng, họ vô tình đổi cả quy tắc qua môn.

### 7.2. Dạng đúng hơn: cùng toán tử, hai chính sách

Nếu cả hai bên thực sự dùng cùng **một cơ chế kiểm tra ngưỡng**, việc viết `diem >= nguong` trực tiếp đã đủ dễ hiểu; không nhất thiết phải tạo một hàm helper chỉ để tránh ba ký tự lặp.

Nếu kiểm tra ngưỡng có thêm xử lý phức tạp và ổn định (ví dụ chuẩn hóa thang điểm), khi ấy ta mới cân nhắc một phần chung có **hợp đồng rõ**, trong khi ngưỡng riêng vẫn do từng chính sách sở hữu.

## 8. Tránh «hàm dùng được cho mọi thứ» bằng cách giữ mức trừu tượng phù hợp

Một hàm tốt nên có **một trách nhiệm dễ đặt tên**. Nếu muốn làm quá nhiều công việc bằng một hàm, dấu hiệu nhận biết thường là:

- Tên rất rộng như `process_data`, `handle_anything`.
- Nhiều cờ lựa chọn hành vi.
- Tham số có thể chứa nhiều kiểu không liên quan.
- Hàng loạt `if` để phân nhánh theo mục đích người gọi.
- Kết quả có nhiều hình dạng, khó đoán theo kiểu.

### 8.1. Cờ Boolean có thể làm API khó hiểu

```python
# API dễ gây nhầm:
def lay_bai_hoc(course_id, include_hidden=False, as_dict=False):
    ...

# Người đọc phải tra lại: hai False này mang ý nghĩa gì?
lay_bai_hoc(7, False, False)
```

Với một lựa chọn nhỏ, tên keyword giúp rõ hơn:

```python
lay_bai_hoc(7, include_hidden=False, as_dict=False)
```

Tuy nhiên, nếu hai cờ làm thay đổi **nguồn dữ liệu, quyền truy cập và kiểu kết quả**, đó có thể là dấu hiệu nên **tách hàm theo trách nhiệm**, không chỉ đổi cách truyền đối số.

### 8.2. Bao nhiêu tổ hợp cấu hình?

Với `k` cờ Boolean độc lập, số cấu hình có thể là:

$$
2^k.
$$

Ví dụ 5 cờ tạo **32 tổ hợp** lý thuyết. Không phải mọi tổ hợp đều cần một test riêng hoặc đều hợp lệ, nhưng con số này cho thấy rủi ro khi một hàm ôm nhiều lựa chọn độc lập.

Nếu hai cờ không thể cùng bật, phải kiểm tra sự kết hợp. Nếu kiểu trả về phụ thuộc ba cờ khác nhau, người gọi khó xác định **một hợp đồng ổn định**.

### 8.3. Khi nào tham số cấu hình là hợp lý?

Tham số phù hợp khi biến thiên là **một phần tự nhiên của cùng thao tác**:

```python
def gioi_han_diem(
    diem: int, *, lower: int = 0, upper: int = 100
) -> int:
    if lower > upper:
        raise ValueError("Khoảng không hợp lệ")
    return max(lower, min(diem, upper))


print(gioi_han_diem(120))              # 100
print(gioi_han_diem(120, upper=150))   # 120
```

`lower` và `upper` là **dữ liệu của cùng quy tắc giới hạn**, không phải hai công tắc biến hàm thành một chức năng hoàn toàn khác.

Ngược lại, `do_payment=True` trong một hàm đọc tiến độ học tập sẽ khiến ranh giới trách nhiệm trở nên khó hiểu.

## 9. Tính kết dính và độ phụ thuộc giữa các mô-đun

Hai khái niệm hữu ích khi đánh giá thiết kế:

- **Cohesion (tính kết dính):** các chức năng trong một đơn vị liên quan chặt chẽ đến cùng trách nhiệm hay không.
- **Coupling (độ phụ thuộc):** một đơn vị cần biết bao nhiêu chi tiết của những đơn vị khác để hoạt động.

**Mục tiêu thông thường:** mỗi mô-đun có **trách nhiệm rõ** (cohesion cao) và có **giao diện phụ thuộc phù hợp** (coupling được kiểm soát).

### 9.1. Ví dụ ranh giới hợp lý

```text
┌────────────────────┐     ┌────────────────────┐
│ HTTP / CLI         │────▶│ Dịch vụ tiến độ     │
│ nhận yêu cầu       │     │ quy tắc nghiệp vụ  │
└────────────────────┘     └─────────┬──────────┘
                                     │
                       ┌─────────────┴─────────────┐
                       ▼                           ▼
              ┌─────────────────┐        ┌─────────────────┐
              │ Hàm tính tỷ lệ  │        │ Kho dữ liệu      │
              │ không có I/O    │        │ đọc/ghi CSDL     │
              └─────────────────┘        └─────────────────┘
```

Lớp điều phối HTTP biết cách nhận yêu cầu, dịch vụ biết quy tắc nghiệp vụ, kho dữ liệu biết truy vấn. Một hàm tính tỷ lệ **không cần biết** tên endpoint hay chuỗi kết nối CSDL.

### 9.2. Ví dụ độ phụ thuộc không cần thiết

```python
# Minh họa quan hệ phụ thuộc khó bảo trì:
def tinh_tien_do_tu_http(request, db_connection, ui_theme):
    # Đọc cookie, kiểm tra quyền, truy vấn DB, tính tỷ lệ,
    # tạo HTML và ghi log ở cùng một hàm.
    ...
```

Muốn sử dụng lại công thức tính tiến độ trong một chương trình batch, ta lại phải tạo `request` giả và `ui_theme` dù chúng **không liên quan tới toán học của tiến độ**. Đây là dấu hiệu trộn nhiều trách nhiệm.

### 9.3. Một mô-đun chung không nên trở thành «ngăn kéo mọi thứ»

Tên như `utils.py` hoặc `common.py` không tự sai, nhưng nếu trong đó vừa có hàm tính toán, thao tác CSDL, phân quyền, mạng và xử lý HTML, những thành phần **không cùng lý do thay đổi** sẽ bị buộc vào một nơi.

Nên ưu tiên mô-đun có tên theo **năng lực hoặc miền trách nhiệm**, chẳng hạn `course_codes.py` hoặc `progress_rules.py` khi các nhóm hàm thực sự gắn kết.

## 10. Phụ thuộc một chiều và tránh import vòng

Khi nhiều mô-đun gọi lẫn nhau, thiết kế tái sử dụng có thể tạo **đồ thị phụ thuộc**. Một cấu trúc dễ hiểu thường có hướng phụ thuộc rõ:

```mermaid
flowchart TD
    A["api.py"] --> B["progress_service.py"]
    B --> C["progress_rules.py"]
    B --> D["progress_repository.py"]
    C --> E["Kiểu dữ liệu miền"]
    D --> E
```

Đây là **sơ đồ minh họa**, không phải một cấu trúc bắt buộc cho mọi dự án.

Nếu `progress_rules.py` lại import `api.py` để đọc tham số HTTP, việc thay giao diện có thể tác động ngược tới logic nghiệp vụ. Nếu các mô-đun import nhau ngay lúc nạp, Python còn có thể gặp **circular import** và trạng thái khởi tạo chưa hoàn chỉnh.

### 10.1. Cách cải thiện phụ thuộc

- Đưa **kiểu dữ liệu/khái niệm chung ổn định** vào một tầng có trách nhiệm phù hợp.
- Truyền **giá trị** hoặc **giao diện hẹp** thay vì để logic nội bộ import toàn bộ lớp giao diện.
- Hạn chế khởi tạo kết nối mạng/CSDL trong một mô-đun chỉ dùng để chứa hàm toán học.
- Nếu chỉ có một vòng import do cách chia mô-đun quá nhỏ, cân nhắc **gộp lại** thay vì tạo thêm lớp trừu tượng.

**Không phải mọi vòng phụ thuộc đều giải quyết bằng cách thêm interface.** Đôi khi nguyên nhân là các chức năng vốn nên cùng nằm trong một mô-đun.

### 10.2. Chỉ nên tách mô-đun nếu việc tách làm sáng trách nhiệm

Một hệ thống có mười hàm nhỏ cùng giải một bài toán hẹp có thể dễ hiểu hơn khi để trong một module duy nhất. Việc biến mỗi hàm thành một tệp riêng tăng chi phí điều hướng mà không làm rõ thêm ranh giới.

## 11. Hợp đồng hàm ổn định quan trọng hơn tên gọi tổng quát

Một hàm dùng chung là một **lời hứa** với những nơi gọi. Cần mô tả:

1. **Miền đầu vào:** kiểu dữ liệu, giá trị hợp lệ, trường hợp rỗng.
2. **Kết quả:** giá trị trả về và ý nghĩa.
3. **Lỗi:** khi nào báo lỗi, loại lỗi nào.
4. **Tác động phụ:** có sửa đối số, ghi CSDL, gọi mạng hay không.
5. **Tính quyết định:** với cùng đầu vào có cùng kết quả không.
6. **Chi phí:** cần chú ý độ phức tạp, số truy vấn, phân trang hoặc giới hạn tài nguyên.

### 11.1. Hàm tính toán có hợp đồng rõ

```python
def ty_le_hop_le(da_xong: int, tong: int) -> float:
    """Tỷ lệ trên một tập mục tiêu không rỗng.

    Yêu cầu: 0 <= da_xong <= tong và tong > 0.
    Trả float trong [0, 1]; không sửa trạng thái ngoài.
    """
    if type(da_xong) is not int or type(tong) is not int:
        raise TypeError("Cần hai số nguyên")
    if not 0 <= da_xong <= tong or tong == 0:
        raise ValueError("Yêu cầu 0 <= da_xong <= tong, tong > 0")
    return da_xong / tong


print(ty_le_hop_le(3, 4))  # 0.75
```

Khi cần hai chính sách khác nhau cho mẫu số bằng 0, ta có thể xử lý **ở hai nơi gọi**, thay vì thêm cờ:

```python
def ty_le_cho_hoc_vien(da_xong: int, tong: int) -> float | None:
    if tong == 0:
        return None
    return ty_le_hop_le(da_xong, tong)


def ty_le_cho_bao_cao(da_xong: int, tong: int) -> float:
    if tong == 0:
        return 0.0
    return ty_le_hop_le(da_xong, tong)
```

**Lưu ý:** hai hàm bao ở trên minh họa cách tách chính sách mẫu số rỗng; nếu dữ liệu có thể âm hoặc không hợp lệ, lớp nhận đầu vào vẫn phải xác thực theo hợp đồng, kể cả ở nhánh `tong == 0`.

### 11.2. Tránh kiểu trả về thay đổi theo cờ

Một API trả `float` khi `as_percent=False` nhưng trả chuỗi `"75%"` khi `as_percent=True` khiến người gọi phải xét nhiều kiểu kết quả.

Một thiết kế rõ hơn:

```python
def dinh_dang_phan_tram(ty_le: float) -> str:
    if not 0.0 <= ty_le <= 1.0:
        raise ValueError("Tỷ lệ phải trong [0,1]")
    return f"{ty_le * 100:.1f}%"


print(dinh_dang_phan_tram(0.75))  # 75.0%
```

Tách **tính toán** khỏi **trình bày** để có thể dùng kết quả dạng số trong thống kê, SQL, JSON hoặc hiển thị mà không phải đoán kiểu.

## 12. Trích xuất hàm theo các bước nhỏ và có kiểm chứng

**Refactor** là cải tổ cấu trúc bên trong mã mà **giữ nguyên hành vi quan sát được** theo hợp đồng hiện có. Trích xuất hàm là một phép refactor, nhưng nếu vô tình thay đổi quy tắc xử lý, ta đã thay hành vi chứ không chỉ refactor.

### 12.1. Quy trình an toàn

1. **Ghi hành vi hiện tại**: đầu vào, đầu ra, lỗi, tác động phụ.
2. **Viết kiểm thử** cho trường hợp chuẩn và trường hợp biên.
3. **So sánh các nơi lặp** để xác định phần chung và phần riêng.
4. **Tách một hàm nhỏ**, giữ nguyên ý nghĩa các bước.
5. **Chuyển một nơi gọi** sang hàm mới và kiểm tra.
6. **Chuyển những nơi gọi còn lại** nếu chúng thực sự cùng hợp đồng.
7. **Đặt tên và tài liệu rõ**, xóa mã cũ sau khi xác nhận không còn dùng.
8. **Đo lại hiệu năng/quan sát tác động phụ** nếu thay đổi đường truy vấn hoặc vòng lặp.

### 12.2. Không «dọn sạch» và «đổi chính sách» cùng lúc

Ví dụ, khi đang trích xuất phần chuẩn hóa mã khóa học, đừng đồng thời đổi quy tắc từ «không phân biệt hoa thường» sang «có phân biệt» mà không phân biệt hai mục tiêu:

- **Refactor:** giữ nguyên hợp đồng.
- **Thay đổi nghiệp vụ:** chủ động thay hợp đồng và cập nhật kiểm thử.

Tách các thay đổi thành bước nhỏ giúp kiểm tra **nguyên nhân lỗi**, đặc biệt trong hệ thống có nhiều nhóm phát triển.

### 12.3. Hợp đồng hàm là giao diện, không chỉ là phép tính

Nếu một hàm đang trả `None` cho trường hợp không có dữ liệu, đổi thành `0.0` có thể khiến giao diện hiển thị «0%» thay vì «chưa có dữ liệu». Cùng là một con số/kiểu đơn giản, nhưng ý nghĩa sản phẩm đã thay đổi.

Khi refactor, phải giữ những **trường hợp biên** này hoặc xem thay đổi là một quyết định nghiệp vụ riêng.

## 13. Tái sử dụng trong SQL và cơ sở dữ liệu: không chỉ gom hàm Python

Trong hệ thống thực, một quy tắc duy nhất phải được thực hiện **đúng tại nơi có thể bảo đảm nó**. Chẳng hạn, «một học viên chỉ có một đăng ký còn hiệu lực cho mỗi khóa» không thể được bảo đảm trên toàn hệ thống chỉ bằng set trong một tiến trình ứng dụng.

### 13.1. Ràng buộc ngay tại nguồn dữ liệu

Nếu quy tắc là **mỗi cặp học viên–khóa học có tối đa một đăng ký**, ta có thể đặt khóa chính ghép:

```sql
CREATE TABLE enrollment (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
```

Đây là **một ví dụ bảng tối giản**: trong hệ thống thực nên có khóa ngoại tới bảng học viên/khóa học và các ràng buộc trạng thái phù hợp. Khi cho phép nhiều **lần đăng ký theo thời gian**, khóa duy nhất phải thay đổi theo định nghĩa nghiệp vụ.

Lý do đưa tính duy nhất xuống cơ sở dữ liệu: hai yêu cầu đồng thời có thể cùng kiểm tra «chưa có» rồi cùng thêm. Một ràng buộc duy nhất ở tầng lưu trữ giúp chặn bản ghi trùng khi hệ quản trị xử lý các ghi cạnh tranh.

### 13.2. Đừng tạo một helper truy vấn «đa năng» làm mọi bảng giống nhau

```python
# Ví dụ API dễ bị lạm dụng:
def universal_query(table, fields, joins, filters, group_by, order_by, ...):
    ...
```

Một hàm xây dựng SQL tổng quát có thể cần thiết khi làm thư viện cơ sở dữ liệu, nhưng với vài truy vấn nghiệp vụ, nó có thể:

- Che lấp **hình dạng truy vấn**.
- Khó kiểm soát quyền và cột được phép sử dụng.
- Làm mất hiệu quả của các chỉ mục.
- Khó truy dấu vì câu SQL được tạo động từ nhiều tầng.

Đôi khi một hàm chuyên trách như `lay_dang_ky_theo_hoc_vien(id)` vừa rõ nghĩa vừa an toàn hơn. Có thể tái sử dụng **thư viện truy cập dữ liệu sẵn có** mà không tự xây thêm một framework tương đương.

### 13.3. Cẩn thận với N+1 query khi tách hàm

Một hàm tiện lợi:

```python
def lay_tieu_de_khoa_hoc(course_id: int) -> str:
    """Minh họa hàm truy vấn CSDL theo một ID."""
    ...
```

nếu được gọi trong vòng lặp qua 100 đăng ký có thể tạo ra **100 truy vấn**. Việc tạo hàm dùng chung không làm giảm số lần I/O; nó chỉ che nơi thực hiện.

Giải pháp thường là hỗ trợ **batch** khi nhu cầu thật xuất hiện:

```text
Trước:  100 lần gọi lay_tieu_de_khoa_hoc(id)
Sau:      1 lần gọi lay_tieu_de_nhieu_khoa_hoc(ids)
```

Không phải lúc nào cũng đúng một truy vấn vì còn giới hạn tham số, phân quyền, phân trang và khả năng hệ quản trị; nhưng nguyên lý là **thiết kế giao diện phù hợp mẫu sử dụng thực**, thay vì gọi lại một thao tác đắt nhiều lần.

## 14. Trừu tượng hóa có thể che chi phí thuật toán

Phân tích hiệu năng của một lời gọi phải tính **công việc thực sự bên trong hàm**, không dựa vào tên hoặc số dòng mã.

```python
def co_hoc_vien(ids: list[int], target: int) -> bool:
    return target in ids
```

Đối với list dài `n`, kiểm tra thành viên thường cần duyệt tuyến tính, nên tệ nhất `O(n)`. Nếu gọi trong một vòng lặp qua `m` học viên:

$$
T(m,n)=O(mn).
$$

Nếu thực sự cần nhiều phép tra cứu thành viên trên **cùng một tập ID**, có thể dựng set một lần:

```python
def danh_dau_ma_da_dang_ky(
    query_ids: list[int],
    registered_ids: list[int],
) -> list[bool]:
    registered = set(registered_ids)
    return [course_id in registered for course_id in query_ids]


print(danh_dau_ma_da_dang_ky([7, 9, 8], [7, 8]))
# [True, False, True]
```

Hàm trên minh họa kiểm tra các mã khóa học có thuộc tập mã đã đăng ký hay không. Theo mô hình hash trung bình, chi phí khoảng `O(m+n)` với `m` truy vấn và `n` phần tử đầu vào của set, đổi lại cần `O(n)` bộ nhớ.

### 14.1. Tối ưu không đồng nghĩa viết helper tổng quát

Thay list bằng set để phù hợp mẫu tra cứu là **quyết định cấu trúc dữ liệu**. Nó có thể mang lại lợi ích lớn hơn việc gộp hai hàm có vài dòng tương tự.

### 14.2. Tầng trừu tượng nên công bố chi phí quan trọng

Nếu `get_course(course_id)` luôn gọi mạng, tên và tài liệu nên thể hiện rằng đây là **I/O có thể lỗi và có độ trễ**. Không nên để người gọi tưởng đó chỉ là truy cập một dict trong bộ nhớ.

Đối với luồng dữ liệu lớn, hàm trả **toàn bộ danh sách** có thể phải giữ nhiều bộ nhớ. Có thể cần **iterator/generator**, phân trang hoặc giới hạn số phần tử — nhưng chỉ nên thêm cơ chế tương ứng khi yêu cầu và mô hình truy cập đã đủ rõ.

## 15. Dependency injection: khi nào là hữu ích, khi nào là quá mức?

**Dependency injection** nghĩa là một đơn vị nhận những phụ thuộc cần dùng từ bên ngoài thay vì tự tạo hoặc tự tìm mọi thứ bên trong. Nó có thể giúp kiểm thử logic mà không cần CSDL hoặc mạng thật.

### 15.1. Trường hợp hữu ích: thay nguồn dữ liệu trong kiểm thử

```python
from collections.abc import Callable


def trang_thai_khoa_hoc(
    course_id: int,
    fetch_status: Callable[[int], str | None],
) -> str:
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("ID khóa học không hợp lệ")

    status = fetch_status(course_id)
    return "NOT_FOUND" if status is None else status


fake_store = {7: "PUBLISHED", 8: "DRAFT"}


def fake_fetch(course_id: int) -> str | None:
    return fake_store.get(course_id)


print(trang_thai_khoa_hoc(7, fake_fetch))    # PUBLISHED
print(trang_thai_khoa_hoc(999, fake_fetch))  # NOT_FOUND
```

Hàm chỉ cần một **callback hẹp**: lấy trạng thái theo ID. Nó có thể được kiểm thử không cần dựng hệ thống CSDL thật.

### 15.2. Không cần tạo một framework DI cho một callback

Khi nhu cầu chỉ là truyền một hàm, có thể truyền trực tiếp như ví dụ. Một hệ thống với hàng chục phụ thuộc, cấu hình theo môi trường và vòng đời đối tượng phức tạp có thể cần **container DI**; nhưng với một bài toán nhỏ, container đó có thể tăng chi phí học và gỡ lỗi.

### 15.3. Đừng trừu tượng hóa phụ thuộc chỉ để có một mock

Nếu một hàm thuần nhận các số nguyên, việc tạo interface, mock, factory và repository cho phép cộng hai số là không cần thiết.

Ngược lại, khi một đơn vị **thực sự cần gọi dịch vụ ngoài**, thay thế phụ thuộc bằng một giả lập có thể giúp kiểm tra:

- Trường hợp tìm thấy/không tìm thấy.
- Timeout hoặc lỗi không sẵn sàng.
- Hành vi retry có giới hạn.
- Cách chuyển đổi lỗi hạ tầng thành lỗi nghiệp vụ.

Điểm mấu chốt là **lợi ích cụ thể của khả năng thay thế**.

## 16. Thiết kế mở rộng khi đã có bằng chứng về biến thể thật

Nếu hệ thống thực sự có nhiều chiến lược với **cùng hợp đồng**, ta có thể dùng hàm bậc cao, protocol hoặc các đối tượng chiến lược. Không nên áp dụng từ đầu khi chưa có nhu cầu.

### 16.1. Ví dụ nhiều cách xếp hạng khóa học

```python
from collections.abc import Callable


def sap_xep_khoa_hoc(
    courses: list[dict[str, int]],
    key: Callable[[dict[str, int]], tuple[int, int]],
) -> list[dict[str, int]]:
    return sorted(courses, key=key)


courses = [
    {"id": 7, "lessons": 5, "learners": 100},
    {"id": 8, "lessons": 12, "learners": 80},
    {"id": 9, "lessons": 12, "learners": 120},
]

# Theo số bài giảm dần, nếu hòa thì ID tăng.
by_lessons = sap_xep_khoa_hoc(
    courses, key=lambda c: (-c["lessons"], c["id"])
)

# Theo số học viên giảm dần, nếu hòa thì ID tăng.
by_learners = sap_xep_khoa_hoc(
    courses, key=lambda c: (-c["learners"], c["id"])
)

print([c["id"] for c in by_lessons])   # [8, 9, 7]
print([c["id"] for c in by_learners])  # [9, 7, 8]
```

Ở đây hai biến thể đã rõ: **cùng thao tác sắp xếp**, nhưng **khóa xếp hạng khác nhau**. Truyền hàm `key` vào `sorted` là cơ chế đã có sẵn trong ngôn ngữ, không cần xây một bộ máy plugin mới.

### 16.2. Có khi không cần viết wrapper

Trong ví dụ trên, người gọi cũng có thể dùng **`sorted(courses, key=...)` trực tiếp**. Nếu wrapper `sap_xep_khoa_hoc` chỉ chuyển tham số mà không thêm hợp đồng có ích, nó có thể là **lớp trung gian thừa**.

Wrapper hữu ích hơn khi nó cung cấp **validation, tiêu chí phá hòa bắt buộc, logging có mục đích hoặc quy tắc nghiệp vụ ổn định** mà mọi nơi gọi phải dùng chung.

### 16.3. Dấu hiệu đã tới lúc có chiến lược riêng

Một trừu tượng kiểu chiến lược đáng cân nhắc khi:

- Có từ hai hiện thực thực sự, không chỉ giả định.
- Chúng nhận/trả theo **cùng giao diện có nghĩa**.
- Người gọi **cần chọn** chiến lược tại một điểm rõ.
- Tính đúng và hiệu năng của mỗi chiến lược có thể kiểm thử riêng.
- Có đủ bằng chứng rằng việc mở rộng trong cùng mô hình sẽ tiếp diễn.

Nếu mỗi chiến lược có đầu vào, lỗi, vòng đời và tác động phụ khác nhau hoàn toàn, ép chúng vào một interface chung có thể làm giao diện trở nên mơ hồ.

## 17. Quy tắc «ít phụ thuộc nhất» và khả năng thay đổi

Thiết kế tốt không phải là không có phụ thuộc nào, mà là **phụ thuộc đúng vào những điều ổn định**.

### 17.1. Hai kiểu thay đổi

**Thay đổi hiện thực:** ví dụ tối ưu một hàm kiểm tra thành viên từ list sang set nhưng kết quả phải giữ nguyên.

**Thay đổi chính sách:** ví dụ khóa học hoàn thành khi đạt 100% bài bắt buộc, nhưng một trường hợp đặc biệt cho phép bỏ qua vài bài.

Hai loại thay đổi có phạm vi khác nhau:

- Có thể trừu tượng hóa **hiện thực**, để người gọi không biết cách tối ưu.
- Nhưng phải **công bố quyết định nghiệp vụ** nếu nó ảnh hưởng ý nghĩa kết quả.

Một trừu tượng thích hợp tránh để thay đổi hiện thực làm vỡ nơi gọi, nhưng không giả định rằng mọi chính sách sẽ mãi giống nhau.

### 17.2. Phân chia theo «lý do thay đổi»

| Trách nhiệm | Khi nào thay đổi? | Nên tách khỏi |
| --- | --- | --- |
| Chuẩn hóa mã khóa học | Quy tắc mã định danh đổi | Giao diện HTML, truy vấn cụ thể |
| Tính tỷ lệ | Quy tắc tính kết quả đổi | HTTP, cách lưu dữ liệu |
| Phân quyền | Chính sách vai trò/người dùng đổi | Hàm toán học thuần |
| Truy vấn CSDL | Lược đồ, chỉ mục, đường đọc đổi | Định dạng giao diện |
| Trình bày phần trăm | Ngôn ngữ, số chữ số thập phân đổi | Bản thân phép chia |

**Một lý do thay đổi** là một thước đo hữu ích, không phải quy tắc cơ học rằng mọi hàm chỉ được chứa đúng một câu lệnh.

## 18. Kiểm thử phần chung và phần riêng: bảo vệ cả hai hợp đồng

Khi tách hàm, cần bảo đảm:

1. Phần chung thực hiện **đúng quy tắc chung**.
2. Mỗi nơi gọi vẫn giữ **quy tắc riêng**.
3. Những trường hợp biên không bị thay đổi ngoài ý muốn.

### 18.1. Kiểm thử hạt nhân tỷ lệ

```python
def test_ty_le_tap_hop() -> None:
    assert ty_le_tap_hop({1, 2, 3}, {1, 3, 99}) == 2 / 3
    assert ty_le_tap_hop({1}, set()) == 0.0
    assert ty_le_tap_hop({1}, {1}) == 1.0

    try:
        ty_le_tap_hop(set(), set())
    except ValueError:
        pass
    else:
        raise AssertionError("Tập mục tiêu rỗng phải báo lỗi")
```

### 18.2. Kiểm thử chính sách riêng

```python
def test_chinh_sach_tap_rong() -> None:
    assert tien_do_hoc_vien(set(), set()) is None
    assert tien_do_bao_cao(set(), set()) == 0.0
```

Hai test cố ý yêu cầu **hai kết quả khác nhau** cho cùng tình huống «không có mục tiêu». Nếu ai đó gộp hai hàm thành một xử lý mặc định, test cho biết sự khác biệt này là **có chủ đích**.

### 18.3. Kiểm thử có thể phát hiện trừu tượng sai

Với ví dụ ngưỡng ở phần 7:

```python
def test_chinh_sach_doc_lap() -> None:
    assert du_diem_qua_mon(60) is True
    assert du_diem_nhan_hoc_bong(60) is False
    assert du_diem_nhan_hoc_bong(85) is True
```

Những test này bảo vệ **quy tắc sau khi chúng đã tách nhau**, thay vì chỉ xác nhận một biểu thức chung hoạt động.

### 18.4. Refactor an toàn còn cần kiểm tra tác động phụ

Nếu một hàm cũ **không sửa list đầu vào** mà hàm trích xuất mới lại sort list tại chỗ, kết quả trả về có thể vẫn giống nhau nhưng **hành vi quan sát được đã đổi**.

Ngoài output, cần kiểm tra:

- Đối số mutable có bị thay đổi không?
- Các ngoại lệ có được phát sinh ở đúng trường hợp không?
- Hàm có tạo thêm truy vấn hoặc ghi dữ liệu không?
- Thứ tự thực thi tác động phụ có ý nghĩa không?
- Với I/O, có cần giao dịch hay tính idempotent không?

## 19. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| «Hai đoạn giống nhau thì phải gom» | Gộp các chính sách sẽ thay đổi độc lập | Xét ý nghĩa và lý do thay đổi |
| «DRY là không có dòng mã lặp» | Tạo abstraction không cần thiết | Tập trung vào nguồn tri thức/quy tắc |
| «Có hai trường hợp là phải viết framework» | Nhiều tầng và cấu hình chưa có nhu cầu | Bắt đầu từ hàm nhỏ |
| «YAGNI là không viết test/hợp đồng» | Mã khó thay đổi và dễ sai | Giữ chất lượng nền tảng, tránh tính năng tưởng tượng |
| «Một hàm dùng chung phải làm được mọi biến thể» | Quá nhiều cờ và nhánh | Tách hạt nhân ổn định và chính sách riêng |
| «Đưa hết vào `utils.py` là có tổ chức» | Phụ thuộc chéo giữa các miền | Nhóm theo trách nhiệm có nghĩa |
| «Có interface là giảm phụ thuộc» | Interface có thể che thiết kế sai và tăng điều hướng | Chỉ thêm khi có phụ thuộc cần thay thế thực |
| «Tách hàm không đổi hiệu năng» | Hàm chung có thể tăng truy vấn, sao chép dữ liệu | Phân tích và đo đường thực thi |
| «Một set trong ứng dụng bảo đảm duy nhất toàn hệ thống» | Yêu cầu đồng thời vẫn có thể tạo trùng | Ràng buộc ở nguồn sự thật |
| «Trả `None` hay `0` đều như nhau» | Thay ý nghĩa của trường hợp biên | Ghi rõ hợp đồng và test |
| «Refactor có thể tiện thể đổi nghiệp vụ» | Khó phân biệt lỗi từ đâu | Tách thay cấu trúc và thay chính sách |
| «Càng nhiều hàm càng dễ đọc» | Điều hướng nhiều nơi nhưng thiếu ý nghĩa | Tách khi ranh giới thực sự rõ |
| «Không tổng quát hóa bây giờ sẽ không mở rộng được» | Dẫn tới kiến trúc phòng thủ quá mức | Chọn cấu trúc đơn giản, có test và ranh giới tốt |

## 20. Quy trình ra quyết định trước khi trích xuất hàm

Một quy trình ngắn mà người lập trình có thể áp dụng khi gặp mã lặp:

### Bước 1 — Xác định mục tiêu hiện tại

Người dùng đang cần **một hành vi cụ thể** hay hệ thống đã có **nhiều biến thể phải hỗ trợ**? Đừng bắt đầu từ tên mô hình thiết kế muốn dùng.

### Bước 2 — Ghi hợp đồng của các đoạn hiện có

Với mỗi đoạn: đầu vào, kết quả, lỗi, tác động phụ, giới hạn và trường hợp rỗng. Nếu chúng khác nhau, chưa thể tự khẳng định đó là cùng một hàm.

### Bước 3 — Hỏi «có thay đổi cùng nhau không?»

Nếu quy tắc đổi, liệu mọi nơi đang lặp có **phải đổi đồng thời**? Nếu không, có thể đây là sự giống nhau ngẫu nhiên.

### Bước 4 — Chọn mức trừu tượng nhỏ nhất

Ưu tiên một helper nhỏ hoặc một hàm thuần có tên rõ hơn là tạo một hệ thống chiến lược hoặc gói plugin khi chưa cần.

### Bước 5 — Viết test bảo vệ chính sách riêng

Test không chỉ kiểm tra phần chung, mà còn phải ghi lại **những chỗ cố tình khác nhau**.

### Bước 6 — Refactor từng nơi gọi

Giữ hành vi, chuyển dần, xác minh kết quả và tác động phụ. Nếu tên hàm hoặc tham số mới khó diễn đạt, đó có thể là tín hiệu mô hình trừu tượng chưa đúng.

### Bước 7 — Theo dõi thay đổi thật

Sau vài thay đổi nghiệp vụ, quan sát phần nào thường đi cùng nhau. Đó là bằng chứng tốt hơn dự đoán xa về kiến trúc.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Phát hiện hai đoạn mã giống nhau"] --> B{"Cùng ngữ nghĩa và hợp đồng?"}
    B -- "Không" --> C["Giữ riêng, đặt tên rõ"]
    B -- "Có" --> D{"Thay đổi theo cùng quy tắc?"}
    D -- "Không/chưa rõ" --> E["Chưa vội gom; bổ sung test"]
    D -- "Có" --> F{"Phần chung có ranh giới rõ?"}
    F -- "Chưa" --> G["Làm rõ đầu vào, đầu ra và tác động phụ"]
    G --> F
    F -- "Có" --> H["Trích xuất hàm nhỏ"]
    H --> I["Kiểm thử phần chung + chính sách riêng"]
    I --> J{"Nhiều mô-đun thực sự cần dùng?"}
    J -- "Không" --> K["Giữ helper gần nơi dùng"]
    J -- "Có" --> L["Tạo API/mô-đun ổn định"]
```

Sơ đồ không thay cho phán đoán kỹ thuật. Trong những trường hợp yêu cầu **duy nhất, an toàn và tuân thủ** giữa nhiều hệ thống, việc tập trung quy tắc ở đúng tầng chịu trách nhiệm có thể cần được thực hiện ngay dù mới có ít nơi dùng.

## 21. Bài tập tự luyện có đáp án gợi ý

### Bài 1 — Trùng mã hay trùng chính sách?

Hai hàm cùng kiểm tra `diem >= 50`: một để qua môn, một để nhận học bổng. Hiện tại chúng giống nhau. Có nên thay cả hai bằng hàm chung `dat_nguong_50` không?

**Đáp án:** không vội. Chúng có thể là **hai chính sách độc lập**. Nếu một ngưỡng đổi, không nên tác động tới ngưỡng kia; giữ tên theo nghiệp vụ và kiểm thử riêng.

### Bài 2 — Tập trung một quy tắc thật sự chung

Ba API cùng cần chuẩn hóa mã khóa học bằng cách `strip()` rồi `casefold()`. Nếu mỗi API viết lại, có nguy cơ gì? Đặt ranh giới hàm như thế nào?

**Gợi ý:** có nguy cơ một API không chuẩn hóa hoặc không kiểm tra rỗng. Tạo hàm `chuan_hoa_ma_khoa_hoc(ma: str) -> str` có validation; tất cả nơi có **cùng hợp đồng mã** dùng chung và kiểm thử trường hợp hoa/thường, khoảng trắng, rỗng.

### Bài 3 — Tách toán học và chính sách

Màn hình học viên trả `None` khi không có bài bắt buộc; báo cáo quản trị trả `0.0`. Cả hai đều chia số bài hoàn thành cho tổng khi tổng dương. Nên chia sẻ phần nào?

**Đáp án:** chia sẻ hàm tính tỷ lệ trên **tập không rỗng**; giữ hai nhánh xử lý mẫu số rỗng ở các nơi gọi riêng. Không ép hai chính sách thành một mặc định.

### Bài 4 — Số tổ hợp cờ

Một hàm có 6 cờ Boolean độc lập. Có bao nhiêu tổ hợp lý thuyết? Điều đó có bắt buộc mỗi tổ hợp đều phải có một test riêng không?

**Đáp án:** có `2^6=64` tổ hợp. Không nhất thiết mọi tổ hợp đều hợp lệ hoặc cần một test riêng, nhưng nhiều cờ làm tăng công việc hiểu và kiểm thử sự tương tác; nên xem có đang trộn nhiều trách nhiệm không.

### Bài 5 — Wrapper có ích không?

Một nhóm viết:

```python
def my_sort(items, key):
    return sorted(items, key=key)
```

Hàm này có giúp ích hơn gọi trực tiếp `sorted` không?

**Gợi ý:** nếu wrapper chỉ chuyển nguyên tham số mà không có hợp đồng, validation hay chính sách chung nào, nó **có thể không đem lại lợi ích**. Nếu nó cố định tiêu chí phá hòa hoặc điều kiện bảo mật bắt buộc, khi ấy mới có lý do rõ hơn.

### Bài 6 — Chọn mức tái sử dụng

Một ứng dụng có một endpoint trả JSON và không có kế hoạch hỗ trợ định dạng khác. Nên lập tức xây `AbstractFormatter` cùng bốn lớp con dự phòng không?

**Đáp án:** thường không. Một hàm định dạng đơn giản và test phù hợp với nhu cầu hiện tại; chỉ nâng cấp khi có biến thể thật.

### Bài 7 — Phân tích độ phụ thuộc

Hàm tính tiến độ đang nhận `request`, `db_connection` và `ui_theme`, tự truy vấn rồi trả HTML. Tại sao khó tái sử dụng?

**Đáp án:** nó trộn I/O, nghiệp vụ và hiển thị. Muốn dùng công thức trong batch phải tạo những phụ thuộc không liên quan. Có thể tách tính tiến độ thuần, truy cập dữ liệu và trình bày.

### Bài 8 — N+1 query ẩn trong helper

Một màn hình duyệt 200 bản ghi đăng ký và với mỗi bản ghi gọi một helper truy vấn tên khóa học. Tối đa bao nhiêu lời gọi helper xuất hiện? Việc tách helper có tự làm hết vấn đề không?

**Đáp án:** 200 lời gọi helper; nếu mỗi lời gọi tạo một truy vấn, có thể phát sinh 200 truy vấn. Tách hàm **không giải quyết** chi phí I/O; nên cân nhắc lấy dữ liệu theo lô hoặc thiết kế truy vấn phù hợp.

### Bài 9 — Tính duy nhất dưới cạnh tranh

Hai yêu cầu cùng đăng ký học viên 101 vào khóa 7. Vì sao một tập `seen` trong mỗi tiến trình không đủ bảo đảm chỉ có một bản ghi?

**Đáp án:** hai tiến trình có trạng thái riêng và thao tác kiểm tra–ghi có thể chạy song song. Cần ràng buộc duy nhất phù hợp ở CSDL, và ứng dụng xử lý xung đột.

### Bài 10 — Refactor có làm đổi hợp đồng?

Một hàm hiện trả `None` khi không có dữ liệu; sau refactor trả `0.0`. Chỉ vì hai cách đều «không có tiến độ», có thể coi đây là refactor thuần không?

**Đáp án:** không. Ý nghĩa trả về và kiểu có thể ảnh hưởng nơi gọi. Đây là **thay đổi hành vi** cần được quyết định rõ và kiểm thử, không chỉ là thay cấu trúc.

### Bài 11 — Một quy tắc nhưng hai nhóm khác nhau

Đội A quản lý mã khóa học, đội B quản lý mã đơn hàng; hai mã hiện dùng cùng hàm `strip().casefold()`. Nên tạo một hàm `normalize_anything` dùng cho tất cả?

**Gợi ý:** chỉ làm vậy nếu có **hợp đồng chuẩn hóa thật sự chung** ở cấp hạ tầng. Nếu mã đơn hàng có chữ hoa/thường mang ý nghĩa, dùng chung sẽ gây sai. Các hàm miền riêng có thể gọi một hàm kỹ thuật nhỏ **nếu** quy tắc trùng thật, nhưng không nên che khác biệt nghiệp vụ.

### Bài 12 — Chọn interface hay callback

Một hàm cần lấy trạng thái khóa học từ CSDL, và bạn muốn thay bằng dữ liệu giả trong test. Hiện tại chỉ có một thao tác cần thay: `fetch_status(id)`. Có nhất thiết xây cả DI container không?

**Đáp án:** không. Có thể truyền một hàm `Callable[[int], str | None]` vào logic. Khi hệ thống có nhiều phụ thuộc và yêu cầu vòng đời phức tạp hơn, mới cân nhắc cơ chế DI quy mô lớn.

### Bài 13 — Kiểm thử chính sách riêng

Viết hai test cho chính sách «học viên chưa có bài bắt buộc → `None`» và «báo cáo không có bài được chọn → `0.0`». Điều gì xảy ra nếu một người gom hai hàm và thay cả hai bằng `0.0`?

**Gợi ý:** test màn hình học viên sẽ thất bại, cho biết khác biệt ban đầu là **chủ ý** chứ không phải trùng lặp cần xóa.

### Bài 14 — Chọn vị trí helper

Một helper được dùng ở hai hàm **trong cùng một mô-đun** và chưa có nơi nào khác cần gọi. Có nhất thiết tạo gói công khai mới?

**Đáp án:** không. Có thể giữ helper nội bộ gần nơi dùng, với tên và kiểm thử rõ. Khi nhiều mô-đun thật sự chia sẻ hợp đồng ổn định, mới cân nhắc đưa ra API dùng chung.

## 22. Bảng kiểm trước khi «tổng quát hóa»

1. **Vấn đề:** nhu cầu hiện tại là gì, có ví dụ người dùng thật hay chỉ là khả năng tưởng tượng?
2. **Ngữ nghĩa:** hai đoạn mã có cùng quy tắc hay chỉ giống cú pháp?
3. **Lý do thay đổi:** khi một quy tắc đổi, các nơi còn lại có bắt buộc đổi cùng không?
4. **Trường hợp biên:** rỗng, thiếu dữ liệu, không tìm thấy, lỗi và đầu vào sai có cùng cách xử lý không?
5. **Hợp đồng:** đầu vào, đầu ra, tác động phụ, ngoại lệ và độ phức tạp của phần dùng chung đã rõ chưa?
6. **Tên:** tên helper có thể mô tả trách nhiệm mà không dùng `any`, `generic` hoặc `universal` không?
7. **Độ đơn giản:** liệu một helper nhỏ hoặc việc giữ riêng hai đoạn ngắn dễ hiểu hơn không?
8. **Cấu hình:** có đang thêm nhiều cờ và những tổ hợp khó kiểm soát không?
9. **Mô-đun:** phần chung thuộc về miền nào, có tạo import vòng hoặc buộc phụ thuộc không liên quan không?
10. **Dữ liệu:** quy tắc toàn vẹn có cần nằm ở nguồn sự thật, thay vì chỉ trong code dùng chung không?
11. **Hiệu năng:** trừu tượng mới có che I/O, tạo N+1 query, sao chép dữ liệu hoặc đổi Big-O không?
12. **Kiểm thử:** phần chung và những chính sách cố tình khác nhau đã được kiểm thử chưa?
13. **Chi phí thay đổi:** việc sửa một trường hợp có còn vô tình làm vỡ các trường hợp khác không?
14. **Bằng chứng:** đã có nhiều cách sử dụng thật và có quan sát được mẫu thay đổi ổn định chưa?
15. **Tương thích:** có cần hỗ trợ nơi gọi hiện tại hay dữ liệu cũ; đã tách refactor với đổi nghiệp vụ chưa?

**Ghi nhớ:** **tái sử dụng tốt** nghĩa là đặt **quy tắc chung thật sự** ở một nơi có hợp đồng rõ ràng; **trừu tượng hóa quá sớm** nghĩa là xây thêm cơ chế, tham số và phụ thuộc trước khi biết điều gì thực sự cần thay đổi cùng nhau. DRY hướng tới tránh lặp **tri thức**, không phải xóa mọi dòng mã giống nhau. Khi chưa chắc chắn, hãy giữ giải pháp **đơn giản, đặt tên rõ, kiểm thử được và dễ thay đổi**, rồi trích xuất hạt nhân chung dựa trên bằng chứng từ các trường hợp sử dụng thật. Một hàm hay mô-đun tốt giúp các phần của hệ thống cộng tác mà không làm những chính sách độc lập vô tình phụ thuộc lẫn nhau.
