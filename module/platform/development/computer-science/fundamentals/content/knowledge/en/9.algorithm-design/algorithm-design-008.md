# Biến đổi cách biểu diễn để bài toán dễ giải hơn

> **Chương:** Thiết kế thuật toán  
> **Chủ đề:** Chọn và chuyển đổi cách biểu diễn dữ liệu, trạng thái hoặc quan hệ để làm lộ cấu trúc hữu ích của bài toán, từ đó thiết kế thuật toán đúng, dễ kiểm chứng và phù hợp với tài nguyên thực tế.

Một thư viện có một triệu đầu sách. Người dùng liên tục gửi mã sách để hỏi tên sách tương ứng.

Nếu thông tin được lưu dưới dạng **danh sách không có thứ tự**, mỗi lần tìm có thể phải duyệt gần một triệu bản ghi. Nhưng nếu tạo **bảng ánh xạ từ mã sách tới bản ghi**, phần lớn lượt tra cứu có thể truy cập trực tiếp theo khóa, không cần quét từ đầu.

Bài toán nghiệp vụ **không đổi**: vẫn phải tìm đúng sách theo mã. Điều thay đổi là **cách biểu diễn thông tin** và thao tác thuật toán có thể sử dụng trên biểu diễn đó.

Đây là một chiến lược thiết kế thuật toán quan trọng:

> **Đôi khi cách giải tốt nhất không phải viết một vòng lặp thông minh hơn, mà là biểu diễn lại bài toán sao cho thao tác cần làm trở nên đơn giản.**

Biến đổi biểu diễn có thể gồm sắp xếp dữ liệu, xây chỉ mục, gom nhóm theo khóa, tính tổng tiền tố, nén tọa độ, mô hình hóa quan hệ thành đồ thị hoặc đưa các ràng buộc nghiệp vụ về những trạng thái tường minh. Tuy nhiên, phép biến đổi chỉ hữu ích khi nó **giữ được ý nghĩa cần thiết** và chi phí chuyển đổi hợp lý với cách sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bài toán**, **biểu diễn của bài toán**, **cấu trúc dữ liệu** và **thuật toán**.
2. Xác định thông tin nào phải giữ nguyên khi chuyển từ biểu diễn gốc sang biểu diễn mới.
3. Sử dụng bảng băm, sắp xếp, tổng tiền tố, mảng hiệu, nén tọa độ, khoảng nửa mở và đồ thị để đơn giản hóa các bài toán phù hợp.
4. Phân tích chi phí **chuẩn bị dữ liệu – thực hiện truy vấn – cập nhật – lưu trữ**, thay vì chỉ tính một thao tác riêng lẻ.
5. Đưa ra lập luận về tính đúng đắn, phản ví dụ và trường hợp biên cho một phép biến đổi.
6. Nhận ra những trường hợp chuyển đổi có thể làm mất thông tin, thay đổi ngữ nghĩa hoặc gây sai lệch khi dữ liệu cập nhật.
7. Liên hệ chiến lược này với tìm kiếm, hệ điều hành, mạng, cơ sở dữ liệu và phần mềm thực tế.

## 2. Bài toán không đồng nhất với cách biểu diễn

Hãy phân biệt bốn lớp:

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Bài toán** | Câu hỏi cần trả lời theo một đặc tả. | “Tìm sách có mã `000127`.” |
| **Dữ liệu đầu vào** | Thông tin mà bài toán được đặt trên đó. | Các bản ghi sách, mã định danh, tên và số bản khả dụng. |
| **Biểu diễn** | Cách mã hóa và tổ chức thông tin. | Danh sách, bảng băm, mảng đã sắp xếp, cây chỉ mục. |
| **Thuật toán** | Quy trình thao tác trên biểu diễn để tạo kết quả. | Quét tuyến tính, tra bảng băm, tìm nhị phân. |

Một biểu diễn **không tự giải bài toán**. Ví dụ, tạo bảng băm chỉ có ý nghĩa nếu khóa, chính sách trùng khóa và cách cập nhật được xác định đúng. Ngược lại, một thuật toán hoàn toàn hợp lệ trên mảng đã sắp xếp có thể **sai** trên danh sách chưa sắp xếp.

### 2.1. Mô hình “chuyển đổi – xử lý – diễn giải”

Ta có thể mô tả chiến lược:

```mermaid
flowchart LR
    A["Dữ liệu hoặc bài toán gốc"] --> B["Biến đổi biểu diễn"]
    B --> C["Biểu diễn phù hợp"]
    C --> D["Thuật toán trên biểu diễn mới"]
    D --> E["Diễn giải hoặc khôi phục kết quả"]
    E --> F["Kết quả theo đặc tả gốc"]
```

Giả sử \(x\) là đầu vào gốc, \(T(x)\) là biểu diễn mới, \(A\) là thuật toán làm việc trên biểu diễn mới và \(R\) là cách chuyển kết quả về ngữ nghĩa ban đầu.

Yêu cầu đúng đắn tổng quát là:

\[
\boxed{R(A(T(x)))\ \text{đáp ứng đặc tả bài toán gốc trên }x.}
\]

Nếu bài toán có một hàm kết quả xác định \(F(x)\), ta có thể viết mạnh hơn:

\[
R(A(T(x)))=F(x)
\]

với mọi \(x\) thuộc miền hợp lệ.

Không phải biến đổi nào cũng cần **khôi phục toàn bộ dữ liệu gốc**. Ví dụ, khi chỉ cần biết hai phần tử có cùng mã hay không, một cấu trúc tập hợp khóa có thể là đủ. Nhưng nếu cần trả lại **tên sách và vị trí gốc**, biểu diễn phải giữ hoặc cho phép tra lại những thông tin đó.

### 2.2. Tính đúng theo câu hỏi đang giải

Có hai mức bảo toàn cần phân biệt:

- **Bảo toàn dữ liệu:** từ biểu diễn mới có thể dựng lại đầy đủ thông tin gốc, nếu đó là mục tiêu.
- **Bảo toàn câu trả lời:** có thể trả lời đúng **những truy vấn đã định**, dù một phần dữ liệu không liên quan đã bị bỏ đi.

Ví dụ, biến danh sách `[4, 2, 4]` thành tập hợp `{2, 4}` bảo toàn câu hỏi “4 có xuất hiện không?”, nhưng **không bảo toàn số lần xuất hiện** của 4, thứ tự hoặc vị trí ban đầu. Phép biến đổi này đúng cho truy vấn **tư cách thành viên** nhưng sai nếu dùng để đếm tần suất hoặc xác định phần tử thứ hai.

Trước khi chọn cách biểu diễn, cần hỏi: **Bài toán cần quan sát những thuộc tính nào?**

## 3. Vì sao thay đổi biểu diễn có thể làm thuật toán dễ hơn?

Một số thao tác khó vì dữ liệu chưa thể hiện quan hệ mà thuật toán cần:

| Dữ liệu ban đầu | Biến đổi hữu ích | Thao tác trở nên thuận tiện |
| --- | --- | --- |
| Danh sách bản ghi chưa tổ chức theo mã | Bảng ánh xạ `mã → bản ghi` | Tra cứu chính xác theo khóa. |
| Dãy giá trị chưa có thứ tự | Sắp xếp | Tìm kiếm nhị phân, hai con trỏ, phát hiện nhóm trùng. |
| Dãy số với nhiều truy vấn tổng đoạn | Tổng tiền tố | Tính tổng một đoạn bằng hiệu hai giá trị. |
| Nhiều lệnh cộng giá trị trên các đoạn | Mảng hiệu | Gom cập nhật trước, tính kết quả hàng loạt sau. |
| Các tọa độ nguyên rất lớn nhưng chỉ có ít giá trị | Nén tọa độ | Dùng chỉ số nhỏ trong mảng và cấu trúc chỉ mục. |
| Những khoảng thời gian đầu cuối khó thống nhất | Khoảng nửa mở `[bắt đầu, kết thúc)` | Xử lý biên và nối các đoạn không chồng lấn. |
| Danh sách các ràng buộc trước–sau | Đồ thị có hướng | Sắp xếp topo, phát hiện chu trình phụ thuộc. |
| Nhiều cờ quyền độc lập, số lượng nhỏ | Mặt nạ bit | Kiểm tra và kết hợp quyền bằng thao tác bit. |

Một phép biến đổi có thể tăng **chi phí chuẩn bị** nhưng giảm **chi phí của rất nhiều truy vấn tiếp theo**. Vì vậy tối ưu hóa không thể tách khỏi số lần sử dụng và tần suất dữ liệu thay đổi.

