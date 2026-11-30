# Phản ví dụ nhỏ nhất và thu hẹp đầu vào gây sai

> **Chương:** Độ đúng chương trình  
> **Trọng tâm:** Tìm một đầu vào chứng minh chương trình vi phạm đặc tả, rồi làm đầu vào đó nhỏ và dễ hiểu hơn mà **vẫn tái hiện cùng hành vi sai**. Kết nối phương pháp với kiểm thử dựa trên thuộc tính, delta debugging, lập luận về tính đúng và các lỗi trong hệ thống thực.

Hãy tưởng tượng một chức năng kiểm tra xem danh sách mã sách có phần tử trùng hay không. Với danh sách `[8, 3, 9, 8, 2]`, chức năng trả “không có mã trùng” dù mã 8 xuất hiện hai lần. Đây là một **phản ví dụ**: một đầu vào hợp lệ mà kết quả thực tế trái với đặc tả.

Nhưng danh sách gồm năm số còn chứa khá nhiều chi tiết. Nếu thu gọn thành `[8, 3, 8]`, lỗi vẫn xảy ra và nguyên nhân dễ thấy hơn: chương trình chỉ kiểm tra **hai phần tử kề nhau**, trong khi hai phần tử trùng có thể **không kề nhau**. Ta có thể đơn giản hóa thêm giá trị thành `[0, 1, 0]`. Sự khác nhau của các con số không quan trọng; **quan hệ bằng nhau và vị trí** mới là yếu tố làm lộ lỗi.

Một phản ví dụ nhỏ không chỉ giúp sửa bug nhanh hơn. Nó còn giúp ta đặt câu hỏi chính xác: **đặc tả bị vi phạm ở đâu, điều kiện nào là cần thiết để lỗi xảy ra, và kiểm thử nào phải được giữ lại để lỗi không tái phát?**

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phát biểu phản ví dụ của một yêu cầu tính đúng đắn dưới dạng logic.
2. Phân biệt phản ví dụ **hợp lệ**, **tái hiện được**, **nhỏ theo một thước đo** và **thực sự giải thích nguyên nhân**.
3. Xác định một **bộ phán định kiểm thử** (*test oracle*) để quyết định đầu vào thu nhỏ còn làm chương trình sai hay không.
4. Tự thu hẹp đầu vào bằng cách xóa phần tử, giảm kích thước, đơn giản hóa giá trị và giữ các ràng buộc cấu trúc.
5. Hiểu thuật toán **delta debugging** và ý nghĩa của tính **1-tối thiểu** (*1-minimal*), không nhầm với tối ưu toàn cục.
6. Áp dụng thu hẹp cho chuỗi ký tự, cây cú pháp, đồ thị, lịch sự kiện, giao dịch cơ sở dữ liệu và lỗi đồng thời.
7. Biết xử lý đầu vào không hợp lệ, kiểm thử không ổn định, thay đổi nguyên nhân lỗi hoặc hạn mức tài nguyên.
8. Biến phản ví dụ đã thu hẹp thành kiểm thử hồi quy và lập luận sửa lỗi có thể kiểm chứng.

## 2. Phản ví dụ là gì?

Trong logic, một phát biểu có dạng:

\[
\forall x\in D:\ P(x)
\]

được hiểu là “với **mọi** đầu vào \(x\) thuộc miền \(D\), thuộc tính \(P(x)\) đúng”.

Để bác bỏ phát biểu này, chỉ cần tìm:

\[
\boxed{\exists x\in D:\ \neg P(x).}
\]

Đầu vào \(x\) như vậy là **phản ví dụ** (*counterexample*).

Trong lập trình, \(P(x)\) có thể nói rằng “chương trình trên đầu vào \(x\) cho kết quả đúng, kết thúc như yêu cầu và không vi phạm bất biến”. Nếu một đầu vào hợp lệ làm \(P(x)\) sai, ta đã bác bỏ được tuyên bố chương trình đúng với **mọi** đầu vào trong miền đó.

### 2.1. Một phản ví dụ phải gắn với đặc tả

Xét yêu cầu:

> “Cho danh sách các số nguyên, hàm phải trả `True` khi **có ít nhất hai vị trí khác nhau** chứa cùng một giá trị; ngược lại trả `False`.”

Đây là đặc tả cho phép:

- Danh sách rỗng.
- Danh sách có một phần tử.
- Các số âm, số 0 và số dương.
- Những giá trị lặp không nhất thiết đứng cạnh nhau.

Ta có thể biểu diễn:

\[
\operatorname{Duplicate}(a)
\iff \exists i,j:\ 0\le i<j<|a|,\ a_i=a_j.
\]

Một hàm trả `False` trên `[8,3,8]` đã vi phạm đặc tả, vì tồn tại \(i=0,j=2\) có \(a_i=a_j=8\).

Nếu yêu cầu **khác** đi thành “có hai phần tử **kề nhau** trùng nhau không?”, cùng kết quả `False` trên `[8,3,8]` lại **đúng**. Do đó không thể gắn nhãn lỗi mà không đọc câu hỏi chương trình được yêu cầu trả lời.

### 2.2. Các khái niệm dễ bị nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Đầu vào thử nghiệm** | Dữ liệu dùng để chạy chương trình, chưa biết đúng/sai. | `[8, 3, 8]`. |
| **Trường hợp lỗi** (*failing test case*) | Một ca kiểm thử có kết quả không đáp ứng kỳ vọng. | Bộ kiểm thử kỳ vọng `True` nhưng nhận `False`. |
| **Phản ví dụ** | Đầu vào chứng minh mệnh đề về tính đúng sai. | `[8, 3, 8]` bác bỏ “hàm luôn nhận ra mọi phần tử trùng”. |
| **Triệu chứng** | Dấu hiệu quan sát được khi chương trình hỏng. | API trả mã lỗi 500 hoặc dữ liệu không đúng. |
| **Nguyên nhân gốc** (*root cause*) | Cơ chế trong mã hoặc hệ thống khiến lỗi xuất hiện. | Chỉ so sánh phần tử đứng cạnh nhau. |
| **Kiểm thử hồi quy** | Kiểm thử giữ lại để phát hiện nếu lỗi tái xuất hiện. | `assert co_trung([0,1,0]) is True`. |

Một phản ví dụ **chưa tự động** chỉ ra nguyên nhân gốc. Lỗi có thể xuất phát từ nhiều tầng: dữ liệu đầu vào, thuật toán, quyền truy cập, truy vấn, đồng thời hoặc cách diễn giải kết quả.

## 3. “Nhỏ nhất” có nhiều nghĩa

Nói một phản ví dụ là “nhỏ nhất” chỉ có nghĩa khi xác định **nhỏ theo tiêu chí nào** và **cho phép những phép biến đổi nào**.

### 3.1. Một số thước đo kích thước

| Loại đầu vào | Thước đo thường dùng |
| --- | --- |
| Danh sách | Số phần tử; rồi độ lớn của phần tử nếu cần. |
| Chuỗi | Số ký tự hoặc byte; mức đơn giản của ký tự. |
| Đồ thị | Số đỉnh, số cạnh, trọng số. |
| Chương trình | Số câu lệnh, số nhánh, độ sâu cây cú pháp. |
| JSON / cấu trúc cây | Số trường, số nút, độ sâu lồng nhau. |
| Lịch sự kiện | Số sự kiện, số tiến trình, số lần đổi ngữ cảnh. |
| Dữ liệu thử nghiệm cơ sở dữ liệu | Số bảng liên quan, số hàng, số cột, độ dài giá trị. |

Ví dụ, `[1000,2,1000]` và `[0,1,0]` có **cùng số phần tử**, nhưng ví dụ thứ hai dễ đọc hơn vì giá trị nhỏ và quan hệ trùng/lệch được thấy ngay.

### 3.2. Thứ tự ưu tiên khi thu hẹp

Ta có thể chọn mục tiêu theo **thứ tự từ điển**:

\[
\operatorname{cost}(x)=
(\text{số phần tử},\ \text{số nút cấu trúc},\
\text{tổng độ lớn giá trị}).
\]

Đầu tiên giảm số phần tử. Nếu bằng nhau mới so số nút, rồi đến độ lớn giá trị. Đây là **một quy ước thiết kế**, không phải định nghĩa duy nhất của “nhỏ”.

Một tiêu chí thường gặp khác là chỉ cho phép **xóa phần tử** mà giữ nguyên thứ tự những phần tử còn lại. Khi đó hai đầu vào có thể không so sánh được nếu không thể nhận một đầu vào từ đầu vào kia bằng các phép xóa cho phép.

### 3.3. Tối thiểu cục bộ và tối thiểu toàn cục

Giả sử một đầu vào vẫn gây lỗi và **không thể xóa riêng lẻ thêm một phần tử nào mà vẫn gây lỗi**. Nó được gọi là **1-tối thiểu theo phép xóa một phần tử**, trong miền các thao tác đang xét.