## 4. Phương pháp thiết kế một phép biến đổi biểu diễn

Trước khi viết mã, hãy làm theo sáu bước:

1. **Đặc tả truy vấn hoặc quyết định cần thực hiện.** Ví dụ: tìm đúng một sách theo mã, không phải tìm theo tên gần đúng.
2. **Tìm thao tác tốn kém.** Có phải mỗi truy vấn đều quét toàn bộ danh sách, tính lại tổng hay giải lại một quan hệ đã biết?
3. **Tìm cấu trúc tiềm ẩn.** Dữ liệu có khóa duy nhất, thứ tự, quan hệ cộng dồn, phân cấp hay ràng buộc trước–sau không?
4. **Chọn biểu diễn mới.** Bảng băm, dãy sắp xếp, tổng tiền tố, đồ thị, v.v.
5. **Chứng minh điều gì được bảo toàn và điều gì bị mất.** Nếu cần, giữ thêm chỉ số hoặc ánh xạ về dữ liệu gốc.
6. **So sánh tổng chi phí và kiểm thử trường hợp biên.** Bao gồm khởi tạo, cập nhật, bộ nhớ, xử lý trùng lặp và lỗi dữ liệu.

Một phép biến đổi **đơn giản về hình thức** chưa chắc hiệu quả. Ví dụ, sắp xếp \(n\) phần tử để tìm **một** giá trị có thể tốn hơn quét một lần; nhưng nếu thực hiện hàng nghìn lượt tìm, chi phí sắp xếp có thể được phân bổ trên nhiều lần sử dụng.

## 5. Ví dụ 1 — Từ danh sách sách sang bảng ánh xạ

### 5.1. Biểu diễn ban đầu: danh sách bản ghi

Giả sử mỗi sách có một mã duy nhất:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Sach:
    ma: str
    ten: str
    so_ban_con: int


danh_muc = [
    Sach("000127", "Tư duy tính toán", 3),
    Sach("000128", "Thuật toán căn bản", 2),
    Sach("000129", "Cơ sở dữ liệu", 0),
]


def tim_tuyen_tinh(sach_list: list[Sach], ma: str) -> Sach | None:
    for sach in sach_list:
        if sach.ma == ma:
            return sach
    return None


assert tim_tuyen_tinh(danh_muc, "000128") == danh_muc[1]
assert tim_tuyen_tinh(danh_muc, "999999") is None
```

Nếu danh sách có \(n\) phần tử, tìm tuyến tính cần \(O(n)\) phép so sánh ở trường hợp xấu nhất. Với \(q\) yêu cầu tra cứu độc lập, chi phí có thể tới \(O(qn)\).

### 5.2. Biểu diễn mới: `mã → bản ghi`

Ta biến danh sách thành từ điển:

```python
def tao_chi_muc(sach_list: list[Sach]) -> dict[str, Sach]:
    chi_muc: dict[str, Sach] = {}

    for sach in sach_list:
        if sach.ma in chi_muc:
            raise ValueError(f"Mã sách trùng: {sach.ma}")
        chi_muc[sach.ma] = sach

    return chi_muc


chi_muc = tao_chi_muc(danh_muc)
assert chi_muc.get("000128") == danh_muc[1]
assert chi_muc.get("999999") is None
assert chi_muc["000127"].ma == "000127"
```

**Tại sao tốt hơn cho nhiều truy vấn?** Một từ điển dựa trên bảng băm thường hỗ trợ tra khóa với thời gian **\(O(1)\) kỳ vọng hoặc trung bình theo các giả định của cấu trúc băm**. Không nên khẳng định \(O(1)\) là giới hạn trường hợp xấu nhất trong mọi tình huống.

| Phương án | Chuẩn bị | Tra cứu chính xác | Bộ nhớ phụ trợ |
| --- | --- | --- | --- |
| Quét danh sách | Không cần chỉ mục riêng | \(O(n)\) trường hợp xấu nhất | \(O(1)\) cho một lần quét. |
| Tạo bảng băm | \(O(n)\) kỳ vọng | \(O(1)\) kỳ vọng | \(O(n)\) cho chỉ mục. |

Với \(q\) truy vấn, cách quét có chi phí \(O(qn)\) trong trường hợp xấu nhất; cách lập chỉ mục có tổng chi phí **kỳ vọng** \(O(n+q)\), chưa tính việc xây lại hoặc đồng bộ chỉ mục khi danh mục thay đổi.

### 5.3. Bất biến của chỉ mục

Để phép biến đổi đúng, ta cần duy trì:

\[
\forall s\in\text{danh mục}:\ \text{chỉ\_mục}[s.ma]=s.
\]

Nếu mã là duy nhất, truy vấn theo mã trên hai biểu diễn phải cho **cùng bản ghi**, hoặc đều không tìm thấy.

Nếu dữ liệu gốc có **mã trùng**, gán lần lượt vào từ điển có thể làm bản ghi sau **ghi đè** bản ghi trước. Hàm xây chỉ mục ở trên chủ động báo lỗi để không âm thầm thay đổi ngữ nghĩa. Nếu nghiệp vụ cho phép nhiều sách cùng một khóa, có thể dùng `mã → danh sách bản ghi` thay vì `mã → một bản ghi`.

**Mã định danh là chuỗi:** `"000127"` không nên tự đổi thành số nguyên 127 nếu số 0 đầu có ý nghĩa nhận diện. Chuẩn hóa sai khóa có thể tạo va chạm, khiến việc tra cứu nhanh nhưng trả kết quả **sai**.

### 5.4. Chi phí duy trì biểu diễn mới

Khi thêm, xóa hoặc sửa mã sách, chỉ mục phải được cập nhật đồng bộ với dữ liệu có thẩm quyền. Nếu thay mã ở danh sách mà quên cập nhật chỉ mục, truy vấn theo mã cũ có thể trả kết quả lỗi thời.

Trong một ứng dụng đa người dùng, việc cập nhật hai bản dữ liệu không nhất quán còn có thể gây tình trạng **một người thấy dữ liệu mới, người khác thấy dữ liệu cũ**. Tùy kiến trúc, cần giao dịch, khóa, số phiên bản, sự kiện cập nhật hoặc chính sách nhất quán rõ ràng.

## 6. Ví dụ 2 — Sắp xếp làm lộ thứ tự và cho phép hai con trỏ

**Sắp xếp** không chỉ giúp hiển thị đẹp hơn. Khi dữ liệu có thứ tự, ta có thể **loại bỏ nhiều trường hợp mà không cần kiểm tra trực tiếp**.

### 6.1. Bài toán tìm hai số có tổng bằng mục tiêu

Đầu vào: một dãy số nguyên `a` và một số nguyên `target`. Cần tìm **hai vị trí khác nhau** \(i\ne j\) sao cho:

\[
a_i+a_j=\text{target}.
\]

Một cách giải đơn giản là kiểm tra mọi cặp vị trí, tốn \(O(n^2)\) phép thử trong trường hợp xấu nhất.

Sau khi **sắp xếp các cặp (giá trị, chỉ số gốc)**, ta có thể dùng hai con trỏ:

```python
def tim_cap_hai_con_tro(
    a: list[int], target: int
) -> tuple[int, int] | None:
    da_sap = sorted((gia_tri, i) for i, gia_tri in enumerate(a))
    left, right = 0, len(da_sap) - 1

    while left < right:
        tong = da_sap[left][0] + da_sap[right][0]

        if tong == target:
            return da_sap[left][1], da_sap[right][1]
        if tong < target:
            left += 1
        else:
            right -= 1

    return None


a = [8, 3, 5, 1, 5]
cap = tim_cap_hai_con_tro(a, 10)
assert cap is not None
assert cap[0] != cap[1]
assert a[cap[0]] + a[cap[1]] == 10
assert tim_cap_hai_con_tro([1, 2, 3], 100) is None
```

### 6.2. Vì sao di chuyển con trỏ là đúng?

Gọi \(x\) là giá trị nhỏ nhất còn xét (bên trái), \(y\) là giá trị lớn nhất còn xét (bên phải).

- Nếu \(x+y<target\), ghép \(x\) với **bất kỳ giá trị nào không lớn hơn \(y\)** cũng không đủ tổng. Vì vậy không có đáp án hợp lệ dùng vị trí bên trái hiện tại; ta được quyền tăng `left`.
- Nếu \(x+y>target\), ghép \(y\) với **bất kỳ giá trị nào không nhỏ hơn \(x\)** cũng vượt tổng. Vì vậy không có đáp án hợp lệ dùng vị trí bên phải hiện tại; ta được quyền giảm `right`.
- Nếu tổng bằng mục tiêu, hai con trỏ khác nhau chỉ ra một cặp hợp lệ.

Lập luận dựa trên **thứ tự không giảm**. Nếu bỏ bước sắp xếp, quyết định loại bỏ một đầu có thể sai.

### 6.3. Chi phí và thông tin cần giữ

Sắp xếp tốn \(O(n\log n)\) thời gian cho cách hiện thực so sánh phổ biến; vòng hai con trỏ tốn \(O(n)\). Vì cần giữ cặp *(giá trị, chỉ số gốc)*, phiên bản minh họa dùng \(O(n)\) bộ nhớ phụ trợ.

Nếu chỉ sắp xếp giá trị mà bỏ các chỉ số cũ, ta vẫn tìm được **hai giá trị**, nhưng có thể không trả lại được chính xác vị trí gốc theo đặc tả. Giữ chỉ số là cách **bảo toàn thông tin cần để giải thích kết quả**.

### 6.4. Cùng bài toán, có thể có biểu diễn tốt hơn

Nếu chỉ cần một cặp hai số có tổng mục tiêu, **bảng băm** có thể giúp giải với \(O(n)\) thời gian kỳ vọng mà không cần sắp xếp:

```python
def tim_cap_bang_bam(
    a: list[int], target: int
) -> tuple[int, int] | None:
    da_gap: dict[int, int] = {}

    for j, gia_tri in enumerate(a):
        can = target - gia_tri
        if can in da_gap:
            return da_gap[can], j
        da_gap.setdefault(gia_tri, j)

    return None


cap = tim_cap_bang_bam([5, 5], 10)
assert cap == (0, 1)
```

So sánh các cách:

| Phương án | Thời gian | Bộ nhớ phụ trợ | Điểm đáng chú ý |
| --- | --- | --- | --- |
| Duyệt mọi cặp | \(O(n^2)\) | \(O(1)\) | Đơn giản, không cần cấu trúc phụ. |
| Sắp xếp + hai con trỏ | \(O(n\log n)\) | \(O(n)\) trong ví dụ có giữ chỉ số | Dựa trên thứ tự; có ích cho nhiều truy vấn liên quan thứ tự. |
| Bảng băm | \(O(n)\) kỳ vọng | \(O(n)\) | Tìm phần bù `target - value`; không cần sắp xếp. |

Không có biểu diễn tốt nhất cho mọi yêu cầu. Nếu bài toán còn yêu cầu **liệt kê các cặp theo thứ tự** hoặc hỗ trợ nhiều truy vấn trên dữ liệu đã sắp, cách sắp xếp có thể mang lại lợi ích khác; nếu chỉ cần tìm một cặp, bảng băm thường thuận tiện.

## 7. Ví dụ 3 — Từ tổng từng đoạn sang tổng tiền tố

Xét dãy \(a=[a_0,a_1,\ldots,a_{n-1}]\). Ta phải trả lời nhiều truy vấn:

> “Tổng các phần tử từ chỉ số \(l\) đến trước chỉ số \(r\) bằng bao nhiêu?”

Tức tính:

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r-1}a_i,
\qquad 0\le l\le r\le n.
\]

Nếu mỗi truy vấn đều duyệt các phần tử trong đoạn, có thể mất \(O(n)\) thời gian mỗi lần. Ta có thể **thay đổi biểu diễn thành các tổng tích lũy**.

### 7.1. Tạo mảng tổng tiền tố

Định nghĩa \(P\) có \(n+1\) phần tử:

\[
P_0=0,\qquad
P_{i+1}=P_i+a_i.
\]

Do đó:

\[
P_k=\sum_{i=0}^{k-1}a_i.
\]

Ví dụ với \(a=[3,-2,5,1]\):

| Chỉ số \(k\) | \(P_k\) | Ý nghĩa |
| ---: | ---: | --- |
| 0 | 0 | Tổng của đoạn rỗng. |
| 1 | 3 | Tổng `[3]`. |
| 2 | 1 | Tổng `[3, -2]`. |
| 3 | 6 | Tổng `[3, -2, 5]`. |
| 4 | 7 | Tổng `[3, -2, 5, 1]`. |

### 7.2. Biến truy vấn tổng thành phép trừ

Ta có:

\[
P_r=\sum_{i=0}^{r-1}a_i,\qquad
P_l=\sum_{i=0}^{l-1}a_i.
\]

Lấy hiệu:

\[
\boxed{\operatorname{sum}(l,r)=P_r-P_l.}
\]

Các phần tử đứng trước \(l\) xuất hiện trong **cả hai** tổng nên triệt tiêu. Phép biến đổi này đúng cả khi dãy có số âm; không cần giả định các phần tử không âm.

```python
def tao_tong_tien_to(a: list[int]) -> list[int]:
    p = [0]
    for x in a:
        p.append(p[-1] + x)
    return p


def tong_doan(p: list[int], l: int, r: int) -> int:
    if not (0 <= l <= r < len(p)):
        raise IndexError("Khoảng [l, r) không hợp lệ")
    return p[r] - p[l]


a = [3, -2, 5, 1]
p = tao_tong_tien_to(a)
assert p == [0, 3, 1, 6, 7]
assert tong_doan(p, 1, 3) == 3   # -2 + 5
assert tong_doan(p, 0, 4) == 7
assert tong_doan(p, 2, 2) == 0   # Đoạn rỗng
```

### 7.3. Lợi ích và giới hạn

| Phương án | Chuẩn bị | Một truy vấn tổng đoạn | Bộ nhớ phụ trợ |
| --- | --- | --- | --- |
| Cộng trực tiếp đoạn | Không | \(O(r-l)\), tối đa \(O(n)\) | \(O(1)\) |
| Tổng tiền tố | \(O(n)\) | \(O(1)\) | \(O(n)\) |

Với \(q\) truy vấn trên **dữ liệu không đổi**, tổng tiền tố có chi phí \(O(n+q)\), so với tối đa \(O(qn)\) nếu tính từng đoạn từ đầu.

**Nhưng nếu một phần tử \(a_i\) thay đổi**, mọi tổng tiền tố phía sau nó có thể phải sửa. Một cập nhật đơn lẻ có thể tốn \(O(n)\) với cách lưu mảng đơn giản. Nếu có cả **nhiều cập nhật lẫn nhiều truy vấn**, hãy cân nhắc cây Fenwick hoặc cây đoạn (*segment tree*), thường có thể hỗ trợ các thao tác phù hợp trong \(O(\log n)\).

Việc đổi biểu diễn có nghĩa là **đổi chi phí giữa các loại thao tác**, không phải làm mọi thao tác nhanh hơn.

### 7.4. Khi dùng số thực hoặc số nguyên giới hạn

Tổng tiền tố với số thực dấu phẩy động có thể xuất hiện **sai số làm tròn**, đặc biệt khi lấy hiệu hai tổng lớn gần bằng nhau. Với số nguyên độ rộng cố định, tổng có thể **tràn số** nếu vượt miền biểu diễn.

Do đó công thức đúng về mặt toán học vẫn cần chọn kiểu dữ liệu và mức chính xác đáp ứng đặc tả. Với tiền tệ, nhiều hệ thống ưu tiên đơn vị nguyên nhỏ nhất hoặc kiểu số thập phân có quy tắc làm tròn rõ ràng.

## 8. Ví dụ 4 — Mảng hiệu làm đơn giản hóa cập nhật theo đoạn

Bây giờ đảo chiều bài toán: thay vì truy vấn tổng của nhiều đoạn, ta có nhiều thao tác:

> “Cộng \(\Delta\) vào tất cả phần tử trong đoạn \([l,r)\).”

Nếu sửa từng phần tử cho mỗi yêu cầu, một thao tác có thể tốn \(O(n)\). Nhưng nếu **chỉ cần kết quả cuối cùng sau khi nhận tất cả yêu cầu**, ta có thể ghi nhận sự thay đổi ở **hai biên**.

### 8.1. Biểu diễn bằng sai phân

Định nghĩa mảng hiệu \(D\) sao cho:

\[
D_0=a_0,\qquad D_i=a_i-a_{i-1}\quad(i\ge1).
\]

Khi cộng \(\Delta\) cho đoạn \([l,r)\), các thay đổi bên trong đoạn **triệt tiêu** trong hiệu hai phần tử kề. Chỉ cần:

\[
D_l\mathrel{+}=\Delta,\qquad
D_r\mathrel{-}=\Delta
\]

nếu dùng mảng hiệu có ô canh ở chỉ số \(n\) cho biên cuối.

Sau tất cả các cập nhật, **tính tổng tích lũy của \(D\)** để dựng lại giá trị từng vị trí.

### 8.2. Cài đặt Python cho các cập nhật hàng loạt

Ví dụ bắt đầu từ mảng toàn số 0:

```python
def cap_nhat_doan_hang_loat(
    n: int, thao_tac: list[tuple[int, int, int]]
) -> list[int]:
    if n < 0:
        raise ValueError("n phải không âm")

    d = [0] * (n + 1)
    for l, r, delta in thao_tac:
        if not (0 <= l <= r <= n):
            raise IndexError("Đoạn [l, r) không hợp lệ")
        d[l] += delta
        d[r] -= delta

    ket_qua: list[int] = []
    dang_co = 0
    for i in range(n):
        dang_co += d[i]
        ket_qua.append(dang_co)
    return ket_qua