Điều này **không chứng minh** đó là phản ví dụ nhỏ nhất có thể trong mọi đầu vào. Có thể tồn tại một đầu vào gây lỗi khác, nhỏ hơn, nhưng không thể thu được bằng một lần xóa từ đầu vào hiện tại.

Thậm chí, nếu thuộc tính gây lỗi không đơn điệu theo phép xóa, có thể phải xóa **nhiều** phần tử cùng lúc mới vẫn gây lỗi. Ví dụ một bài kiểm thử giả định thất bại với chuỗi `[A,B,C]` và `[A]`, nhưng lại vượt qua với `[A,B]`, `[A,C]` và `[B,C]`. Chuỗi ba phần tử là 1-tối thiểu dưới phép **xóa đúng một phần tử**, dù chuỗi một phần tử cũng gây lỗi.

Trong thực hành, mục tiêu thường là phản ví dụ **đủ nhỏ, tái hiện ổn định và dễ giải thích**, chứ không phải giải bài toán tối ưu toàn cục tốn kém.

## 4. Điều kiện tiên quyết: xác định chính xác “vẫn gây lỗi”

Thu hẹp đầu vào không phải cứ xóa thật nhiều thứ rồi xem chương trình có báo một lỗi nào đó. Ta cần một **bộ phán định** (*oracle*) để quyết định điều kiện bảo toàn lỗi.

Giả sử:

- \(D\) là miền đầu vào hợp lệ.
- \(E(x)\) là kết quả mong đợi từ đặc tả.
- \(A(x)\) là kết quả thực tế của chương trình.

Một điều kiện thất bại có thể viết:

\[
\operatorname{Fail}(x)
=\operatorname{Valid}(x)\land[A(x)\ne E(x)].
\]

Đây là mô hình đơn giản cho chương trình luôn trả một kết quả. Trong thực tế, bộ phán định có thể phải phân biệt lỗi ném ngoại lệ, timeout, vi phạm bất biến hoặc trạng thái cơ sở dữ liệu sai.

### 4.1. Ba trạng thái nên phân biệt

Với dữ liệu có ràng buộc, một bộ phán định có thể trả:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **FAIL** | Đầu vào hợp lệ, tái hiện đúng sai lệch cần nghiên cứu. | Hàm trả `False` dù có hai vị trí mang cùng giá trị. |
| **PASS** | Đầu vào hợp lệ, không tái hiện sai lệch. | Hàm đúng với `[1,2,3]`. |
| **UNRESOLVED** | Không kết luận được vì đầu vào không hợp lệ hoặc phép chạy không xác định. | JSON không parse được; dịch vụ kiểm thử bị mất kết nối. |

Nếu xóa một dấu ngoặc trong JSON làm chương trình báo `SyntaxError`, đó **không nhất thiết** là cùng lỗi với việc tính sai tổng khi JSON hợp lệ. Hệ thống thu hẹp không nên “thành công” chỉ vì một đầu vào hỏng cú pháp gây ra **lỗi khác**.

### 4.2. Định danh lỗi đủ cụ thể

Để tránh chuyển từ lỗi gốc sang lỗi mới trong lúc thu hẹp, ta có thể dùng một hoặc nhiều dấu hiệu:

- Loại sai lệch: “kết quả sai”, “bất biến tồn kho âm”, “truy cập trái quyền”.
- Kiểu ngoại lệ và vị trí xảy ra theo mức ổn định phù hợp.
- Mã lỗi nghiệp vụ.
- Thuộc tính vi phạm, chẳng hạn “hai phiếu được tạo cho một bản sách”.
- Dữ liệu đầu ra trước/sau thao tác và quan hệ với đặc tả.

**Không nên cố định quá mức** một dấu vết ngăn xếp có thể thay đổi số dòng hay địa chỉ bộ nhớ qua mỗi phiên bản. Thước đo phải đủ đặc trưng để giữ đúng lỗi, nhưng không quá mong manh trước chi tiết không liên quan.

### 4.3. Cần tái hiện ổn định trước khi thu hẹp

Hãy ghi lại:

1. Phiên bản chương trình và tham số cấu hình.
2. Đầu vào chính xác, bao gồm thứ tự và kiểu dữ liệu.
3. Kết quả mong đợi và kết quả thực tế.
4. Môi trường, phiên bản thư viện và trạng thái bên ngoài nếu có.
5. Hạt giống ngẫu nhiên (*seed*) và lịch sự kiện nếu chúng ảnh hưởng kết quả.

Nếu cùng đầu vào lúc gây lỗi lúc không, việc thu hẹp dựa trên **một lần chạy duy nhất** dễ dẫn đến kết luận sai. Phần về lỗi không ổn định ở cuối bài sẽ giải thích cách xử lý.

## 5. Ví dụ xuyên suốt: tìm phần tử trùng không kề nhau

### 5.1. Đặc tả và chương trình có lỗi

Đặc tả: hàm phải trả `True` nếu **tồn tại hai chỉ số khác nhau** mang cùng giá trị.

Một hiện thực sai:

```python
def co_trung_sai(a: list[int]) -> bool:
    for i in range(len(a) - 1):
        if a[i] == a[i + 1]:
            return True
    return False
```

Hàm chỉ kiểm tra cặp **kề nhau**. Nó đúng với `[2,2,3]` nhưng sai với `[2,3,2]`.

Ta thiết lập một bộ phán định độc lập tương đối:

```python
def co_trung_theo_dac_ta(a: list[int]) -> bool:
    return len(set(a)) < len(a)


def gay_loi(a: list[int]) -> bool:
    return co_trung_sai(a) != co_trung_theo_dac_ta(a)


du_lieu_dau = [8, 3, 9, 8, 2]
assert co_trung_theo_dac_ta(du_lieu_dau) is True
assert co_trung_sai(du_lieu_dau) is False
assert gay_loi(du_lieu_dau)
```

Đoạn mã giới hạn đầu vào là `list[int]`; cách dùng `set` dựa trên việc số nguyên có thể băm. Với danh sách chứa đối tượng không băm được, phải thiết kế oracle khác và làm rõ quy tắc thế nào là “bằng nhau”.

### 5.2. Thu hẹp thủ công

Bắt đầu với:

```text
[8, 3, 9, 8, 2]    -> FAIL
```

Ta xóa số 2:

```text
[8, 3, 9, 8]       -> FAIL
```

Xóa tiếp số 9:

```text
[8, 3, 8]          -> FAIL
```

Thử xóa một phần tử bất kỳ:

| Thao tác | Đầu vào còn lại | Trạng thái |
| --- | --- | --- |
| Xóa phần tử đầu | `[3,8]` | PASS — không còn giá trị trùng. |
| Xóa phần tử giữa | `[8,8]` | PASS — có trùng **kề nhau**, chương trình trả đúng. |
| Xóa phần tử cuối | `[8,3]` | PASS — không còn trùng. |

Vậy `[8,3,8]` là **1-tối thiểu theo phép xóa một phần tử** và cũng có số phần tử ít nhất cho **kiểu sai lệch cụ thể này**: muốn có hai phần tử trùng **không kề nhau**, phải có ít nhất ba vị trí.

### 5.3. Thu nhỏ cả giá trị

Ta có thể đổi:

```text
[8, 3, 8]
   ↓ chuẩn hóa giá trị theo lần xuất hiện đầu tiên
[0, 1, 0]
```

Thao tác này giữ:

- Vị trí đầu và cuối có giá trị bằng nhau.
- Vị trí giữa mang giá trị khác.
- Thứ tự xuất hiện.

Vì lỗi chỉ liên quan **quan hệ bằng nhau**, phản ví dụ vẫn hợp lệ:

```python
assert co_trung_theo_dac_ta([0, 1, 0]) is True
assert co_trung_sai([0, 1, 0]) is False
```

Đây là phản ví dụ nhỏ, đọc một lần là thấy nguyên nhân. Một cách sửa đúng:

```python
def co_trung_dung(a: list[int]) -> bool:
    da_gap: set[int] = set()
    for x in a:
        if x in da_gap:
            return True
        da_gap.add(x)
    return False


assert co_trung_dung([0, 1, 0]) is True
assert co_trung_dung([0, 1, 2]) is False
assert co_trung_dung([0, 0]) is True
assert co_trung_dung([]) is False
```

Hàm sửa dùng bảng băm, có thời gian \(O(n)\) kỳ vọng và bộ nhớ phụ trợ \(O(n)\) theo số giá trị khác nhau. Nếu yêu cầu phải giữ thứ tự, danh sách đầu vào không bị thay đổi.

### 5.4. Điều phản ví dụ tiết lộ

Phản ví dụ `[0,1,0]` gợi ra sự chênh lệch giữa hai mệnh đề:

**Mệnh đề chương trình thực sự kiểm tra:**

\[
\exists i:\ 0\le i<|a|-1,\ a_i=a_{i+1}.
\]

**Mệnh đề đặc tả cần kiểm tra:**

\[
\exists i,j:\ 0\le i<j<|a|,\ a_i=a_j.
\]