assert cap_nhat_doan_hang_loat(
    5,
    [(1, 4, 3), (2, 5, 2)],
) == [0, 3, 5, 5, 2]
```

Hai cập nhật tương ứng:

```text
Ban đầu:         [0, 0, 0, 0, 0]
Cộng 3 vào [1,4):[0, 3, 3, 3, 0]
Cộng 2 vào [2,5):[0, 3, 5, 5, 2]
```

Với \(m\) thao tác, tổng chi phí là \(O(m+n)\): mỗi thao tác chỉ sửa hai biên, cuối cùng quét một lần để tính kết quả.

**Điều kiện áp dụng:** cách làm này đặc biệt hữu ích khi có thể **gom toàn bộ cập nhật trước khi cần đọc kết quả**. Nếu sau *mỗi* cập nhật phải hỏi ngay giá trị tại một vị trí hoặc tổng một đoạn, cần cấu trúc khác hoặc chiến lược phối hợp cập nhật/truy vấn phù hợp.

## 9. Ví dụ 5 — Nén tọa độ: dùng thứ tự thay vì độ lớn tuyệt đối

Giả sử cần đánh dấu sự kiện tại các mã số nguyên:

```text
1_000_000_000, -5, 42, 1_000_000_000
```

Nếu tạo mảng trực tiếp theo giá trị mã lớn nhất, cấu trúc sẽ quá lớn hoặc không thể đánh chỉ số âm theo cách mong muốn. Nhưng nếu bài toán chỉ cần **so sánh bằng nhau hoặc thứ tự lớn–nhỏ**, có thể thay mỗi giá trị bằng **thứ hạng** trong tập các giá trị khác nhau.

### 9.1. Thuật toán nén tọa độ

1. Lấy các giá trị xuất hiện.
2. Loại bỏ trùng.
3. Sắp xếp tăng dần.
4. Gán thứ hạng \(0,1,\ldots,k-1\).
5. Thay mỗi giá trị bằng thứ hạng và lưu ánh xạ ngược nếu cần.

```python
def nen_toa_do(
    gia_tri: list[int],
) -> tuple[list[int], list[int]]:
    cac_gia_tri_khac_nhau = sorted(set(gia_tri))
    thu_hang = {
        x: i for i, x in enumerate(cac_gia_tri_khac_nhau)
    }
    da_nen = [thu_hang[x] for x in gia_tri]
    return da_nen, cac_gia_tri_khac_nhau


du_lieu = [1_000_000_000, -5, 42, 1_000_000_000]
da_nen, bang_giai_ma = nen_toa_do(du_lieu)
assert da_nen == [2, 0, 1, 2]
assert bang_giai_ma == [-5, 42, 1_000_000_000]
assert [bang_giai_ma[i] for i in da_nen] == du_lieu
```

### 9.2. Phép biến đổi giữ gì, mất gì?

Với các giá trị \(x,y\) cùng thuộc tập đã nén:

\[
x=y\iff rank(x)=rank(y)
\]

và:

\[
x<y\iff rank(x)<rank(y).
\]

Vì vậy, **tính bằng nhau và thứ tự** được bảo toàn.

Nhưng **khoảng cách số học không được bảo toàn**. Ví dụ:

\[
42-(-5)=47,\qquad rank(42)-rank(-5)=1.
\]

Không thể lấy hiệu thứ hạng để suy ra khoảng cách gốc. Nếu bài toán cần **số ngày chênh lệch**, **khoảng cách tọa độ**, **giá trị tiền tệ** hoặc độ rộng một khoảng, phải giữ giá trị gốc hoặc thông tin bổ sung.

### 9.3. Chi phí và dữ liệu thay đổi

Với \(n\) giá trị đầu vào, cách làm trên thường có chi phí \(O(n\log n)\) do sắp xếp và dùng \(O(n)\) bộ nhớ. Sau khi nén, có thể sử dụng mảng kích thước bằng **số lượng giá trị khác nhau**, thay vì theo giá trị lớn nhất.

Nếu giá trị mới được thêm vào giữa hai giá trị cũ, các thứ hạng phía sau **có thể đổi**. Nén tọa độ thuận tiện nhất khi biết trước tập tọa độ; trong ứng dụng động, cần thiết kế cách cập nhật ánh xạ hoặc dùng cấu trúc hỗ trợ khóa có thứ tự.

## 10. Ví dụ 6 — Chuẩn hóa khoảng thành dạng nửa mở

Một lỗi phổ biến khi xử lý lịch đặt phòng hoặc phạm vi chỉ số là không thống nhất **điểm kết thúc có thuộc khoảng hay không**.

Hai quy ước:

- `[l, r]`: gồm cả `l` và `r`.
- `[l, r)`: gồm `l` nhưng **không gồm `r`.

Với chỉ số nguyên rời rạc, đoạn đóng `[l, r]` có thể chuyển thành đoạn nửa mở:

\[
[l,r]\longleftrightarrow[l,r+1).
\]

Phép chuyển này chỉ an toàn khi \(r+1\) vẫn thuộc miền biểu diễn hợp lệ và đơn vị là các **bước nguyên rời rạc**. Không được tự áp công thức `r+1` cho thời điểm liên tục hoặc cho số nguyên có thể tràn.

### 10.1. Vì sao khoảng nửa mở thường dễ làm việc?

- Độ dài đoạn chỉ số là \(r-l\).
- Đoạn rỗng có `l == r`.
- Hai đoạn liên tiếp `[0, 3)` và `[3, 7)` **không chồng lấn**, dù chung một mốc 3.
- Có thể biểu diễn toàn bộ mảng độ dài \(n\) bằng `[0, n)`.

Quy tắc này xuất hiện trong phép cắt mảng Python, chỉ số truy vấn tổng tiền tố và nhiều API thao tác theo đoạn.

### 10.2. Ví dụ lịch sử dụng phòng

Giả sử mỗi buổi được biểu diễn bằng khoảng **bắt đầu có tính, kết thúc không tính**:

```text
Buổi A: [09:00, 10:00)
Buổi B: [10:00, 11:00)
```

Hai buổi không xung đột vì A kết thúc đúng lúc B bắt đầu. Với hai khoảng nửa mở \([a,b)\), \([c,d)\) **không rỗng**, chúng giao nhau khi và chỉ khi:

\[
\boxed{\max(a,c)<\min(b,d).}
\]

Trong hệ thống lịch thật, phải quy định múi giờ, độ chính xác thời gian và ý nghĩa của giờ kết thúc; không phải mọi nghiệp vụ đều xem hai sự kiện chung một mốc là không xung đột.

## 11. Ví dụ 7 — Biến quan hệ phụ thuộc thành đồ thị

Một chương trình đào tạo quy định:

- Phải học “Logic” trước “Thuật toán”.
- Phải học “Cấu trúc dữ liệu” trước “Thuật toán”.
- “Cấu trúc dữ liệu” và “Logic” không cần có thứ tự tương đối.

Từ những câu tự nhiên, ta có thể tạo **đồ thị có hướng**:

- **Đỉnh:** mỗi môn học.
- **Cạnh \(u\to v\):** phải hoàn thành \(u\) trước khi bắt đầu \(v\).

```mermaid
flowchart LR
    L["Logic"] --> A["Thuật toán"]
    D["Cấu trúc dữ liệu"] --> A
```

Một khi biểu diễn dưới dạng đồ thị, bài toán “tìm thứ tự học hợp lệ” trở thành **sắp xếp topo** (*topological sorting*).

### 11.1. Sắp xếp topo bằng bậc vào

**Bậc vào** (*in-degree*) của một đỉnh là số cạnh hướng vào nó. Môn có bậc vào bằng 0 hiện không còn môn tiên quyết chưa xử lý.

```python
from collections import deque


def sap_xep_phu_thuoc(
    mon_hoc: list[str],
    dieu_kien: list[tuple[str, str]],
) -> list[str]:
    # (truoc, sau) nghĩa là truoc phải hoàn tất trước sau.
    if len(set(mon_hoc)) != len(mon_hoc):
        raise ValueError("Tên môn học phải duy nhất")

    ke = {mon: [] for mon in mon_hoc}
    bac_vao = {mon: 0 for mon in mon_hoc}

    for truoc, sau in dieu_kien:
        if truoc not in ke or sau not in ke:
            raise ValueError("Cạnh chứa môn không tồn tại")
        ke[truoc].append(sau)
        bac_vao[sau] += 1

    cho = deque(mon for mon in mon_hoc if bac_vao[mon] == 0)
    ket_qua = []

    while cho:
        mon = cho.popleft()
        ket_qua.append(mon)

        for mon_sau in ke[mon]:
            bac_vao[mon_sau] -= 1
            if bac_vao[mon_sau] == 0:
                cho.append(mon_sau)

    if len(ket_qua) != len(mon_hoc):
        raise ValueError("Các điều kiện tạo thành chu trình")
    return ket_qua


mon_hoc = ["Logic", "Cấu trúc dữ liệu", "Thuật toán"]
dieu_kien = [
    ("Logic", "Thuật toán"),
    ("Cấu trúc dữ liệu", "Thuật toán"),
]
assert sap_xep_phu_thuoc(mon_hoc, dieu_kien) == [
    "Logic", "Cấu trúc dữ liệu", "Thuật toán"
]
```

### 11.2. Bất biến và điều kiện bất khả thi

Khi lấy một đỉnh bậc vào 0 ra xử lý, không còn cạnh tiên quyết **từ những đỉnh chưa xử lý** hướng vào nó. Vì vậy đưa nó vào thứ tự kết quả không vi phạm quan hệ trước–sau.

Nếu còn đỉnh chưa xử lý nhưng **không còn đỉnh bậc vào 0**, trong đồ thị hữu hạn phần còn lại phải chứa chu trình. Ví dụ:

```text
Logic → Thuật toán → Logic
```

Không thể có thứ tự tuyến tính thỏa cả hai điều kiện trước–sau này. Mô hình đồ thị giúp phát hiện **mâu thuẫn của yêu cầu**, thay vì chỉ thử hoán vị từng môn.

Với biểu diễn danh sách kề, thuật toán có chi phí \(O(V+E)\) thời gian và \(O(V+E)\) bộ nhớ, với \(V\) là số môn, \(E\) là số quan hệ tiên quyết.

### 11.3. Chọn cách biểu diễn đồ thị đúng loại truy vấn

| Biểu diễn | Bộ nhớ thường dùng | Kiểm tra một cạnh | Duyệt hàng xóm |
| --- | --- | --- | --- |
| **Danh sách kề** | \(O(V+E)\) | Có thể cần tìm trong danh sách hàng xóm. | Hiệu quả trên đồ thị thưa. |
| **Ma trận kề** | \(O(V^2)\) | \(O(1)\) với truy cập chỉ số trực tiếp. | Thường xét \(O(V)\) vị trí cho mỗi đỉnh. |
| **Tập kề** | \(O(V+E)\) về số phần tử | Tra cạnh \(O(1)\) kỳ vọng với bảng băm. | Duyệt các láng giềng hiện có. |

Việc chuyển quan hệ thành đồ thị chỉ đúng khi **định hướng cạnh, tính trùng, đối tượng và ý nghĩa quan hệ** được đặc tả. Ví dụ, quan hệ “theo dõi” có hướng; quan hệ “là bạn của nhau” có thể được mô hình bằng cạnh vô hướng; quan hệ “có thể truy cập” cần thêm quy tắc về quyền và trạng thái.

## 12. Ví dụ 8 — Bitmask cho tập quyền có kích thước nhỏ

Nếu một hệ thống có \(k\) thuộc tính nhị phân độc lập, mỗi thuộc tính có thể tương ứng một **vị trí bit**. Tập quyền `{đọc, ghi, xóa}` có thể mã hóa bằng ba bit:

```text
Quyền đọc: 001
Quyền ghi: 010
Quyền xóa: 100
Đọc + ghi: 011
Tất cả:    111
```

### 12.1. Cài đặt thao tác bit

```python
DOC = 1 << 0
GHI = 1 << 1
XOA = 1 << 2

quyen = DOC | GHI

assert (quyen & DOC) != 0
assert (quyen & GHI) != 0
assert (quyen & XOA) == 0

# Thêm quyền xóa:
quyen |= XOA
assert quyen == 0b111