Phản ví dụ không chỉ làm test đỏ; nó cho phép nêu **chính xác phép kiểm tra nào thiếu**. Đây là giá trị giáo dục lớn nhất của một phản ví dụ tốt.

## 6. Thu hẹp bằng cách xóa: phương pháp đơn giản nhất

Giả sử đầu vào là danh sách \(x=[x_0,\ldots,x_{n-1}]\) và có một hàm `gay_loi(x)` trả đúng khi lỗi còn xuất hiện.

Một cách thu hẹp cơ bản:

1. Thử xóa một phần tử.
2. Nếu lỗi vẫn tồn tại, chấp nhận phép xóa.
3. Nếu lỗi biến mất, giữ phần tử ấy và thử vị trí khác.
4. Lặp lại đến khi không thể xóa riêng lẻ phần tử nào nữa.

### 6.1. Mã minh họa cho thu hẹp từng phần tử

```python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def thu_hep_xoa_mot(
    du_lieu: list[T],
    van_gay_loi: Callable[[list[T]], bool],
) -> list[T]:
    ket_qua = list(du_lieu)
    if not van_gay_loi(ket_qua):
        raise ValueError("Đầu vào ban đầu không tái hiện lỗi")

    i = 0
    while i < len(ket_qua):
        thu = ket_qua[:i] + ket_qua[i + 1:]
        if van_gay_loi(thu):
            ket_qua = thu
            i = 0  # Kiểm tra lại từ đầu sau một phép xóa thành công.
        else:
            i += 1
    return ket_qua


vi_du = thu_hep_xoa_mot([8, 3, 9, 8, 2], gay_loi)
assert gay_loi(vi_du)
assert len(vi_du) == 3
```

Kết quả có thể là `[8,3,8]` hoặc một phản ví dụ ba phần tử khác tùy thứ tự xóa, nhưng vẫn chứa một cặp trùng không kề nhau. Đừng yêu cầu thuật toán thu hẹp bắt buộc sinh **đúng một chuỗi giá trị cố định** nếu có nhiều phản ví dụ tối thiểu hợp lệ.

### 6.2. Vì sao phải thử lại từ đầu?

Việc xóa một phần tử có thể thay đổi quan hệ giữa các phần tử còn lại. Một phần tử trước đó không thể xóa **có thể trở nên có thể xóa** sau các phép biến đổi khác.

Quay về vị trí đầu sau khi xóa giúp bảo đảm khi hàm dừng, không tồn tại phép **xóa đơn lẻ** nào từ kết quả hiện tại mà bộ phán định vẫn trả FAIL.

Chi phí có thể khá lớn vì mỗi lần thử phải chạy lại chương trình. Nếu bộ phán định mất nhiều phút hoặc phải khởi động cả dịch vụ, một chiến lược thử theo **nhóm** sẽ hữu ích hơn.

## 7. Delta debugging: thu hẹp theo nhóm

**Delta debugging** là họ kỹ thuật tự động tìm một phần nhỏ của đầu vào hoặc các thay đổi gây ra một hành vi không mong muốn, bằng cách **thử các tập con hoặc phần bù của các nhóm** rồi giữ lại những thay đổi vẫn gây lỗi.

Một biến thể nổi tiếng là **`ddmin`**, thường dùng để thu nhỏ một tập các đơn vị độc lập hoặc danh sách có thể tách thành phần:

1. Chia đầu vào hiện tại thành các phần gần bằng nhau.
2. Thử xem **một phần riêng** có đủ gây lỗi không.
3. Nếu không, thử **phần bù** — tức bỏ một phần, giữ các phần còn lại.
4. Nếu có ứng viên nhỏ hơn vẫn gây lỗi, giữ lại ứng viên ấy.
5. Nếu không, chia thành nhiều phần nhỏ hơn và lặp.
6. Dừng khi không còn phép giảm theo tiêu chí đang xét.

### 7.1. Minh họa chiến lược

```text
Đầu vào: [A, B, C, D, E, F, G, H]   (FAIL)
            /                   \
        [A,B,C,D]             [E,F,G,H]

Nếu [A,B,C,D] vẫn FAIL:
    Giữ nửa trái và tiếp tục thu hẹp.
Nếu không:
    Thử nửa phải, rồi các phần bù/nhóm nhỏ hơn.

Mục tiêu: giảm kích thước mà vẫn giữ FAIL.
```

**Không được nhầm** thao tác này với tìm kiếm nhị phân thông thường. Trong tìm nhị phân trên dãy có thứ tự, so sánh ở giữa cho phép chắc chắn loại bỏ một nửa. Ở delta debugging, **không có bảo đảm** một nửa dữ liệu phải gây lỗi: lỗi có thể chỉ xuất hiện khi một vài thành phần thuộc **cả hai nửa** cùng hiện diện.

### 7.2. Một phiên bản `ddmin` dễ đọc bằng Python

Đoạn mã sau làm việc với **danh sách**, giữ nguyên thứ tự phần tử và chỉ xóa bớt. Hàm `van_gay_loi` phải là bộ phán định **ổn định**, trả Boolean và không làm thay đổi dữ liệu được thử.

```python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def ddmin(
    du_lieu: list[T],
    van_gay_loi: Callable[[list[T]], bool],
) -> list[T]:
    hien_tai = list(du_lieu)
    if not van_gay_loi(hien_tai):
        raise ValueError("Đầu vào ban đầu không gây lỗi")

    # Xét cả danh sách rỗng để không bỏ sót trường hợp nhỏ nhất.
    if van_gay_loi([]):
        return []

    do_chia = 2

    while len(hien_tai) >= 2:
        kich_thuoc_nhom = (len(hien_tai) + do_chia - 1) // do_chia
        cac_nhom = [
            hien_tai[i:i + kich_thuoc_nhom]
            for i in range(0, len(hien_tai), kich_thuoc_nhom)
        ]
        thu_hep_duoc = False

        # Thử giữ riêng một nhóm nhỏ.
        for nhom in cac_nhom:
            if van_gay_loi(nhom):
                hien_tai = nhom
                do_chia = max(do_chia - 1, 2)
                thu_hep_duoc = True
                break

        if thu_hep_duoc:
            continue

        # Thử bỏ một nhóm, giữ các nhóm còn lại.
        for j in range(len(cac_nhom)):
            con_lai = [
                phan_tu
                for i, nhom in enumerate(cac_nhom) if i != j
                for phan_tu in nhom
            ]
            if van_gay_loi(con_lai):
                hien_tai = con_lai
                do_chia = max(do_chia - 1, 2)
                thu_hep_duoc = True
                break

        if thu_hep_duoc:
            continue

        if do_chia >= len(hien_tai):
            break
        do_chia = min(len(hien_tai), do_chia * 2)

    return hien_tai


ket_qua = ddmin([8, 3, 9, 8, 2], gay_loi)
assert gay_loi(ket_qua)
assert len(ket_qua) == 3
```

Đây là **phiên bản giảng dạy** của ý tưởng ddmin: để tập trung vào cấu trúc thử nhóm, nó dùng oracle Boolean, chưa có cơ chế `UNRESOLVED`, cache kết quả hay giới hạn thời gian. Trước khi chia nhóm, hàm cũng kiểm tra **danh sách rỗng** để không bỏ sót phản ví dụ có kích thước 0. Với đầu vào dữ liệu có cấu trúc, cần thêm logic bảo đảm ứng viên hợp lệ.

### 7.3. `ddmin` bảo đảm được điều gì?

Nếu bộ phán định xác định và thu hẹp chỉ theo **xóa phần tử**, thuật toán trên luôn giữ một đầu vào **đã được kiểm tra là còn gây lỗi**. Mỗi lần chấp nhận biến đổi sẽ làm giảm số phần tử, nên không có chuỗi giảm vô hạn. Nếu không giảm được, độ chia tăng cho tới khi xét các nhóm đủ nhỏ.

Khi thuật toán kết thúc, ta có **tính tối thiểu cục bộ theo đơn vị xóa**: không thể xóa một phần tử riêng lẻ mà vẫn gây lỗi. Trong thuật ngữ thường dùng, kết quả có tính **1-minimal** theo phép biến đổi và bộ phán định đang xét.

Đó **không phải cam kết nhỏ nhất toàn cục**. Một phản ví dụ nhỏ hơn có thể tồn tại ở nhánh biến đổi khác, hoặc cần đổi giá trị chứ không chỉ xóa phần tử để đạt tới.

### 7.4. Chi phí kiểm thử

Mỗi ứng viên nhỏ hơn cần được **chạy lại** với chương trình hoặc hệ thống cần kiểm tra. Chi phí của ddmin phụ thuộc vào:

- Số đơn vị đầu vào.
- Cách chia nhóm.
- Mức độ thường xuyên có thể loại bỏ một nhóm.
- Thời gian chạy oracle.
- Tính ổn định và ràng buộc hợp lệ của đầu vào.