# Thu hồi quyền ghi:
quyen &= ~GHI
assert quyen == 0b101
```

Một tập \(k\) quyền độc lập có \(2^k\) tổ hợp. Mặt nạ bit làm gọn biểu diễn và giúp kết hợp, kiểm tra các cờ bằng phép toán bit.

**Giới hạn:** nếu hệ thống có quyền phụ thuộc ngữ cảnh (“chỉ được sửa tài liệu do chính mình tạo”, “không sửa khi đã khóa”), mặt nạ bit **không tự diễn tả đủ**. Cần kiểm tra thêm danh tính, đối tượng, trạng thái và chính sách nghiệp vụ ở thành phần có thẩm quyền. Không nên coi việc mã hóa quyền thành số là bằng chứng hệ thống đã an toàn.

## 13. Biến đổi biểu diễn không nhất thiết bảo toàn mọi thông tin

Một phép biến đổi có thể là:

- **Khả nghịch** theo đặc tả: có cách tái tạo dữ liệu gốc đầy đủ từ biểu diễn mới.
- **Không khả nghịch nhưng đủ cho truy vấn:** bỏ thông tin không cần thiết đối với những câu hỏi đã định.
- **Làm mất thông tin quan trọng:** không còn thể trả lời chính xác yêu cầu gốc.

Ví dụ:

| Phép biến đổi | Thông tin giữ được | Điều có thể mất |
| --- | --- | --- |
| Sắp xếp danh sách số | Đa tập phần tử và quan hệ giá trị. | Thứ tự vị trí gốc, nếu không giữ chỉ số. |
| Danh sách → tập hợp | Tư cách thành viên, các giá trị phân biệt. | Số lần xuất hiện và thứ tự. |
| Danh sách → bảng băm một bản ghi mỗi khóa | Tra cứu theo khóa nếu khóa duy nhất. | Các bản ghi trùng khóa nếu bị ghi đè. |
| Dãy → tổng tiền tố | Có thể khôi phục \(a_i=P_{i+1}-P_i\) trong số học chính xác. | Không mất giá trị, nhưng có thể có sai số/tràn trong hiện thực. |
| Giá trị → thứ hạng | Quan hệ bằng nhau, thứ tự. | Khoảng cách và độ lớn tuyệt đối nếu bỏ bảng giá trị gốc. |
| Chuỗi → chữ thường/chuẩn hóa | Thuận tiện cho một số cách đối chiếu văn bản. | Khác biệt chữ hoa/thường hoặc một số phân biệt khác theo quy tắc chuẩn hóa. |

### 13.1. Chuẩn hóa không đồng nghĩa xóa tùy ý thông tin

Giả sử hai mã người dùng `"AbC"` và `"abc"`. Nếu hệ thống định nghĩa mã **không phân biệt chữ hoa/thường**, việc chuẩn hóa có thể đúng. Nhưng nếu mã là **định danh có phân biệt chữ hoa/thường**, gộp hai mã sẽ làm mất khả năng phân biệt người dùng.

Với tiếng Việt và Unicode, những chuỗi hiển thị giống nhau có thể khác biểu diễn mã Unicode. Chuẩn hóa như NFC có thể giúp thống nhất những biểu diễn **tương đương chuẩn**. Tuy nhiên, chuyển hết về chữ thường, bỏ dấu, xóa khoảng trắng hoặc chuyển mã định danh thành số **không phải lúc nào cũng bảo toàn ý nghĩa**.

Ví dụ, `"Hoa"` và `"Hòa"` không phải hai tên giống nhau theo mọi nghiệp vụ. Bỏ dấu có thể phục vụ tìm kiếm gần đúng, nhưng không nên mặc nhiên dùng làm **khóa định danh duy nhất**.

Một thiết kế thường hữu ích:

1. Giữ **giá trị gốc có thẩm quyền**.
2. Tạo thêm **khóa tìm kiếm chuẩn hóa** theo quy tắc đã định.
3. Xác định cách xử lý va chạm khi nhiều giá trị gốc cùng khóa tìm kiếm.
4. Trả kết quả dựa trên hợp đồng “tìm chính xác”, “không phân biệt hoa thường” hay “gần đúng”, không trộn lẫn các kiểu tìm.

### 13.2. Số thực và tiền tệ

Biến một giá tiền thành số dấu phẩy động có thể gây sai khác do biểu diễn nhị phân của phần thập phân. Nếu cần cộng trừ tiền chính xác theo đơn vị nhỏ nhất, có thể dùng **số nguyên biểu diễn số đồng/xu** hoặc kiểu thập phân phù hợp với chính sách làm tròn.

Ví dụ, chuyển `12.50` đơn vị tiền thành `1250` đơn vị nhỏ nhất là một phép biến đổi biểu diễn hữu ích **khi quy tắc quy đổi và độ chính xác đã rõ**. Không phải mọi số tiền hoặc mọi loại ngoại tệ đều có cùng số chữ số thập phân mặc định; chính sách quy đổi phải xuất phát từ yêu cầu.

## 14. Chi phí xây biểu diễn, truy vấn và cập nhật

Chọn biểu diễn chỉ theo độ phức tạp của **một truy vấn** là một sai lầm phổ biến. Ta cần xét toàn bộ vòng đời dữ liệu.

Một mô hình chi phí đơn giản:

\[
C_{\text{tổng}} =
C_{\text{chuẩn bị}}+
q\,C_{\text{truy vấn}}+
u\,C_{\text{cập nhật}}+
C_{\text{duy trì/phục hồi}},
\]

trong đó \(q\) là số lần truy vấn, \(u\) là số cập nhật. Đây là cách nhìn **định tính**: các đại lượng có thể khác nhau theo tải, phân bố dữ liệu và chi phí phần cứng; không phải mọi phép cộng có cùng đơn vị nếu chưa quy về thước đo chung.

### 14.1. Ví dụ minh họa chi phí

Giả sử có \(n\) bản ghi và \(q\) lượt tìm theo mã:

- Quét tuyến tính: trường hợp xấu nhất khoảng \(q\cdot n\) lần so sánh khóa.
- Lập bảng băm: tạo bảng dự kiến \(O(n)\), mỗi lượt tìm dự kiến \(O(1)\), tổng dự kiến \(O(n+q)\).
- Sắp xếp một lần và tìm nhị phân: khoảng \(O(n\log n+q\log n)\), với dữ liệu đã sắp và truy cập phần tử giữa hiệu quả.

Nhưng nếu mỗi lượt thêm bản ghi phải xây lại toàn bộ bảng hoặc mảng, ta có thể mất lợi ích. Một bảng băm **cập nhật tăng dần** thường có chi phí bình quân tốt cho thêm/xóa theo khóa; một mảng đã sắp có thể cần dời \(O(n)\) phần tử khi chèn.

### 14.2. Bộ nhớ và tài nguyên cũng là ràng buộc

Một chỉ mục phụ có thể tăng tốc truy vấn nhưng tốn thêm bộ nhớ hoặc dung lượng lưu trữ. Trong thiết bị có RAM ít, quét một dãy nhỏ có thể thực tế hơn tạo nhiều chỉ mục.

Ví dụ, một bảng ánh xạ chứa một triệu khóa chuỗi có chi phí lưu trữ lớn hơn chỉ **số lượng ký tự khóa** vì còn các tham chiếu, đối tượng, cấu trúc bảng băm và chi phí cấp phát. Big O cho biết bậc tăng, không cung cấp trực tiếp dung lượng tính theo byte trong môi trường thực.

### 14.3. Truy vấn động hay tĩnh?

| Tình huống | Biểu diễn nên cân nhắc |
| --- | --- |
| Dữ liệu gần như không đổi, nhiều truy vấn tổng đoạn | Tổng tiền tố. |
| Nhiều lệnh cộng đoạn, chỉ xem kết quả cuối | Mảng hiệu. |
| Vừa cập nhật điểm vừa hỏi tổng đoạn liên tục | Cây Fenwick hoặc segment tree theo đặc tả. |
| Nhiều truy vấn chính xác theo khóa | Bảng băm hoặc chỉ mục phù hợp. |
| Nhiều truy vấn theo khoảng giá trị | Cấu trúc có thứ tự hoặc chỉ mục cây phù hợp. |
| Thứ tự thay đổi thường xuyên | Cấu trúc hỗ trợ cập nhật có thứ tự, tránh sắp xếp lại toàn bộ nếu có giải pháp tốt hơn. |
| Quan hệ phụ thuộc và truy vấn đường đi | Đồ thị và thuật toán duyệt phù hợp. |

Không có cấu trúc nào tối ưu đồng thời mọi thao tác, mọi loại dữ liệu và mọi môi trường.

## 15. Liên hệ với cơ sở dữ liệu, hệ điều hành và mạng

### 15.1. Cơ sở dữ liệu: chỉ mục là một biểu diễn bổ sung

Bảng quan hệ lưu các hàng dữ liệu theo hợp đồng của hệ quản trị. Nếu truy vấn thường dùng:

```sql
SELECT title
FROM books
WHERE book_code = '000127';
```

một **chỉ mục phù hợp trên `book_code`** có thể giúp cơ sở dữ liệu tìm hàng mà không phải quét toàn bộ bảng, tùy kế hoạch thực thi, số lượng hàng, phân bố khóa và loại chỉ mục.

```sql
CREATE INDEX idx_books_code ON books(book_code);
```

Đây là ví dụ cú pháp SQL phổ biến; việc tạo chỉ mục thật phải cân nhắc loại hệ quản trị, khóa trùng và quy tắc triển khai. **Chỉ mục tăng tốc một số truy vấn nhưng làm phát sinh chi phí lưu trữ và duy trì khi dữ liệu thay đổi**.

Nếu `book_code` phải duy nhất, nên thể hiện ràng buộc duy nhất tại nơi lưu trữ có thẩm quyền; chỉ tạo một chỉ mục tra cứu thông thường không nhất thiết bảo đảm tính duy nhất.

Đối với câu hỏi “đã mượn bao nhiêu sách trong 30 ngày gần nhất?”, biểu diễn bổ sung có thể là chỉ mục theo thời gian, dữ liệu tổng hợp hoặc bảng kết quả đã tính trước. Nhưng kết quả tổng hợp phải được cập nhật đúng khi có giao dịch mới, hủy hoặc sửa lịch sử.

### 15.2. Hệ điều hành: cấu trúc dữ liệu quyết định thao tác điều phối

Một bộ lập lịch có thể tổ chức công việc chờ xử lý bằng:

- **Hàng đợi FIFO** nếu muốn lấy công việc theo thứ tự tới trước.
- **Hàng đợi ưu tiên/heap** nếu cần chọn công việc có mức ưu tiên phù hợp.
- **Tập hoặc bảng ánh xạ** nếu thường xuyên cần tra một công việc theo định danh.

Cùng một tập công việc nhưng các biểu diễn dẫn tới **chi phí chọn công việc tiếp theo** và **chính sách xử lý** khác nhau. Việc đổi hàng đợi thành heap không chỉ là thay cấu trúc lưu trữ: nếu yêu cầu nghiệp vụ quy định FIFO tuyệt đối, thao tác theo ưu tiên có thể **thay đổi ngữ nghĩa**.

Trong bộ nhớ, một mảng liên tiếp có thể có đặc tính truy cập bộ nhớ đệm khác với danh sách nút cấp phát rời rạc. Do đó khi đo hiệu năng thật, cần xét cả **tính cục bộ bộ nhớ**, cấp phát và chi phí truy cập, không chỉ Big O.

### 15.3. Mạng: biểu diễn để truyền tải và xử lý

Một thông điệp có thể được biểu diễn dưới dạng văn bản JSON, cấu trúc nhị phân hoặc định dạng có từ điển mã. Chúng khác nhau ở:

- Dung lượng cần truyền.
- Chi phí mã hóa/giải mã.
- Khả năng đọc và gỡ lỗi.
- Khả năng tương thích phiên bản.
- Cách xử lý giá trị thiếu, thứ tự trường và kiểu dữ liệu.

Một định dạng nhỏ hơn có thể giảm băng thông nhưng tăng chi phí CPU; một dạng mã hóa gây mất thông tin có thể khiến phía nhận không phục hồi đúng bản ghi. Vì vậy cần **hợp đồng giao thức**, tính tương thích và kiểm thử đối chiếu dữ liệu sau khi giải mã.

Ví dụ, nén danh sách mã sách thành các chỉ số 0..k-1 có thể giảm kích thước nếu **hai bên đã dùng cùng bảng ánh xạ**. Nếu bảng khác phiên bản hoặc chỉ số không đồng bộ, số nhỏ truyền qua mạng có thể chỉ tới **sách sai**.

### 15.4. Hệ thống nhiều thành phần và sự nhất quán

Một dịch vụ có thể giữ chỉ mục trong bộ nhớ để tra cứu nhanh, còn cơ sở dữ liệu là nguồn dữ liệu có thẩm quyền. Khi dữ liệu gốc thay đổi, chỉ mục phải được:

- Cập nhật ngay trong cơ chế nhất quán phù hợp; hoặc
- Làm mới theo một chính sách được công bố, với mức độ trễ được chấp nhận.

Nếu không, kết quả nhanh nhưng **lỗi thời**. Trong bài toán có ràng buộc chặt như tồn kho không âm hoặc chỉ được duyệt một phiếu khi còn một bản sách, không thể dựa hoàn toàn vào bộ nhớ đệm chưa được đồng bộ để quyết định giao dịch. Điều kiện phải được kiểm tra tại nơi cập nhật dữ liệu có thẩm quyền, với cơ chế điều phối tương tranh thích hợp.

## 16. Chứng minh phép biến đổi đúng bằng các bất biến

Một phép biến đổi nên có **tuyên bố về điều được bảo toàn** và cách kiểm chứng.

| Phép biến đổi | Bất biến hoặc quan hệ bảo toàn |
| --- | --- |
| Danh sách → bảng ánh xạ theo khóa duy nhất | Mỗi khóa trong danh sách ứng với đúng một bản ghi trong bảng. |
| Sắp xếp cặp *(giá trị, chỉ số)* | Mỗi phần tử gốc xuất hiện đúng một lần với đúng chỉ số của nó. |
| Tổng tiền tố | \(P_0=0\) và \(P_{i+1}-P_i=a_i\). |
| Mảng hiệu | Tổng tích lũy của mảng hiệu bằng các giá trị sau cập nhật. |
| Nén tọa độ | \(x<y\iff rank(x)<rank(y)\) với các giá trị thuộc miền đã nén. |
| Đổi đoạn nguyên đóng sang nửa mở | \(\{l,\ldots,r\}=\{i\mid l\le i<r+1\}\), với miền rời rạc hợp lệ. |
| Quan hệ tiên quyết → đồ thị | Mỗi ràng buộc “u trước v” tương ứng một cạnh \(u\to v\). |

### 16.1. Ví dụ chứng minh tổng tiền tố bằng quy nạp

**Mệnh đề:** sau khi tính \(P\), ta có:

\[
P_k=\sum_{i=0}^{k-1}a_i
\]

với mọi \(k\) từ 0 đến \(n\).

- **Cơ sở \(k=0\):** tổng rỗng bằng 0, đúng bằng \(P_0\).
- **Giả thiết:** \(P_k\) bằng tổng \(k\) phần tử đầu.
- **Bước quy nạp:** \(P_{k+1}=P_k+a_k\) bằng tổng \(k+1\) phần tử đầu.

Do đó công thức tiền tố đúng. Lấy hiệu \(P_r-P_l\) loại bỏ chính xác những phần tử trước \(l\), chứng minh cách trả lời tổng đoạn.

### 16.2. Kiểm thử có hệ thống

Khi viết phép biến đổi, nên kiểm tra:

1. **Biên rỗng:** danh sách rỗng, đoạn rỗng, đồ thị không có đỉnh.
2. **Dữ liệu trùng:** mã trùng, hai số bằng nhau, nhiều cạnh tương tự.
3. **Giá trị đặc biệt:** số âm, số 0, mã chứa số 0 ở đầu, thời điểm biên.
4. **Trường hợp lớn:** kích thước lớn, tọa độ rất lớn, nhiều truy vấn.
5. **Biến đổi ngược hoặc kiểm tra thuộc tính:** nếu có thể, xác nhận kết quả vẫn đúng khi khôi phục.
6. **Tương đương với cách làm chậm nhưng đơn giản:** trên tập đầu vào nhỏ, so sánh phiên bản tối ưu với bản quét/vét cạn.
7. **Cập nhật:** sau khi dữ liệu gốc thay đổi, biểu diễn phụ có còn đúng không?

Ví dụ, để kiểm tra tổng tiền tố với nhiều đoạn:

```python
a = [3, -2, 5, 1]
p = tao_tong_tien_to(a)

for l in range(len(a) + 1):
    for r in range(l, len(a) + 1):
        assert tong_doan(p, l, r) == sum(a[l:r])
```

Đây là một phép kiểm tra hữu hạn trên ví dụ nhỏ, không phải chứng minh cho mọi đầu vào. Lập luận bất biến giúp tăng độ tin cậy cho **toàn bộ miền hợp lệ**; kiểm thử giúp phát hiện lỗi hiện thực và lỗi biên.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đổi danh sách sang tập hợp mà quên số lần xuất hiện. | Sai khi cần đếm hoặc giữ thứ tự. | Xác định truy vấn cần bảo toàn; dùng bảng tần suất nếu phải đếm. |
| Tạo từ điển nhưng không kiểm tra khóa trùng. | Ghi đè âm thầm, mất bản ghi. | Ràng buộc tính duy nhất hoặc lưu danh sách theo khóa. |
| Dùng tìm nhị phân với dữ liệu chưa sắp. | Loại bỏ nhầm phần chứa đáp án. | Nêu và kiểm tra tiền điều kiện có thứ tự. |
| Sắp xếp rồi quên chỉ số gốc. | Không thể trả vị trí ban đầu theo đặc tả. | Lưu cặp *(giá trị, vị trí)* hoặc ánh xạ ngược. |
| Dùng tổng tiền tố khi dữ liệu cập nhật liên tục mà không duy trì mảng. | Trả tổng lỗi thời. | Thiết kế quy tắc cập nhật hoặc chọn cấu trúc động. |
| Nén tọa độ rồi dùng hiệu thứ hạng như khoảng cách thật. | Mất ý nghĩa độ lớn tuyệt đối. | Giữ bảng giá trị gốc và chỉ dùng hạng cho thứ tự. |
| Lẫn đoạn đóng `[l,r]` và nửa mở `[l,r)`. | Sai một phần tử ở biên. | Chuẩn hóa hợp đồng đoạn ngay từ đầu. |
| Mô hình quan hệ sai hướng cạnh. | Thuật toán đồ thị trả thứ tự hoặc đường đi sai. | Kiểm tra ngữ nghĩa cạnh bằng vài ví dụ nhỏ. |
| Chuẩn hóa mã định danh bằng cách bỏ số 0 hoặc dấu. | Nhiều mã khác nhau bị nhập thành một. | Tách khóa định danh chính xác khỏi khóa tìm gần đúng. |
| Chỉ tính thời gian truy vấn, bỏ chi phí xây chỉ mục. | Chọn sai biểu diễn cho một vài yêu cầu. | Tính cả chuẩn bị, cập nhật, bộ nhớ và duy trì. |
| Chỉ mục trong cache không đồng bộ với dữ liệu thật. | Quyết định nghiệp vụ dựa trên dữ liệu cũ. | Chọn cơ chế nhất quán và nguồn sự thật rõ ràng. |
| Tin rằng thay biểu diễn luôn làm thuật toán nhanh. | Tăng bộ nhớ hoặc làm thao tác khác chậm hơn. | Đo trong đúng mẫu tải và giải thích đánh đổi. |

## 18. Bài luyện tập có hướng giải

### Bài 1 — Tư cách thành viên và số lần xuất hiện

Cho danh sách mã sách:

```text
["001", "003", "001", "007", "003", "003"]
```

Hãy chọn biểu diễn cho:

1. Truy vấn “mã `003` có xuất hiện không?”.
2. Truy vấn “mã `003` xuất hiện bao nhiêu lần?”.
3. Truy vấn “vị trí thứ hai xuất hiện mã `003` là bao nhiêu?”.

**Gợi ý:** với câu 1, tập hợp là đủ; câu 2 có thể dùng bảng tần suất `mã → số lần`; câu 3 cần giữ **vị trí**, chẳng hạn `mã → danh sách chỉ số` hoặc dữ liệu gốc. Ba câu hỏi cần **ba mức thông tin khác nhau**.

### Bài 2 — Nhiều truy vấn tổng đoạn

Dãy \(a=[2,4,-1,7,3]\). Hãy:

1. Viết mảng tổng tiền tố \(P\).
2. Tính tổng đoạn `[1,4)` bằng hiệu hai giá trị tiền tố.
3. Nêu điều gì xảy ra nếu phần tử ở chỉ số 2 được tăng thêm 10.

**Đáp án:**

\[
P=[0,2,6,5,12,15].
\]

\[
\operatorname{sum}(1,4)=P_4-P_1=12-2=10
\]

vì \(4+(-1)+7=10\). Nếu tăng \(a_2\) thêm 10, các tiền tố `P[3]`, `P[4]`, `P[5]` phải tăng thêm 10; không thể tiếp tục dùng các tổng cũ.

### Bài 3 — Nén tọa độ đúng mục đích

Cho các tọa độ `[100, 1000, 100, -20]`.

1. Tính các hạng sau nén.
2. Có thể dùng hiệu hạng để tính khoảng cách từ 100 đến 1000 không?
3. Phải giữ thông tin gì nếu muốn trả lại tọa độ gốc?

**Đáp án:** tập giá trị khác nhau tăng dần là `[-20,100,1000]`, dãy hạng `[1,2,1,0]`. Không thể dùng `2-1=1` làm khoảng cách gốc 900. Cần giữ bảng giá trị tương ứng với từng hạng.

### Bài 4 — Bài toán sắp lịch

Hai phòng họp có các cuộc hẹn:

```text
A: [08:00, 09:00)
B: [09:00, 10:00)
C: [08:30, 09:30)
```

Theo quy ước nửa mở, những cặp nào chồng lấn?

**Đáp án:** A và B **không chồng lấn**; A và C có giao `[08:30,09:00)`; B và C có giao `[09:00,09:30)`. Nếu hệ thống yêu cầu thêm thời gian dọn phòng giữa hai buổi, đó là một **ràng buộc nghiệp vụ bổ sung** cần được mô hình hóa.

### Bài 5 — Quan hệ phụ thuộc có chu trình

Cho các nhiệm vụ:

```text
Thiết kế → Lập trình
Lập trình → Kiểm thử
Kiểm thử → Thiết kế
```

Hãy biến thành đồ thị có hướng và giải thích vì sao không thể tạo thứ tự thực hiện hợp lệ.

**Gợi ý:** đồ thị có chu trình. Mỗi nhiệm vụ đều đòi một nhiệm vụ khác trong chu trình hoàn thành trước, nên không có đỉnh bậc vào 0 để bắt đầu. Sắp xếp topo thất bại **đúng vì các ràng buộc mâu thuẫn**, không phải vì thuật toán chưa đủ thông minh.

### Bài 6 — Chọn giữa chỉ mục và quét

Giả sử:

- Có 100.000 bản ghi.
- Chỉ có **một** truy vấn tra cứu rồi chương trình kết thúc.
- Việc dựng chỉ mục mới cần đọc toàn bộ 100.000 bản ghi.

Có nhất thiết phải tạo bảng băm không?

**Gợi ý:** không. Quét một lần có thể đủ và tránh chi phí lưu chỉ mục. Nếu cùng dữ liệu được tra nhiều lần, dựng chỉ mục có thể đáng giá. Cần xét tần suất truy vấn, tần suất cập nhật, bộ nhớ và môi trường thật.

### Bài 7 — Chứng minh một phép biến đổi

Hãy chứng minh rằng sau khi sắp xếp các cặp `(giá trị, chỉ số gốc)`, mỗi vị trí gốc xuất hiện **đúng một lần** trong tập kết quả, với giả định ta tạo đúng một cặp từ mỗi phần tử của danh sách.

**Gợi ý:** phép tạo cặp là một-một theo chỉ số; phép sắp xếp chỉ là hoán vị các cặp, không thêm/xóa phần tử. Vì vậy tập chỉ số gốc được bảo toàn. Tính chất ấy không còn được bảo đảm nếu bạn **chuyển danh sách sang tập hợp chỉ chứa giá trị** trước khi sắp.

### Bài 8 — Kiểm chứng biểu diễn mới bằng bản tham chiếu

Viết một chương trình sinh nhiều mảng số nguyên nhỏ và các đoạn `[l,r)` hợp lệ, rồi so sánh kết quả:

```python
sum(a[l:r]) == tong_doan(tao_tong_tien_to(a), l, r)
```

Hãy giải thích giới hạn của phép kiểm thử: nó kiểm tra những dữ liệu đã sinh, không tự chứng minh mọi dữ liệu có thể có. Để kết luận rộng hơn, dùng thêm lập luận về công thức tổng tiền tố và miền dữ liệu hợp lệ.

## 19. Bảng tự kiểm tra khi chọn biểu diễn

| Câu hỏi | Dấu hiệu thiết kế đã rõ |
| --- | --- |
| Câu hỏi thực sự cần trả lời là gì? | Đầu vào, đầu ra và tiêu chí đúng được phát biểu. |
| Biểu diễn gốc khiến bước nào tốn kém? | Chỉ ra thao tác lặp lại hoặc quan hệ chưa được tổ chức. |
| Biểu diễn mới giúp thao tác nào? | Xác định được thuật toán cụ thể tận dụng cấu trúc mới. |
| Điều gì bắt buộc phải được bảo toàn? | Có bất biến hoặc phép ánh xạ ngược khi cần. |
| Có dữ liệu trùng, rỗng hoặc bất thường không? | Đã xác định chính sách và kiểm thử biên. |
| Có mất thứ tự, vị trí hoặc độ lớn không? | Tác động tới kết quả gốc đã được đánh giá. |
| Chi phí chuẩn bị/truy vấn/cập nhật là gì? | Đã xét tổng số thao tác và bộ nhớ. |
| Dữ liệu có thay đổi đồng thời không? | Biểu diễn phụ có cơ chế đồng bộ hoặc mức trễ được chấp nhận. |
| Có vấn đề về kiểu dữ liệu, chuẩn hóa hoặc độ chính xác không? | Không làm mất mã định danh hoặc vi phạm tính đúng số học. |
| Có thể kiểm chứng bằng phiên bản tham chiếu không? | Có test, bất biến và trường hợp phản ví dụ phù hợp. |

## 20. Tổng kết

**Biến đổi cách biểu diễn** là một phương pháp thiết kế thuật toán giúp ta tận dụng cấu trúc vốn có của bài toán:

- **Bảng băm** biến nhiều lần tìm theo khóa thành truy vấn thuận tiện, đổi lại chi phí xây và duy trì chỉ mục.
- **Sắp xếp** làm lộ thứ tự, giúp tìm kiếm nhị phân, hai con trỏ và phát hiện nhóm trùng; cần giữ vị trí gốc nếu đầu ra yêu cầu.
- **Tổng tiền tố** biến truy vấn tổng đoạn thành phép trừ; **mảng hiệu** biến nhiều cập nhật đoạn thành những thay đổi ở biên.
- **Nén tọa độ** bảo toàn thứ tự và tính bằng nhau, nhưng không tự giữ khoảng cách hay giá trị gốc.
- **Khoảng nửa mở** chuẩn hóa biên; **đồ thị** biến phụ thuộc thành đường đi, thứ tự topo và vấn đề chu trình; **bitmask** mã hóa gọn tập thuộc tính nhị phân.

Chiến lược đúng không dừng ở việc “chạy nhanh hơn”. Nó cần **bảo toàn ngữ nghĩa mà bài toán yêu cầu**, xem xét chi phí chuẩn bị và cập nhật, rồi kiểm tra bằng bất biến, ví dụ biên và đo lường thực tế.

Khi đứng trước một bài toán khó, hãy thử đặt ba câu hỏi: **“Dữ liệu đang được biểu diễn theo cách nào?”**, **“Nếu biểu diễn lại, thao tác nào sẽ trở nên đơn giản?”** và **“Cần giữ nguyên điều gì để câu trả lời vẫn đúng?”**. Đó là cầu nối giữa tư duy toán học, cấu trúc dữ liệu, thuật toán và thiết kế hệ thống phần mềm đáng tin cậy.