Trong nhiều trường hợp, số phép kiểm tra có thể tăng theo bậc hai của số đơn vị; không nên mặc định ddmin có chi phí \(O(\log n)\) như tìm nhị phân. Ngoài thuật toán tìm ứng viên, chi phí **một lần chạy test** có thể lớn hơn nhiều so với việc chia danh sách.

Cách giảm chi phí thực tế gồm lưu cache kết quả các ứng viên đã thử, ưu tiên phép xóa lớn, chạy trong môi trường khởi động nhanh, đặt ngân sách thời gian và tránh các lần kiểm tra lại dữ liệu không thay đổi.

## 8. Thu hẹp kích thước và giá trị: hai lớp thao tác khác nhau

Xóa phần tử thường là bước đầu, nhưng một phản ví dụ có thể vẫn chứa giá trị phức tạp:

```text
["TKT-2026-000938", "P-000017", "TKT-2026-000938"]
```

Nếu mã định danh là các chuỗi và lỗi chỉ phụ thuộc **có trùng ở hai vị trí không kề nhau**, có thể thay chúng bằng:

```text
["a", "b", "a"]
```

Nhưng nếu lỗi gốc là “bỏ số 0 đứng đầu mã”, rút mã `"000127"` thành `"a"` sẽ **xóa mất đặc điểm gây lỗi**.

### 8.1. Các phép thu hẹp phổ biến

| Kiểu dữ liệu | Phép thu hẹp | Điều cần bảo toàn |
| --- | --- | --- |
| Số nguyên | Dời về 0, 1, -1; giảm độ lớn; thử giá trị biên. | Dấu, thứ tự, tính chẵn/lẻ, quan hệ chia hết nếu liên quan. |
| Chuỗi | Xóa đoạn, rút ngắn, thay ký tự đơn giản hơn. | Cú pháp, bảng mã, ký tự gây lỗi hoặc định danh chính xác. |
| Danh sách | Xóa phần tử, bỏ nửa, rút phần tử lồng nhau. | Thứ tự và tính hợp lệ của cấu trúc. |
| Từ điển / JSON | Bỏ trường tùy chọn, xóa phần tử mảng, giảm độ sâu. | Trường bắt buộc, kiểu dữ liệu, quan hệ tham chiếu. |
| Đồ thị | Xóa đỉnh, cạnh hoặc giảm trọng số. | Đỉnh đầu/cuối và thuộc tính cần kiểm tra. |
| Sự kiện | Xóa sự kiện không cần, giảm số tác nhân, đổi thứ tự hợp lệ. | Quan hệ nhân quả, quy tắc trạng thái, cùng kiểu sai lệch. |

Thứ tự hợp lý thường là **xóa cấu trúc lớn trước**, rồi giảm cấu trúc nhỏ, cuối cùng đơn giản hóa giá trị. Nhưng với lỗi nằm ở một giá trị biên, giảm giá trị sớm có thể giúp tìm nguyên nhân nhanh hơn.

### 8.2. Chuẩn hóa giá trị nhưng giữ quan hệ bằng nhau

Với danh sách mã nguyên, ta có thể gán nhãn nhỏ theo **lần gặp đầu tiên**:

```python
def chuan_hoa_mau_bang_nhau(a: list[int]) -> list[int]:
    nhan: dict[int, int] = {}
    ket_qua: list[int] = []

    for x in a:
        if x not in nhan:
            nhan[x] = len(nhan)
        ket_qua.append(nhan[x])

    return ket_qua


assert chuan_hoa_mau_bang_nhau([8, 3, 8]) == [0, 1, 0]
assert chuan_hoa_mau_bang_nhau([7, 7, -2]) == [0, 0, 1]
```

Phép biến đổi bảo toàn **tính bằng nhau** giữa mọi cặp vị trí, nhưng **không bảo toàn độ lớn, thứ tự số học hay dấu âm/dương**. Chỉ được dùng nó khi những thuộc tính bị mất **không cần thiết cho lỗi đang phân tích**.

### 8.3. Không có thứ tự thu hẹp tốt nhất cho mọi lỗi

Ví dụ, một chương trình sai khi xử lý số nguyên có độ lớn đúng bằng giới hạn kiểu số. Việc “thu nhỏ về 0” có thể khiến lỗi tràn số biến mất. Khi ấy giá trị nhỏ **về chữ số** chưa chắc đơn giản hơn **về nguyên nhân**.

Một bộ thu hẹp tốt thường có nhiều chiến lược và **thử lại oracle sau mỗi bước**, thay vì giả định mọi phép rút gọn đều bảo toàn lỗi.

## 9. Thu hẹp dữ liệu có cấu trúc mà không phá đặc tả

Với đầu vào dạng cây, JSON, mã nguồn hoặc truy vấn SQL, xóa ký tự hoặc xóa phần tử tùy tiện có thể khiến ứng viên không còn hợp lệ.

### 9.1. Ví dụ JSON đặt mượn sách

Giả sử API nhận một yêu cầu:

```json
{
  "request_id": "op-42",
  "user_id": "u7",
  "book_code": "000127",
  "quantity": 1,
  "note": "Giao ở quầy số 2",
  "metadata": {
    "device": "mobile",
    "campaign": "winter"
  }
}
```

Một bộ thu hẹp có thể thử:

1. Bỏ trường `metadata` nếu không bắt buộc.
2. Bỏ `note` nếu không ảnh hưởng lỗi.
3. Thu ngắn các chuỗi tùy chọn.
4. Chỉ giảm `quantity` nếu số lượng đó không cần cho lỗi và vẫn hợp lệ.

Nhưng không nên bỏ `request_id` nếu lỗi liên quan **thử lại cùng thao tác**. Không nên xóa `book_code` nếu API yêu cầu mã sách. Một ứng viên chỉ còn dấu ngoặc `{}` rồi trả lỗi thiếu trường **không phải** bản thu nhỏ có ích cho lỗi đặt mượn trùng.

### 9.2. Thu hẹp theo cây cú pháp thay vì ký tự

Đối với chương trình nguồn:

```python
def f(x):
    if x > 0:
        return x + 1
    return 0
```

Xóa ngẫu nhiên vài ký tự có thể sinh lỗi cú pháp. Một bộ thu hẹp dựa trên **cây cú pháp trừu tượng** (*abstract syntax tree — AST*) có thể thử:

- Xóa một câu lệnh không cần thiết.
- Thay biểu thức phức tạp bằng hằng số cùng kiểu thích hợp.
- Rút một nhánh điều kiện hoặc biểu thức lồng nhau.
- Giảm số lượng khai báo và lời gọi.

Mỗi biến đổi phải giữ **đầu vào còn biên dịch hoặc thông qua bước xác thực thích hợp**, đồng thời giữ lỗi gốc. Với chương trình có kiểu, còn phải tôn trọng ràng buộc kiểu; với hệ thống nhiều tệp, còn có quan hệ import, cấu hình và phụ thuộc.

### 9.3. Thu hẹp đồ thị

Giả sử một thuật toán tìm đường đi trả “không có đường” dù thực tế có đường từ `s` đến `t`. Đầu vào là đồ thị có 100 đỉnh.

Một phép thu hẹp có thể:

- Bỏ các đỉnh và cạnh không nằm trên những vùng liên quan.
- Giữ nguyên định danh `s` và `t`.
- Bỏ các cạnh không ảnh hưởng tới tình huống sai.
- Giảm trọng số nếu thuật toán dùng trọng số, nhưng không làm đổi miền giá trị hợp lệ.

Điều kiện quan trọng là **oracle phải tiếp tục xác nhận có đường đi thật nhưng chương trình nói không có**, không chỉ kiểm tra rằng chương trình bị lỗi bất kỳ.

Một ví dụ rất nhỏ có thể là đồ thị ba đỉnh với hai cạnh liên tiếp:

```text
s → m → t
```

Nếu thuật toán chỉ xem các đỉnh kề trực tiếp mà không duyệt tiếp, nó trả sai cho đồ thị này; còn với `s → t` một cạnh thì có thể trả đúng. Phản ví dụ nhỏ bộc lộ sự thiếu **bước mở rộng qua nhiều cạnh**.

## 10. Kiểm thử dựa trên thuộc tính và cơ chế shrinking

**Kiểm thử dựa trên thuộc tính** (*property-based testing*) không chỉ nêu một vài ví dụ cụ thể. Người viết test xác định:

1. Miền dữ liệu và cách sinh đầu vào.
2. Thuộc tính phải đúng với mọi đầu vào hợp lệ.
3. Cách quan sát và xác nhận kết quả.

Một công cụ có thể sinh nhiều đầu vào để tìm một phản ví dụ. Sau khi tìm thấy, công cụ sẽ thử **thu hẹp** (*shrinking*) nhằm đưa ra ca lỗi gọn hơn.

### 10.1. Thuộc tính cho hàm kiểm tra trùng

Trong Python, có thể mô tả ý tưởng bằng các lệnh:

```python
def property_khong_sai(a: list[int]) -> bool:
    mong_doi = len(set(a)) != len(a)
    thuc_te = co_trung_sai(a)
    return mong_doi == thuc_te
```

Nếu `property_khong_sai(a)` trả `False`, `a` là phản ví dụ. Bộ sinh có thể chủ động tạo nhiều dãy số và bộ thu hẹp có thể tìm về các dãy như `[0,1,0]`.

Với thư viện kiểm thử thuộc tính, cú pháp cụ thể tùy công cụ và phiên bản. Mã dưới đây minh họa **dạng khai báo** của Hypothesis:

```python
from hypothesis import given, strategies as st


@given(st.lists(st.integers(min_value=-5, max_value=5), max_size=20))
def test_nhan_ra_moi_trung_lap(a):
    assert co_trung_sai(a) == (len(set(a)) < len(a))
```

Khi chạy với thư viện đã cài đặt, test trên **có thể tìm phản ví dụ** cho hàm sai, và công cụ thường thử thu hẹp sau khi tìm được. Bài viết không khẳng định một kết quả hay một danh sách tối thiểu **cụ thể** đã được công cụ sinh ra; nó phụ thuộc chiến lược, phiên bản và cấu hình.

### 10.2. Sinh dữ liệu hợp lệ quan trọng không kém shrinking

Nếu chương trình chỉ nhận **danh sách đã sắp xếp**, việc sinh tùy ý danh sách chưa sắp có thể khiến test báo sai một cách vô nghĩa. Bộ sinh phải đáp ứng tiền điều kiện, hoặc bộ phán định phải phân biệt dữ liệu ngoài miền.

Với bài toán xử lý cây, nên sinh **cây hợp lệ** thay vì chuỗi JSON tùy ý. Với API, cần sinh các giá trị khớp schema và ràng buộc nghiệp vụ.

Mục tiêu là phản ví dụ chứng minh **hành vi được yêu cầu không đúng**, không phải chứng minh hệ thống có thể từ chối đầu vào mà nó **không hứa nhận**.

### 10.3. Vì sao thu hẹp không thể thay thế chứng minh?

Một bộ sinh và bộ thu hẹp có thể đưa ra phản ví dụ rất thuyết phục. Nhưng khi chạy 10.000 ca mà không tìm thấy lỗi, ta chỉ biết những ca đã kiểm tra **không vi phạm thuộc tính**.

Không thể suy ra chương trình đúng cho mọi đầu vào trong miền vô hạn chỉ từ số lượng kiểm thử hữu hạn. Để có bảo đảm mạnh hơn, có thể dùng **bất biến**, **quy nạp**, **kiểm chứng mô hình** hoặc phân tích hình thức phù hợp.

## 11. Khác biệt với tìm kiếm nhị phân và với tối ưu hóa

Nhìn bề ngoài, delta debugging có thể giống tìm kiếm nhị phân vì cùng thử xóa nửa dữ liệu. Nhưng logic của hai phương pháp khác nhau:

| Đặc điểm | Tìm kiếm nhị phân | Delta debugging |
| --- | --- | --- |
| Mục tiêu | Tìm phần tử hoặc ngưỡng trong miền có trật tự/đơn điệu. | Tìm đầu vào nhỏ hơn vẫn gây một hành vi. |
| Cơ sở loại bỏ một nửa | So sánh hoặc thuộc tính đơn điệu. | Chỉ loại bỏ nếu oracle xác nhận vẫn FAIL. |
| Kết quả khi cả hai nửa đều PASS | Thường suy được bước tiếp theo theo đặc tả. | Phải thử phần bù, nhóm nhỏ hơn hoặc cách biến đổi khác. |
| Số lần thử | Thường \(O(\log n)\) với bài toán nhị phân tiêu chuẩn. | Có thể nhiều hơn đáng kể, phụ thuộc hình dạng lỗi. |
| Bảo đảm kết quả | Đúng theo tiền điều kiện có thứ tự/đơn điệu. | Tối thiểu theo phép giảm đã xét, không mặc nhiên tối ưu toàn cục. |

**Phân biệt quan trọng:** “có thể tìm một đầu vào nhỏ hơn” là một bài toán **tìm kiếm**; “tìm nhỏ nhất toàn cục” là một bài toán **tối ưu** có thể rất khó. Một công cụ thực tế thường dừng khi không còn phép giảm đơn giản hoặc khi chạm **ngân sách thử nghiệm**.

Không nên hứa “đây là phản ví dụ nhỏ nhất trong mọi trường hợp” nếu chỉ chạy một chiến lược thu hẹp hữu hạn.

## 12. Khi lỗi không ổn định: ngẫu nhiên, timeout và đồng thời

Một lỗi **không ổn định** (*flaky*) là lỗi có thể xảy ra hoặc không xảy ra trên các lần chạy cùng một đầu vào nhìn thấy được. Nguyên nhân có thể là:

- Trạng thái phụ thuộc chưa được đặt lại giữa hai lần chạy.
- Nguồn ngẫu nhiên hoặc hạt giống chưa cố định.
- Lịch thực thi luồng/tiến trình thay đổi.
- Độ trễ mạng, dịch vụ ngoài hoặc timeout.
- Cơ sở dữ liệu có dữ liệu nền khác nhau.
- Phụ thuộc thời gian hệ thống, cấu hình hoặc tài nguyên.

### 12.1. Cùng văn bản đầu vào chưa chắc là cùng thí nghiệm

Với chương trình đơn luồng thuần túy, đầu vào thường đủ để xác định kết quả. Nhưng với API mượn sách, “đầu vào” thực tế có thể bao gồm:

\[
x=(\text{request},\text{trạng thái DB},\text{cấu hình},
\text{lịch sự kiện},\text{môi trường}).
\]

Nếu chỉ lưu lại chuỗi JSON của yêu cầu mà không lưu trạng thái kho sách và chuỗi sự kiện đồng thời, không chắc có thể tái hiện lỗi.

**Bước đầu tiên là khống chế môi trường** trong phạm vi có thể: cố định seed, dựng dữ liệu thử ban đầu, dọn trạng thái sau test, mô phỏng phụ thuộc bên ngoài và ghi lại thứ tự sự kiện quan sát được.

### 12.2. Một lần không xảy ra lỗi chưa đủ để loại bỏ ứng viên

Nếu lỗi có xác suất xuất hiện thấp, một ứng viên thu nhỏ có thể **vẫn giữ lỗi** nhưng các lần chạy ngắn không quan sát thấy. Khi đó bộ phán định phải cân nhắc:

- Chạy lặp có giới hạn để ước lượng mức tái hiện.
- Đánh dấu `UNRESOLVED` thay vì vội gọi `PASS`.
- Giữ cùng seed hoặc cùng lịch sự kiện khi so hai ứng viên, nếu mục tiêu là lỗi theo một lịch cố định.
- Tránh thay đổi timeout tùy tiện để “gây lỗi” nếu điều đó tạo một kiểu thất bại khác.

Ví dụ, nếu mỗi lần chạy độc lập có xác suất lỗi \(p\), xác suất **không thấy lỗi** trong \(k\) lần chạy là \((1-p)^k\). Công thức này chỉ có ý nghĩa khi giả định các lần chạy độc lập và xác suất ổn định. Trong hệ thống thật, lỗi thường phụ thuộc tải và trạng thái nên các giả định này có thể không đúng.

Với những lỗi đồng thời khó tái hiện, **điều khiển lịch thực thi** hoặc mô phỏng thứ tự các bước có thể đáng tin cậy hơn lặp vô hạn với thời gian chờ ngẫu nhiên.

### 12.3. Không nên “thu nhỏ” chỉ bằng cách tăng lỗi

Một phép thu hẹp làm giảm timeout từ 10 giây xuống 1 mili giây có thể khiến chương trình bị ngắt nhanh hơn, nhưng không chứng minh đã giữ **lỗi logic ban đầu**. Nó có thể chỉ tạo ra một lỗi timeout mới.

Tương tự, làm dữ liệu sai định dạng để gây ngoại lệ không chứng minh được bug xử lý dữ liệu hợp lệ. Bộ phán định cần gắn với **thuộc tính vi phạm**, không chỉ trạng thái “có exception”.

## 13. Thu hẹp lỗi đồng thời và giao dịch cơ sở dữ liệu

Các chương trình trên hệ điều hành, dịch vụ mạng và cơ sở dữ liệu thường có đầu vào gồm **nhiều hành động và trạng thái**, thay vì một danh sách đơn giản.

### 13.1. Tình huống mượn sách còn một bản

Giả sử:

- Kho có đúng **một** bản sách khả dụng.
- Hai người dùng A và B cùng gửi yêu cầu mượn hợp lệ.
- Ứng dụng đọc số bản còn, sau đó tạo phiếu và ghi lại tồn kho nhưng **thiếu cơ chế đồng bộ thích hợp**.

Một lịch xen kẽ minh họa:

| Bước | Tác nhân | Hành động | Quan sát |
| ---: | --- | --- | --- |
| 1 | A | Đọc tồn kho. | Thấy 1. |
| 2 | B | Đọc tồn kho. | Cũng thấy 1. |
| 3 | A | Tạo phiếu mượn A; ghi tồn kho thành 0. | Một phiếu. |
| 4 | B | Tạo phiếu mượn B; ghi tồn kho thành 0 theo dữ liệu đã đọc. | Hai phiếu, tồn kho vẫn 0. |

Nếu hệ thống **cho phép hai phiếu thành công** dù ban đầu chỉ có một bản, một bất biến nghiệp vụ đã bị vi phạm. Lưu ý tồn kho cuối bằng 0 **không tự chứng minh hệ thống đúng**: cần kiểm tra **số phiếu thành công** so với số bản cho phép.

Đây là lịch xảy ra với một kiểu hiện thực có lỗi và cơ chế cô lập không đủ; **không phải** khẳng định mọi cơ sở dữ liệu hay mọi giao dịch có thể thực hiện y hệt lịch này. Khóa, mức cô lập, cập nhật có điều kiện và cách tạo phiếu có thể ngăn hiện tượng đó.

### 13.2. Một phản ví dụ nhỏ cho lỗi tranh chấp

Trong thử nghiệm ban đầu có thể có:

- 100 người dùng.
- 50 đầu sách.
- 1.000 yêu cầu.
- Nhiều thao tác cập nhật và sự kiện mạng.

Ta muốn thu hẹp thành:

```text
1 đầu sách; tồn kho ban đầu = 1.
2 người dùng có quyền mượn.
2 yêu cầu mượn cùng đầu sách.
Lịch xen kẽ đủ để cả hai cùng thấy tồn kho 1.
Kết quả sai: có 2 phiếu thành công.
```

Điều kiện **giữ lại** là bất biến “không thể tạo nhiều phiếu thành công hơn số bản hợp lệ”, không chỉ một thông báo lỗi. Có thể bỏ các sự kiện không liên quan, nhưng không được làm mất điều kiện tranh chấp giữa hai yêu cầu.

### 13.3. Giữ quan hệ nhân quả khi xóa sự kiện

Trong một lịch sự kiện, không phải phần tử nào cũng độc lập:

- `REQUEST` phải xuất hiện trước phản hồi của chính yêu cầu.
- `BEGIN_TRANSACTION` phải trước thao tác nằm trong giao dịch.
- `COMMIT` chỉ có ý nghĩa sau những thao tác đã thực hiện.
- Các sự kiện thuộc một tiến trình phải tôn trọng **thứ tự chương trình**.

Xóa một sự kiện bắt buộc có thể làm lịch không còn **khả thi**. Do đó bộ thu hẹp nên làm việc trên **sự kiện có cấu trúc**, nhóm sự kiện liên quan hoặc một mô hình điều phối có thể chạy lại, thay vì xóa ngẫu nhiên các dòng nhật ký.

### 13.4. Cách sửa phải bảo vệ bất biến nghiệp vụ

Một hướng phòng tránh tranh chấp là cập nhật tồn kho **có điều kiện** và tạo phiếu trong giao dịch thích hợp:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_code = '000127'
  AND available_copies > 0;
```

Ứng dụng phải kiểm tra **số hàng bị ảnh hưởng**: nếu 0, không được tạo phiếu thành công. Việc cập nhật và tạo phiếu cần nhất quán trong phạm vi giao dịch phù hợp; nếu ở nhiều dịch vụ hoặc nhiều kho dữ liệu, cần cơ chế điều phối riêng.

Sau khi sửa, hãy chạy lại **phản ví dụ đã thu hẹp** và những trường hợp cạnh tranh khác. Không nên cho rằng một câu SQL đơn lẻ tự động bảo đảm mọi bất biến của hệ thống phân tán.

## 14. Thu hẹp lỗi liên quan mạng và trạng thái lâu dài

Một ví dụ khác là **thử lại yêu cầu** (*retry*) khi phản hồi bị mất.

### 14.1. Kịch bản ban đầu

Khách hàng gửi yêu cầu đặt sách với `operation_id="op-42"`. Máy chủ xử lý thành công nhưng phản hồi bị thất lạc. Khách hàng gửi lại cùng yêu cầu; chương trình thiếu cơ chế chống lặp có thể tạo **hai phiếu**.

Một lịch tối giản:

```text
1. Client gửi (op-42, book=000127).
2. Server ghi phiếu thứ nhất.
3. Phản hồi bị mất.
4. Client gửi lại cùng operation_id.
5. Server ghi phiếu thứ hai.    <-- Vi phạm: cùng thao tác tạo hai hiệu ứng.
```

Đầu vào cần thu hẹp không chỉ gồm **nội dung request**, mà còn gồm sự kiện **mất phản hồi** và **thử lại**. Nếu bỏ sự kiện thử lại, lỗi có thể biến mất; nếu bỏ khóa thao tác, ta có thể thay đổi hẳn hợp đồng của API.

### 14.2. Kiểm tra bằng hậu điều kiện

Sau khi mô phỏng, oracle có thể kiểm tra:

\[
\operatorname{countLoans}(\text{operation\_id}=\text{"op-42"})\le1.
\]

Nếu có 2 phiếu, lỗi còn tồn tại. Một kiểm thử chỉ nhìn phản hồi HTTP có thể bỏ sót lỗi vì cả hai lần đều trả thành công, trong khi **trạng thái lưu trữ** mới là bằng chứng vi phạm.

Trong hệ thống thật, lưu trạng thái chống lặp và hiệu ứng nghiệp vụ phải được phối hợp nhất quán. Thu hẹp tốt giúp xác định chính xác các điều kiện: **một khóa thao tác, hai lần gửi và một lần mất phản hồi**.

## 15. Từ phản ví dụ tới sửa lỗi: quy trình có thể lặp lại

Một quy trình thực hành:

### Bước 1 — Viết rõ thuộc tính bị vi phạm

Đừng bắt đầu bằng “chương trình crash”. Hãy nêu:

> “Với mọi danh sách số nguyên, hàm trả `True` khi và chỉ khi có hai vị trí khác nhau chứa cùng giá trị.”

Hoặc:

> “Một bản sách không được tạo thành hai lượt mượn thành công đồng thời nếu chỉ còn một bản.”

Thuộc tính giúp chọn **oracle** và loại bỏ các dữ liệu gây lỗi không liên quan.

### Bước 2 — Chốt một đầu vào tái hiện được

Lưu dữ liệu và điều kiện thực thi tối thiểu để chạy lại: đầu vào, phiên bản, cấu hình, trạng thái cơ sở dữ liệu, seed, lịch sự kiện nếu cần.

### Bước 3 — Xác định đơn vị thu hẹp

Các đơn vị có thể là:

- Một phần tử danh sách.
- Một đoạn ký tự.
- Một nút AST.
- Một hàng cơ sở dữ liệu.
- Một yêu cầu hoặc nhóm sự kiện có quan hệ nhân quả.

Không nên xóa đơn vị mà việc xóa chắc chắn làm đầu vào **không hợp lệ**, trừ khi cơ chế thu hẹp có cách sửa cấu trúc tương ứng.

### Bước 4 — Thử các phép giảm lớn trước

Thử xóa nửa, xóa nhóm, bớt trường hoặc giảm số tiến trình. Mỗi phép giảm phải **được oracle xác nhận vẫn FAIL**.

### Bước 5 — Thu nhỏ các giá trị còn lại

Thử số nhỏ, chuỗi ngắn, cây nông hơn, ít cạnh hơn; giữ các điều kiện cần thiết như khoảng cách biên, thứ tự hoặc định danh.

### Bước 6 — Giải thích cơ chế gây lỗi

Không chỉ lưu một input nhỏ. Hãy viết:

- **Kỳ vọng:** chương trình phải làm gì?
- **Thực tế:** chương trình đã làm gì?
- **Điều kiện tối thiểu:** yếu tố nào không thể bỏ mà vẫn thấy lỗi?
- **Giả thuyết nguyên nhân:** nhánh, bất biến hoặc điều kiện nào đang sai?

### Bước 7 — Viết kiểm thử hồi quy trước khi sửa

Một kiểm thử hồi quy tốt nên:

1. Thất bại trên phiên bản có lỗi.
2. Thành công trên phiên bản đã sửa.
3. Không phụ thuộc tùy tiện vào thứ tự các bài test hoặc dịch vụ ngoài.
4. Kiểm tra **đặc tả**, không kiểm tra một chi tiết triển khai không cần thiết.

Ví dụ:

```python
def test_nhan_ra_trung_lap_khong_ke_nhau():
    assert co_trung_dung([0, 1, 0]) is True


def test_khong_co_trung_lap():
    assert co_trung_dung([0, 1, 2]) is False


def test_trung_lap_ke_nhau():
    assert co_trung_dung([0, 0]) is True
```

Trong môi trường chuyên nghiệp, có thể dùng `pytest` hoặc công cụ tương đương để quản lý các kiểm thử. Ví dụ trên là mã minh họa; bài học không giả định nó đã được thực thi trên dự án.

### Bước 8 — Kiểm tra rộng hơn sau sửa

Phản ví dụ nhỏ có thể chỉ là **một** trường hợp của lỗi. Hãy bổ sung các lớp tương đương và trường hợp biên:

- Danh sách rỗng và một phần tử.
- Trùng ngay cạnh nhau, trùng cách xa nhau.
- Nhiều giá trị trùng, số âm, số 0.
- Dữ liệu lớn, dữ liệu có thứ tự và không có thứ tự.

Với lỗi đồng thời, cần kiểm tra thêm nhiều lịch xen kẽ hợp lệ và các trường hợp có một, hai hoặc nhiều yêu cầu tranh chấp.

## 16. Phản ví dụ trong kiểm chứng hình thức và kiểm chứng mô hình

Trong **kiểm chứng mô hình** (*model checking*), ta mô tả:

- Tập trạng thái có thể đạt tới.
- Quan hệ chuyển trạng thái.
- Một thuộc tính an toàn cần thỏa, ví dụ “không bao giờ có hai tiến trình cùng sở hữu khóa độc quyền”.

Nếu công cụ tìm được đường đi từ trạng thái đầu tới trạng thái vi phạm, đường đi ấy là một **vết phản ví dụ** (*counterexample trace*).

### 16.1. Ví dụ máy trạng thái đơn giản

Giả sử có:

```text
S0: khóa tự do
S1: tiến trình A giữ khóa
S2: tiến trình B giữ khóa
S3: A và B cùng giữ khóa   <-- trạng thái lỗi
```

Thuộc tính an toàn:

\[
\forall s\in Reachable:\ \neg(AOwns(s)\land BOwns(s)).
\]

Một vết đưa hệ thống tới \(S3\) bác bỏ thuộc tính này. Để **thu hẹp vết**, ta có thể loại các chuyển trạng thái không liên quan, miễn là vết còn là đường đi hợp lệ và vẫn dẫn tới trạng thái vi phạm.

### 16.2. Vết ngắn nhất trong đồ thị hữu hạn

Nếu toàn bộ mô hình đã được mô tả thành đồ thị hữu hạn, các cạnh có cùng chi phí bước và ta cần **ít bước chuyển nhất** để tới một trạng thái lỗi, **duyệt theo chiều rộng (BFS)** có thể tìm một vết có số cạnh tối thiểu.

Đây là một trường hợp **có bảo đảm tối thiểu toàn cục theo số bước** trong mô hình đã định. Nó khác với ddmin, vốn thường chỉ có thể đưa ra phản ví dụ tối thiểu theo một số phép giảm.

Tuy vậy, vết ít bước nhất không nhất thiết **dễ hiểu nhất**: một vết có thêm một vài sự kiện nhưng chỉ liên quan một tiến trình có thể dễ diễn giải hơn một vết ngắn với nhiều tương tác phức tạp.

### 16.3. Phản ví dụ hay giới hạn của mô hình?

Một phản ví dụ do công cụ kiểm chứng trả về còn phải được đối chiếu với **hệ thống thực**. Nếu mô hình cho phép một chuyển trạng thái mà hệ thống thực không thể xảy ra, vết đó có thể là **phản ví dụ giả do trừu tượng hóa**.

Ngược lại, nếu mô hình bỏ qua những sự kiện quan trọng, việc công cụ không tìm ra phản ví dụ **không chứng minh** hệ thống thật an toàn tuyệt đối. Muốn dùng kết quả kiểm chứng, phải nêu rõ giả định mô hình và mức tương ứng với triển khai.

## 17. Thu hẹp trong bài toán hiệu năng và độ phức tạp

Không phải lỗi nào cũng là **kết quả sai**. Một chương trình có thể đúng nhưng chạy quá lâu hoặc dùng quá nhiều bộ nhớ.

Ví dụ, một hàm tìm trùng có hai vòng lặp lồng nhau, thời gian \(O(n^2)\). Với \(n=10\), kết quả xuất hiện gần như ngay lập tức; với \(n=100.000\), thời gian có thể vượt yêu cầu.

### 17.1. “Gây lỗi” phải được định nghĩa lại

Một oracle hiệu năng có thể đặt:

> “Với cấu hình thử nghiệm cố định, đầu vào này làm thời gian vượt ngưỡng \(T\).”

Nhưng điều kiện này phụ thuộc CPU, tải nền, bộ nhớ đệm, độ trễ I/O và các yếu tố bên ngoài. Thu hẹp chỉ theo thời gian một lần chạy rất dễ nhiễu.

Cách tiếp cận tốt hơn có thể là:

- Đo lặp nhiều lần theo phương pháp thống nhất.
- Theo dõi số thao tác cấu trúc, ví dụ số phép so sánh.
- Dùng bộ đếm chi phí trong phiên bản kiểm thử.
- Kiểm tra phân tích độ phức tạp của thuật toán.

### 17.2. Phản ví dụ nhỏ chưa chắc biểu hiện lỗi hiệu năng

Một đầu vào gồm ba phần tử có thể giúp phát hiện nhánh lặp thừa, nhưng **không đủ lớn để vượt SLA**. Nếu oracle chỉ là “chạy lâu hơn 1 giây”, quá trình thu hẹp có thể dừng ở kích thước lớn.

Ta có thể tách hai mục tiêu:

1. **Phản ví dụ tối thiểu cho ngưỡng hiệu năng** trong môi trường đo nhất định.
2. **Ví dụ nhỏ giải thích cấu trúc thuật toán xấu**, chẳng hạn thao tác tìm tuyến tính nằm trong vòng lặp khiến tổng số phép so sánh tăng bậc hai.

Hai kết quả phục vụ các mục đích khác nhau và có thể không trùng nhau.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách tránh |
| --- | --- | --- |
| Thu hẹp mà không xác định đặc tả. | Không biết “vẫn sai” nghĩa là gì. | Viết điều kiện FAIL dựa trên đầu ra và hậu điều kiện đúng. |
| Chỉ nhìn “có exception” là đủ. | Có thể biến bug gốc thành lỗi cú pháp hoặc lỗi môi trường. | Giữ cùng loại vi phạm hoặc chữ ký lỗi thích hợp. |
| Xóa đến khi đầu vào không hợp lệ. | Test không còn đại diện bài toán cần giải. | Giữ schema, kiểu, quan hệ tham chiếu và miền hợp lệ. |
| Gọi một phản ví dụ 1-tối thiểu là nhỏ nhất toàn cục. | Tuyên bố vượt quá bằng chứng. | Nêu rõ thước đo và phép giảm đã dùng. |
| Coi chia nhóm của ddmin giống binary search. | Không có tính đơn điệu để loại bỏ một nửa chắc chắn. | Thử cả tập con, phần bù và chia nhỏ hơn. |
| Giảm giá trị nhưng làm mất thuộc tính gây lỗi. | Lỗi biến mất hoặc đổi nguyên nhân. | Kiểm tra lại oracle sau từng phép thay đổi. |
| Chạy một lần với lỗi không ổn định. | Có thể loại nhầm ứng viên vẫn gây lỗi. | Cố định môi trường và phân biệt PASS/FAIL/UNRESOLVED. |
| Bỏ các sự kiện nhân quả khi thu hẹp lịch đồng thời. | Lịch không còn khả thi. | Giữ thứ tự chương trình và quan hệ phụ thuộc sự kiện. |
| Dùng cùng mã lỗi cho mọi tầng. | Có thể chấp nhận lỗi mới không liên quan. | Kiểm tra bất biến nghiệp vụ và loại lỗi cụ thể. |
| Chỉ sửa để một test nhỏ chuyển xanh. | Lỗi có thể tồn tại ở các lớp đầu vào khác. | Bổ sung kiểm thử biên, thuộc tính và kiểm tra hồi quy. |
| Sử dụng dữ liệu sản xuất nhạy cảm trực tiếp trong báo lỗi. | Có nguy cơ lộ thông tin người dùng. | Tạo dữ liệu tổng hợp, ẩn danh hóa đúng cách và giới hạn quyền truy cập. |
| Tự nhận kết quả kiểm thử đã chạy khi chỉ viết mã. | Sai về mức độ bằng chứng. | Phân biệt mã minh họa, test đã thực thi và kết quả đo thực tế. |

## 19. Bài tập thực hành có gợi ý

### Bài 1 — Thu hẹp sai lệch tìm phần tử trùng

Cho:

```text
[15, 2, 7, 11, 2, 9, 4]
```

Giả sử hàm chỉ kiểm tra hai phần tử kề nhau, còn đặc tả cần tìm phần tử trùng ở bất kỳ hai vị trí nào.

1. Tìm một phản ví dụ có ba phần tử bằng cách xóa.
2. Thay giá trị bằng các số nhỏ nhưng giữ quan hệ bằng nhau.
3. Chứng minh vì sao không thể chỉ dùng hai phần tử để bộc lộ **chính lỗi này**.

**Gợi ý:** giữ hai số 2 và một số khác đứng giữa, ví dụ `[2,7,2]`; chuẩn hóa thành `[0,1,0]`. Với hai phần tử, nếu có trùng thì chúng phải kề nhau, nên hàm sai không thể bỏ sót trường hợp ấy.

### Bài 2 — Off-by-one trong tìm kiếm nhị phân

Xét hàm sai:

```python
def tim_nhi_phan_sai(a: list[int], x: int) -> int | None:
    left = 0
    right = len(a) - 1

    while left < right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return None
```

**Yêu cầu:** hàm phải tìm `x` trong mảng đã sắp xếp, hoặc trả `None` nếu không có.

Hãy bắt đầu bằng mảng `[2,5,9,12]` và giá trị cần tìm 12. Sau đó thu hẹp đầu vào.

**Gợi ý:** `([12], 12)` là một phản ví dụ rất nhỏ. Hàm không xét phần tử còn lại khi `left == right`, vì điều kiện `while left < right` đã sai. Cách sửa đơn giản là dùng `while left <= right` với biên phải **bao gồm**; hoặc đổi sang cách biểu diễn đoạn **nửa mở** `[left,right)` và điều kiện/cập nhật tương ứng. Không được trộn hai quy ước biên.

### Bài 3 — Đầu vào JSON có trường bắt buộc

Một API tính tổng tiền của các mục trong giỏ hàng. Đầu vào có các trường:

```json
{
  "user_id": "u1",
  "items": [
    {"product_id": "p1", "qty": 1, "price": 20},
    {"product_id": "p2", "qty": 2, "price": 15}
  ],
  "note": "Đặt gấp"
}
```

Giả sử lỗi là chương trình **bỏ qua số lượng `qty` và chỉ cộng mỗi đơn giá một lần**.

1. Trường nào có thể thử bỏ trước?
2. Mục hàng nào nên giữ để vẫn bộc lộ lỗi?
3. Phản ví dụ nhỏ hợp lệ trông như thế nào?

**Gợi ý:** có thể bỏ `note` và các mục hàng không liên quan; phải giữ một mục có `qty>1`. Chẳng hạn một giỏ có `items=[{"product_id":"p2","qty":2,"price":15}]`, với `user_id` nếu schema bắt buộc. Giá trị đúng là 30, còn hiện thực sai trả 15.

### Bài 4 — Đồ thị và đường đi nhiều cạnh

Thuật toán lỗi chỉ kiểm tra cạnh trực tiếp `s → t`, nhưng yêu cầu là tìm **đường đi bất kỳ** từ `s` tới `t`.

1. Hãy tạo đồ thị nhỏ nhất thể hiện cần đi qua một đỉnh trung gian.
2. Viết bộ phán định bằng BFS hoặc DFS làm bản tham chiếu.
3. Những phép xóa cạnh nào làm lỗi biến mất?

**Gợi ý:** ba đỉnh `s,m,t` và hai cạnh `s→m`, `m→t`. Nếu bỏ một trong hai cạnh, không còn đường đi; nếu thêm cạnh `s→t`, thuật toán sai có thể tình cờ trả đúng.

### Bài 5 — Lỗi đặt mượn đồng thời

Ban đầu có 10 người dùng và 5 mã sách, mỗi mã có nhiều bản. Hệ thống đôi khi tạo hai phiếu cho một bản còn lại.

Hãy đề xuất những đơn vị thu hẹp:

- Số người dùng.
- Số mã sách.
- Số bản khả dụng ban đầu.
- Số yêu cầu.
- Số sự kiện xen kẽ.

**Gợi ý:** một phản ví dụ giải thích rõ có thể chỉ cần **một sách, một bản, hai người dùng, hai yêu cầu**, và lịch cho thấy cả hai cùng đọc tồn kho bằng 1 trước khi ghi. Kiểm tra **số phiếu thành công**, không chỉ giá trị tồn kho sau cùng.

### Bài 6 — Phản ví dụ có ý nghĩa với yêu cầu hiệu năng

Một thuật toán mất \(O(n^2)\) phép so sánh và phải hoàn thành trước 100 ms với một cấu hình nhất định.

1. Vì sao không nên chỉ dùng một lần đo khi thu hẹp?
2. Có thể dùng chỉ số nào ít phụ thuộc vào môi trường hơn thời gian?
3. Vì sao đầu vào 2 phần tử có thể giải thích cấu trúc lỗi nhưng không vượt 100 ms?

**Gợi ý:** đo lặp và theo dõi **số phép so sánh**. Phản ví dụ cho tính chất “độ trễ vượt ngưỡng” khác với ví dụ giải thích “thuật toán thực hiện quá nhiều phép so sánh theo bậc hai”.

### Bài 7 — Tối thiểu cục bộ và toàn cục

Giả sử một bộ phán định trả FAIL với `[A,B,C]` và `[A]`, nhưng PASS với cả ba cách xóa **đúng một phần tử** từ `[A,B,C]`.

1. `[A,B,C]` có 1-tối thiểu theo phép xóa một phần tử không?
2. Có phải phản ví dụ nhỏ nhất toàn cục không?
3. Phải thay đổi chiến lược thu hẹp thế nào?

**Đáp án:** (1) Có. (2) Không, vì `[A]` cũng FAIL mà nhỏ hơn. (3) Thử xóa nhiều phần tử cùng lúc, xét các tập con theo nhóm hoặc dùng những phép biến đổi khác; không dừng ở việc thử xóa một phần tử.

## 20. Bảng kiểm dùng trong thực tế

Trước khi công bố một phản ví dụ đã thu hẹp, hãy kiểm tra:

1. **Đặc tả:** Tôi đã viết rõ hành vi đúng cho đầu vào hợp lệ chưa?
2. **Miền đầu vào:** Ví dụ hiện tại còn hợp lệ theo yêu cầu không?
3. **Bộ phán định:** Tôi đang kiểm tra **cùng loại vi phạm** hay chỉ một lỗi bất kỳ?
4. **Khả năng tái hiện:** Tôi có thể chạy lại với cùng dữ liệu và trạng thái cần thiết không?
5. **Thước đo nhỏ:** Đang tối ưu số phần tử, độ sâu, số sự kiện hay độ lớn giá trị?
6. **Bảo toàn cấu trúc:** Tôi có giữ schema, kiểu, thứ tự cần thiết và quan hệ nhân quả không?
7. **Mức tối thiểu:** Tôi chỉ chứng minh tối thiểu theo phép xóa, hay thực sự có bảo đảm khác?
8. **Độ ổn định:** Nếu test có tính ngẫu nhiên, tôi có chính sách `UNRESOLVED` và kiểm tra lặp thích hợp không?
9. **Nguyên nhân:** Phản ví dụ giúp giải thích nhánh/điều kiện/bất biến nào sai?
10. **Hồi quy:** Tôi đã lưu ca kiểm thử để phát hiện lỗi quay lại chưa?
11. **Phạm vi kết luận:** Tôi có phân biệt kết quả kiểm thử trên vài trường hợp với chứng minh đúng cho mọi trường hợp không?
12. **Quyền riêng tư:** Dữ liệu dùng báo lỗi có tránh lộ thông tin nhạy cảm hoặc dữ liệu sản xuất không?

## 21. Tổng kết

Một **phản ví dụ** là đầu vào hợp lệ bác bỏ một tuyên bố chương trình luôn đúng. **Thu hẹp phản ví dụ** là quá trình tìm đầu vào đơn giản hơn mà vẫn giữ đúng hành vi sai, nhằm chuyển từ triệu chứng phức tạp sang một nguyên nhân có thể quan sát và giải thích.

Các nguyên tắc cốt lõi:

- **Bắt đầu từ đặc tả** và một bộ phán định rõ ràng; không xem mọi ngoại lệ là cùng một lỗi.
- **Giữ FAIL và giữ tính hợp lệ** qua từng phép xóa, đơn giản hóa hoặc biến đổi có cấu trúc.
- **Phân biệt tối thiểu cục bộ với toàn cục**; ddmin thường hướng tới 1-minimal trong miền phép giảm đã định, không hứa đáp án tối ưu tuyệt đối.
- **Kiểm soát môi trường và trạng thái** khi lỗi phụ thuộc ngẫu nhiên, mạng, cơ sở dữ liệu hoặc lịch thực thi đồng thời.
- **Đưa phản ví dụ nhỏ thành kiểm thử hồi quy**, rồi mở rộng kiểm tra sau khi sửa, không chỉ làm một test chuyển sang màu xanh.

Trong tư duy khoa học máy tính, phản ví dụ là công cụ mạnh để bác bỏ một mệnh đề **“đúng với mọi đầu vào”**. Một ví dụ nhỏ, rõ và tái hiện được thường đem lại nhiều thông tin hơn một nhật ký lỗi dài hàng nghìn dòng. Khi gặp lỗi khó, hãy hỏi: **“Điều gì chắc chắn sai theo đặc tả? Những phần nào của đầu vào không cần thiết để thấy nó? Và sau khi bỏ hết những thứ ấy, cơ chế gây sai còn lại là gì?”**
