# Xác định miền đầu vào, miền đầu ra và điều kiện hợp lệ

Một yêu cầu như “tìm vị trí của số cần tra cứu trong danh sách” có vẻ đủ rõ để lập trình. Nhưng nếu danh sách rỗng, chưa sắp xếp hoặc có nhiều phần tử trùng nhau thì sao? Khi không tìm được, hàm trả về số nào? Nếu người gọi truyền chuỗi thay vì số nguyên, chương trình nên tính tiếp hay báo lỗi?

Trước khi thiết kế thuật toán, ta cần xác định **miền đầu vào**, **miền đầu ra** và **điều kiện hợp lệ**. Ba thành phần này biến một yêu cầu mơ hồ thành **đặc tả** có thể kiểm chứng bằng lập luận và kiểm thử.

Đây là bài học trong chương **Bài toán và đặc tả** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Việc xác định rõ hợp đồng bài toán là nền tảng của tư duy tính toán, logic, biểu diễn thông tin, lựa chọn thuật toán, cấu trúc dữ liệu và phân tích độ phức tạp. Nó cũng quan trọng trong API, chương trình chạy trên hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **giá trị có thể nhận**, **đầu vào hợp lệ**, **đầu ra được phép** và **đầu ra đúng**.
- Mô tả miền dữ liệu bằng kiểu, độ dài, khoảng giá trị, quan hệ giữa các trường và ràng buộc hệ thống.
- Viết **tiền điều kiện** (*precondition*) và **hậu điều kiện** (*postcondition*) rõ ràng.
- Định nghĩa hành vi với đầu vào sai, trường hợp không tìm thấy và lỗi vận hành.
- Chuyển điều kiện hợp lệ thành trường hợp kiểm thử, đặc biệt ở biên.
- Nhận ra tác động của miền đầu vào đến tính đúng đắn và chi phí thuật toán.

## 2. Ba thành phần của một đặc tả

**Miền đầu vào** trả lời “chương trình nhận được những đối tượng nào?”. Ví dụ một danh sách số nguyên, một đồ thị, một chuỗi Unicode hoặc một bản ghi JSON.

**Điều kiện hợp lệ** trả lời “trong các giá trị có thể nhận, những giá trị nào được phép để bài toán có nghĩa?”. Một danh sách số nguyên có thể được truyền đến hàm tìm kiếm nhị phân, nhưng thuật toán này cần danh sách **đã sắp xếp**; danh sách bất kỳ không thỏa tiền điều kiện.

**Miền đầu ra** trả lời “chương trình có thể trả những kết quả ở dạng nào?”. Để biết kết quả *đúng*, còn cần **quy tắc liên hệ đầu ra với đầu vào**: trả chỉ số có kiểu nguyên vẫn có thể sai nếu chỉ số đó không trỏ tới phần tử cần tìm.

### 2.1. Mô hình bằng tập hợp và logic

Đặt:

- $D$ là tập các giá trị có thể biểu diễn ở giao diện đang xét.
- $P(x)$ là mệnh đề “$x$ thỏa mọi điều kiện hợp lệ”.
- $I=\{x\in D\mid P(x)\}$ là **miền đầu vào hợp lệ**.
- $O$ là tập các kết quả thành công được phép.
- $f:I\to O$ là quy tắc tính kết quả cho đầu vào hợp lệ.

Ví dụ, với bài toán tính trung bình điểm theo thang 0–10, ta có thể quy định đầu vào là **danh sách không rỗng** của các số hữu hạn thuộc đoạn $[0,10]$; đầu ra là trung bình cộng. Trả một số bất kỳ thuộc $[0,10]$ vẫn chưa đủ: kết quả phải bằng tổng các điểm chia cho số điểm.

Cần lưu ý một số yêu cầu có thể chưa giải mã được, chẳng hạn bytes không thể phân tích thành JSON. Những yêu cầu ấy bị từ chối **trước cả bước xác thực giá trị**. Hợp đồng giao diện cần quy định hành vi cho cả dữ liệu không phân tích được và dữ liệu đã phân tích nhưng không hợp lệ.

| Khái niệm | Câu hỏi kiểm tra | Ví dụ tìm kiếm |
|---|---|---|
| Dạng đầu vào | Có những trường và kiểu gì? | Một dãy số nguyên và mục tiêu nguyên |
| Hợp lệ | Điều kiện nào phải đúng? | Dãy sắp xếp không giảm |
| Miền đầu ra | Những giá trị trả về nào được phép? | Chỉ số từ $0$ đến $n-1$ hoặc $-1$ |
| Hậu điều kiện | Kết quả thế nào mới đúng? | Chỉ số của lần xuất hiện đầu tiên |
| Đầu vào sai | Phản hồi ra sao? | Ngoại lệ về kiểu hoặc thứ tự |

### 2.2. Những lớp điều kiện thường gặp

| Nhóm | Ví dụ điều kiện |
|---|---|
| **Kiểu** | `age` là số nguyên, `name` là chuỗi |
| **Hình dạng** | Đối tượng có đủ các trường; mảng có đúng hai chiều |
| **Khoảng giá trị** | $1\le quantity\le1000$ |
| **Thứ tự** | Dãy không giảm; `start_time` trước `end_time` |
| **Duy nhất** | Mã sản phẩm không trùng trong danh sách |
| **Quan hệ** | `min_value` không lớn hơn `max_value` |
| **Quy tắc nghiệp vụ** | Không đặt chỗ cho phiên đã đóng |
| **Môi trường** | Tệp tồn tại, còn quyền truy cập, kho còn hàng |
| **Tài nguyên** | Không quá 10.000 phần tử mỗi yêu cầu |

Một đầu vào hợp lệ phải thỏa **đồng thời** các điều kiện áp dụng. Một giá trị có kiểu đúng nhưng nằm ngoài phạm vi vẫn không hợp lệ; một cặp thời gian đúng định dạng vẫn có thể sai nếu thời điểm kết thúc trước thời điểm bắt đầu.

### 2.3. Phân biệt những giá trị dễ nhầm

- **Trường thiếu** khác trường có giá trị **`null`**.
- Chuỗi rỗng `""` khác mảng rỗng `[]`; cả hai có thể được phép hoặc bị cấm tùy yêu cầu.
- Số `0` không giống thiếu dữ liệu; “0 sản phẩm” có thể bị từ chối trong một đơn hàng nhưng hợp lệ khi hỏi số hàng tồn.
- Chuỗi `"42"` khác số nguyên `42` nếu giao diện kiểm tra kiểu nghiêm ngặt.
- Chỉ số bắt đầu từ `0` khác chỉ số bắt đầu từ `1`.
- Điều kiện $0\le x<10$ khác $0<x\le10$ ngay tại hai điểm biên.

## 3. Ví dụ xuyên suốt: tìm vị trí đầu tiên của một số

Bài toán:

> Cho dãy số nguyên đã sắp xếp **không giảm** và số nguyên $x$. Trả vị trí xuất hiện **đầu tiên** của $x$ theo chỉ số bắt đầu từ 0. Nếu không tìm thấy, trả $-1$.

### 3.1. Đặc tả miền đầu vào

Đầu vào là cặp $(a,x)$, trong đó:

- $a=[a_0,a_1,\ldots,a_{n-1}]$ là dãy hữu hạn gồm các số nguyên, $n\ge0$.
- $x$ là số nguyên.
- Với mọi $i$ từ $0$ đến $n-2$, $a_i\le a_{i+1}$.
- Dãy rỗng được chấp nhận; số âm và các phần tử trùng nhau được chấp nhận.

Có thể ký hiệu:

\[
I=\{(a,x)\mid a\in\mathbb{Z}^{*},\ x\in\mathbb{Z},\
\forall\,0\le i<|a|-1:\ a_i\le a_{i+1}\}.
\]

Ở đây $\mathbb{Z}^{*}$ biểu thị các dãy hữu hạn số nguyên, **bao gồm dãy rỗng**. Khi $n<2$, điều kiện thứ tự tự động được thỏa vì không tồn tại cặp phần tử liền kề cần so sánh.

### 3.2. Đặc tả miền đầu ra

Với $n=|a|$, tập giá trị trả về là:

\[
O_n=\{-1\}\cup\{0,1,\ldots,n-1\}.
\]

**Hậu điều kiện** quy định:

1. Kết quả $y=-1$ **khi và chỉ khi** không tồn tại $i$ với $a_i=x$.
2. Nếu $y\ge0$, thì $a_y=x$ và với mọi $j<y$ đều có $a_j\ne x$.

Điều thứ hai buộc $y$ là **lần xuất hiện đầu tiên**. Với `a=[1,1,3,7]`, `x=1`, đáp án phải là `0` dù `1` cũng là chỉ số chứa phần tử bằng `x`.

### 3.3. Hợp đồng của hàm

```text
HÀM: first_index(a, x)

TIỀN ĐIỀU KIỆN:
  a là dãy hữu hạn số nguyên, đã sắp xếp không giảm
  x là số nguyên

HẬU ĐIỀU KIỆN:
  không có x trong a  -> trả về -1
  có x trong a        -> trả về chỉ số nhỏ nhất i có a[i] == x

DỮ LIỆU KHÔNG HỢP LỆ:
  sai kiểu             -> TypeError
  chưa sắp xếp         -> ValueError

TÁC DỤNG PHỤ:
  không sửa đổi a
```

**Tiền điều kiện** nói rõ đầu vào cần đáp ứng gì trước khi áp dụng thuật toán. **Hậu điều kiện** là cam kết về kết quả khi tiền điều kiện được đáp ứng. Nếu một phương thức nhận đầu vào chưa hợp lệ thì cách báo lỗi phải được định nghĩa ở ranh giới giao diện.

### 3.4. Cài đặt Python

```python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    if not isinstance(a, list):
        raise TypeError("a phải là list")
    if type(x) is not int or any(type(v) is not int for v in a):
        raise TypeError("x và mọi phần tử trong a phải là số nguyên")
    if any(a[i] > a[i + 1] for i in range(len(a) - 1)):
        raise ValueError("a phải được sắp xếp không giảm")

    trai, phai = 0, len(a)
    while trai < phai:
        giua = (trai + phai) // 2
        if a[giua] < x:
            trai = giua + 1
        else:
            phai = giua

    if trai < len(a) and a[trai] == x:
        return trai
    return -1


print(tim_vi_tri_dau_tien([1, 1, 3, 7], 1))  # 0
print(tim_vi_tri_dau_tien([1, 1, 3, 7], 2))  # -1
print(tim_vi_tri_dau_tien([], 5))            # -1
```

Hàm dùng tìm kiếm nhị phân để xác định **cận dưới**, tức vị trí đầu tiên có giá trị không nhỏ hơn $x$. Sau đó kiểm tra vị trí này có thật sự chứa $x$ không. Nếu có, đó là vị trí xuất hiện đầu tiên; nếu không, kết quả là $-1$.

Kiểm tra `type(v) is int` là chính sách kiểu nghiêm ngặt của ví dụ: trong Python, `bool` là lớp con của `int`, nhưng `True` và `False` không được chấp nhận như số nguyên đầu vào ở đây.

**Phân tích chi phí:** Phần tìm kiếm nhị phân tốn $O(\log(n+1))$ thời gian và $O(1)$ bộ nhớ phụ. Hai bước xác thực kiểu và thứ tự duyệt dãy có chi phí $O(n)$, nên **toàn bộ hàm trên** có thời gian $O(n)$. Khi tầng gọi bảo đảm tiền điều kiện từ trước, một hàm lõi bỏ bước xác thực có thể đạt $O(\log(n+1))$. Phải nêu rõ phạm vi tính chi phí, không nhầm độ phức tạp của thuật toán lõi với toàn bộ giao diện.

Không được tự động sắp xếp một dãy sai thứ tự để “sửa đầu vào”: phép sắp xếp có thể làm thay đổi chỉ số gốc mà bài toán đang yêu cầu.

### 3.5. Kiểm chứng bằng bảng trường hợp

| Đầu vào | Hợp lệ? | Kết quả | Lý do |
|---|---|---|---|
| `[1,1,3,7]`, `x=1` | Có | `0` | Lấy lần đầu |
| `[1,1,3,7]`, `x=2` | Có | `-1` | Không tìm thấy |
| `[]`, `x=0` | Có | `-1` | Dãy rỗng được phép |
| `[-5,-1,0]`, `x=-1` | Có | `1` | Số âm được phép |
| `[3,1,2]`, `x=1` | Không | `ValueError` | Dãy sai thứ tự |
| `[1,2]`, `x="2"` | Không | `TypeError` | Mục tiêu sai kiểu |
| `[True,2]`, `x=2` | Không | `TypeError` | Từ chối Boolean |

Bảng này vừa là tài liệu đặc tả vừa tạo nền để xây dựng ca kiểm thử.

## 4. Ví dụ nghiệp vụ: đặc tả API tính tiền đơn hàng

Khi thiết kế chức năng tính tiền theo đơn hàng, hợp đồng không chỉ cần kiểu dữ liệu mà còn phải quyết định quy tắc nghiệp vụ, cách làm tròn và hành vi khi dữ liệu không hợp lệ.

### 4.1. Cấu trúc và miền hợp lệ

Giả sử API nhận JSON:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2, "unit_price_vnd": 60},
    {"sku": "PEN-02", "quantity": 1, "unit_price_vnd": 85}
  ],
  "discount_percent": 10
}
```

Chọn các điều kiện **minh họa** sau:

| Trường | Kiểu | Điều kiện |
|---|---|---|
| `items` | Mảng đối tượng | Từ 1 đến 100 dòng hàng |
| `sku` | Chuỗi | Không rỗng; các dòng không được trùng SKU |
| `quantity` | Số nguyên | $1\le quantity\le1000$ |
| `unit_price_vnd` | Số nguyên | $0\le unit\_price\_vnd\le 10^9$ |
| `discount_percent` | Số nguyên | $0\le discount\_percent\le100$ |

Tất cả trường trên **bắt buộc có mặt** và không được `null`. Không tự ép kiểu chuỗi số thành số nguyên. Hợp đồng thực tế còn nên định nghĩa rõ độ dài và bộ ký tự cho SKU, cách xử lý khoảng trắng cũng như chính sách cho trường không nhận diện.

Ví dụ giả định đơn giá được cung cấp từ một nguồn đáng tin. Trong hệ thống bán hàng thực tế, máy chủ thường phải lấy **đơn giá có thẩm quyền** từ kho dữ liệu, không tin giá do trình duyệt tự gửi.

### 4.2. Công thức kết quả và làm tròn

Đặt:

\[
S=\sum_{i=1}^{m} quantity_i\times unit\_price\_vnd_i,
\]

\[
D=\left\lfloor \frac{S\times discount\_percent}{100}\right\rfloor,
\qquad T=S-D.
\]

$S$ là tổng trước giảm giá, $D$ là tiền giảm **làm tròn xuống đến VND nguyên**, $T$ là số tiền phải thanh toán. Đầu ra phải là một đối tượng chứa ba số nguyên không âm:

```json
{
  "subtotal_vnd": 205,
  "discount_vnd": 20,
  "total_vnd": 185
}
```

Với ví dụ trên, $S=2\times60+85=205$ VND, $D=\lfloor20.5\rfloor=20$ VND và $T=185$ VND.

**Quy tắc làm tròn là một phần của đặc tả.** Nếu $S=105$ VND và mức giảm là $10\%$, cách làm tròn *tiền giảm* cho $D=10$, $T=95$. Nếu tính trực tiếp $\lfloor S\times0.9\rfloor$, kết quả lại là $94$. Không nêu thứ tự làm tròn khiến hai triển khai có thể đưa ra các đáp án khác nhau.

Trong ví dụ, số lượng tối đa 100 dòng, mỗi dòng nhiều nhất 1.000 đơn vị, đơn giá tối đa $10^9$ VND. Tổng lớn nhất là $10^{14}$ VND. Người triển khai cần chọn kiểu số đủ sức chứa và kiểm soát tràn số ở ngôn ngữ, cơ sở dữ liệu hoặc giao thức đang dùng. Với tiền tệ, số nguyên theo đơn vị nhỏ nhất được chọn thường phù hợp hơn số thực nhị phân để tránh sai lệch biểu diễn.

### 4.3. Miền lỗi và các trường hợp đặc biệt

Giả sử đầu vào có `quantity=0`. API có thể dùng cấu trúc lỗi như sau:

```json
{
  "error": {
    "code": "INVALID_QUANTITY",
    "field": "items[0].quantity",
    "message": "quantity phải là số nguyên từ 1 đến 1000"
  }
}
```

Đây là **quy ước của ví dụ**, không phải định dạng bắt buộc cho mọi API. Trong HTTP, một hệ thống có thể chọn mã 400 hoặc 422 cho yêu cầu không hợp lệ tùy thiết kế; cần nêu rõ cách ánh xạ mã lỗi để phía gọi xử lý nhất quán.

Một số trường hợp phải có quyết định tường minh:

- `items=[]`: từ chối vì yêu cầu ít nhất một dòng.
- `discount_percent=0`: hợp lệ, không giảm giá.
- `discount_percent=100`: hợp lệ, tổng thanh toán bằng 0.
- Hai dòng trùng `sku`: theo hợp đồng minh họa là **từ chối**, không âm thầm gộp.
- SKU không còn bán hoặc giá đã thay đổi: cần đặc tả cách đọc bảng giá và trạng thái nghiệp vụ.
- “Tính tiền” khác “xác nhận thanh toán”: thao tác thanh toán cần các quy tắc về giao dịch, số dư, lỗi và thay đổi trạng thái, bên cạnh công thức số học.

## 5. Phân biệt đầu vào không hợp lệ và sự cố hệ thống

Không phải mọi thất bại đều có nghĩa đầu vào đã sai.

| Nhóm | Ví dụ | Phản hồi nên mô tả |
|---|---|---|
| Sai cú pháp hoặc mã hóa | JSON thiếu dấu ngoặc; bytes không giải mã được | Không thể phân tích yêu cầu |
| Sai kiểu/cấu trúc | Thiếu `items`; `quantity="5"` | Từ chối xác thực đầu vào |
| Vi phạm khoảng giá trị | `quantity=-2`; `discount_percent=101` | Mã lỗi trường cụ thể |
| Vi phạm quan hệ | `start_time > end_time` | Từ chối tổ hợp giá trị |
| Xung đột nghiệp vụ | Ghế vừa được người khác đặt | Phản hồi xung đột/trạng thái hiện tại |
| Lỗi vận hành | Cơ sở dữ liệu mất kết nối, ổ đĩa đầy | Báo sự cố, quy tắc thử lại nếu thích hợp |

Trong một số bài toán, người dùng có thể gửi yêu cầu **hoàn toàn đúng định dạng**, nhưng thao tác chưa thể thành công do trạng thái thay đổi. Ví dụ đặt chỗ lúc còn trống và ghi nhận lúc chỗ đã có người lấy. Cần tách biệt **hợp lệ của dữ liệu yêu cầu** với **khả năng thực hiện tại thời điểm xử lý**.

### 5.1. Điều kiện phụ thuộc thời gian và tính nguyên tử

Giả sử một hệ thống kiểm tra số lượng hàng tồn:

```text
Kiểm tra số lượng còn >= lượng cần mua
                  ↓
        Tạo đơn và trừ tồn kho
```

Nếu hai yêu cầu chạy đồng thời, cả hai có thể thấy số lượng còn đủ trước khi bất kỳ yêu cầu nào trừ kho. Vì vậy, kiểm tra trước một lần **không bảo đảm** tính đúng đắn khi cập nhật sau đó. Đặc tả phải xác định bất biến như “tồn kho không âm”, đồng thời cơ chế thực thi phải bảo đảm điều kiện được kiểm tra cùng cập nhật trong giao dịch hoặc thao tác nguyên tử thích hợp.

Với hệ điều hành, kiểm tra “tệp tồn tại và có quyền ghi” cũng không thể bảo đảm lệnh ghi sau đó sẽ thành công: quyền truy cập và trạng thái tệp có thể thay đổi. Thao tác cần có đường trả lỗi vận hành được định nghĩa.

## 6. Thiết kế miền đầu ra đầy đủ

Miền đầu ra nên nói rõ **cấu trúc** và **ý nghĩa**:

| Hình thức kết quả | Ví dụ | Điều cần quy định |
|---|---|---|
| Số đơn | `42` | Đơn vị, dấu, giới hạn, độ chính xác |
| Mảng | `[2,4,8]` | Có sắp xếp không; có trùng hoặc rỗng không |
| Đối tượng | `{"total":185}` | Trường bắt buộc và kiểu trường |
| Giá trị tùy chọn | `null` hoặc đối tượng | Khi nào không có kết quả |
| Kết quả hai nhánh | Thành công hoặc lỗi | Cấu trúc từng nhánh và mã lỗi |
| Tập nghiệm | Một hoặc nhiều phương án | Một nghiệm bất kỳ hay mọi nghiệm |

Trong bài toán tìm kiếm, `-1` là **giá trị gác** (*sentinel*) chỉ “không tìm thấy” và **không đồng nghĩa với đầu vào sai**. Có thể dùng kiểu tùy chọn hoặc `null` thay cho `-1`, nhưng phải ghi rõ. Giá trị gác chỉ an toàn khi không trùng với bất kỳ kết quả hợp lệ nào; với chỉ số mảng bắt đầu từ 0, `-1` thỏa điều kiện đó.

Trong bài toán tối ưu, phải nói rõ đầu ra là **giá trị tối ưu**, **một phương án đạt tối ưu** hay **tất cả phương án tối ưu**. Hai đường đi có cùng tổng chi phí có thể cùng đúng nếu không có yêu cầu chọn một đường theo thứ tự cố định.

### 6.1. Kết quả xác định hay phụ thuộc trạng thái?

Một hàm tính toán thuần túy có thể được mô tả bằng $f:I\to O$. Với thao tác đọc hoặc ghi trạng thái, kết quả còn phụ thuộc vào dữ liệu bên ngoài: thời gian hệ thống, tệp tin, cơ sở dữ liệu, gói mạng hoặc cấu hình.

Ta có thể mô hình hóa thao tác bằng:

\[
(x,s_{\mathrm{trước}})\longrightarrow(y,s_{\mathrm{sau}}),
\]

với $x$ là yêu cầu, $s$ là trạng thái hệ thống và $y$ là phản hồi. Đặc tả cần nói rõ phần trạng thái nào được thay đổi, điều gì phải giữ nguyên và hành vi nếu thao tác thất bại.

Ví dụ chức năng “xem số dư” và “chuyển tiền” đều làm việc với số tiền, nhưng chuyển tiền còn phải bảo đảm giao dịch không làm mất tiền giữa các tài khoản và quy định cách xử lý khi yêu cầu bị gửi lặp lại.

## 7. Xác thực ở ranh giới tin cậy

Trong một dịch vụ có giao diện người dùng, API, tầng nghiệp vụ và cơ sở dữ liệu, điều kiện hợp lệ có thể được kiểm tra nhiều nơi để phục vụ các mục tiêu khác nhau. Trách nhiệm xác thực phải được phân định.

```text
Dữ liệu từ bên ngoài
       ↓
Giải mã / phân tích cú pháp
       │ lỗi → không phân tích được yêu cầu
       ↓
Kiểm tra cấu trúc + kiểu + khoảng giá trị
       │ lỗi → đầu vào không hợp lệ
       ↓
Kiểm tra quan hệ và quy tắc nghiệp vụ
       │ lỗi → vi phạm quy tắc / xung đột
       ↓
Thuật toán / giao dịch / hệ thống
       │ lỗi → sự cố vận hành
       ↓
Đầu ra thỏa hậu điều kiện
```

Kiểm tra tại giao diện giúp phản hồi nhanh cho người dùng, nhưng không thay cho kiểm tra phía máy chủ khi dữ liệu đến từ nguồn bên ngoài. Người gọi có thể bỏ qua giao diện hoặc sửa nội dung yêu cầu.

Những khác biệt về **biểu diễn** cũng ảnh hưởng tới miền hợp lệ:

- Chuỗi `"5"` và số nguyên JSON `5` là hai giá trị khác kiểu; nếu cho phép ép kiểu, quy tắc ép và lỗi phải được ghi rõ.
- `null` và trường không tồn tại có thể mang ý nghĩa khác nhau.
- Các giá trị số thực `NaN` và vô cực không nên được chấp nhận như số bình thường khi tính toán yêu cầu giá trị hữu hạn. JSON chuẩn không có literal cho các giá trị này.
- Văn bản Unicode trông giống nhau có thể có biểu diễn byte khác nhau; so sánh định danh phải có chính sách chuẩn hóa và phân biệt hoa/thường.
- Thời gian phải quy định múi giờ, độ chính xác và cách so sánh khi có nhiều hệ thống cùng tham gia.

### 7.1. Biểu diễn điều kiện bằng mã

Ví dụ một hàm kiểm tra dãy điểm hữu hạn từ 0 đến 10:

```python
import math


def kiem_tra_diem(diem: list[float]) -> None:
    if not isinstance(diem, list) or not diem:
        raise ValueError("Danh sách điểm không được rỗng")

    if any(
        type(x) not in (int, float)
        or not math.isfinite(x)
        or not (0 <= x <= 10)
        for x in diem
    ):
        raise ValueError("Mỗi điểm phải là số hữu hạn từ 0 đến 10")
```

Kiểm tra `math.isfinite` loại `NaN` và vô cực, còn hai phép so sánh quy định đoạn **bao gồm cả 0 và 10**. Đây chỉ là một chính sách minh họa: hệ thống thực tế có thể thêm giới hạn số phần tử, quy tắc làm tròn và cách xử lý giá trị thiếu.

Một đặc tả rõ ràng làm cho các giả định có thể chuyển thành điều kiện mã và kiểm thử, thay vì chỉ nằm trong suy nghĩ của tác giả.

## 8. Biến miền hợp lệ thành bộ kiểm thử

Một đặc tả tốt cho phép xây dựng kiểm thử **trước khi có mã nguồn**. Hai kỹ thuật cơ bản là:

- **Phân lớp tương đương** (*equivalence partitioning*): chia đầu vào thành những nhóm có chung tính chất và chọn đại diện.
- **Phân tích giá trị biên** (*boundary value analysis*): kiểm tra ngay dưới, đúng tại và ngay trên các cận. Rất nhiều lỗi “lệch một đơn vị” xuất hiện tại đây.

### 8.1. Ví dụ kiểm thử số lượng hàng

Với điều kiện $1\le quantity\le1000$, chọn những trường hợp sau:

| Giá trị | Dự kiến | Vai trò kiểm thử |
|---|---|---|
| `0` | Không hợp lệ | Ngay dưới cận dưới |
| `1` | Hợp lệ | Đúng cận dưới |
| `2` | Hợp lệ | Ngay trên cận dưới |
| `500` | Hợp lệ | Một giá trị điển hình |
| `999` | Hợp lệ | Ngay dưới cận trên |
| `1000` | Hợp lệ | Đúng cận trên |
| `1001` | Không hợp lệ | Ngay trên cận trên |
| `"1"` | Không hợp lệ | Sai kiểu theo hợp đồng nghiêm ngặt |
| `null` | Không hợp lệ | Không cung cấp giá trị nguyên |
| Thiếu trường | Không hợp lệ | Không đủ cấu trúc |

Không nên chỉ kiểm thử từng trường độc lập. Một bản ghi có thể thỏa mọi điều kiện của từng trường nhưng vẫn sai **quan hệ** giữa các trường. Chẳng hạn, hai thời điểm đều đúng định dạng nhưng `start_time > end_time`.

### 8.2. Hậu điều kiện cũng phải được kiểm thử

Với hàm tìm vị trí đầu tiên ở phần 3, thay vì chỉ thử một vài cặp dữ liệu, có thể kiểm tra các tính chất sau với mọi dãy hợp lệ:

1. Nếu trả `-1` thì không phần tử nào bằng `x`.
2. Nếu trả chỉ số `y ≥ 0` thì `a[y] == x`.
3. Nếu trả `y ≥ 0` thì không có phần tử `a[j] == x` với `j < y`.
4. Dãy `a` không bị thay đổi.

Với hàm tính tiền, những thuộc tính cần kiểm tra gồm:

\[
0\le discount\_vnd\le subtotal\_vnd,
\qquad
total\_vnd+discount\_vnd=subtotal\_vnd.
\]

Các thuộc tính này **chưa đủ** để chứng minh công thức giảm giá đúng; một chương trình luôn trả tiền giảm bằng 0 vẫn có thể thỏa chúng. Vì vậy cần kết hợp kiểm thử thuộc tính với các ví dụ có kết quả tính tay và trường hợp biên như tổng 105 VND giảm 10%.

### 8.3. Một bộ kiểm thử cân bằng

Một bộ kiểm thử tối thiểu nên bao gồm:

- **Điển hình:** dữ liệu hợp lệ, kết quả dễ tính tay.
- **Biên hợp lệ:** cận dưới, cận trên, tập rỗng nếu được phép, một phần tử, các giá trị trùng.
- **Sai một điều kiện:** sai kiểu, thiếu trường, ngoài khoảng, sai thứ tự, trùng mã.
- **Sai nhiều điều kiện:** xác định hệ thống báo lỗi nào trước, hoặc có gom các lỗi hay không.
- **Kích thước lớn:** giới hạn phần tử, thời gian xử lý, bộ nhớ, tràn số.
- **Trạng thái thay đổi:** một điều kiện đang đúng lúc kiểm tra nhưng không còn đúng khi thực hiện.

## 9. Miền đầu vào ảnh hưởng trực tiếp đến thuật toán

Một thuật toán có thể rất nhanh trên miền dữ liệu này nhưng không đúng trên miền khác.

| Đặc tính đầu vào | Hướng giải phù hợp và lưu ý |
|---|---|
| Dãy chưa sắp xếp | Tìm kiếm tuyến tính $O(n)$ cho một lần tra cứu |
| Dãy đã sắp xếp không giảm | Tìm kiếm nhị phân $O(\log(n+1))$ ở phần lõi |
| Tra cứu nhiều lần theo khóa | Cân nhắc bảng băm hoặc chỉ mục; tính cả chi phí xây dựng |
| Số phần tử rất nhỏ | Giải pháp đơn giản thường dễ kiểm tra và bảo trì |
| Dữ liệu quá lớn để giữ trong RAM | Cần thuật toán theo luồng, theo khối hoặc lưu trữ ngoài |
| Dữ liệu thay đổi đồng thời | Phải định nghĩa ảnh chụp dữ liệu và mức nhất quán cần bảo đảm |

Tính đúng đắn của tìm kiếm nhị phân phụ thuộc dãy đã sắp xếp. Nếu phải **kiểm tra lại toàn bộ dãy** trong mỗi lần tìm, chi phí xác thực $O(n)$ có thể lớn hơn phần tìm $O(\log n)$. Do đó báo cáo độ phức tạp cần nói rõ chi phí nào được tính và lớp nào chịu trách nhiệm bảo đảm tiền điều kiện.

Việc chọn **biểu diễn dữ liệu** cũng đi từ miền giá trị: số tiền không âm có giới hạn cần kiểu nguyên đủ rộng; thời điểm cần múi giờ; chuỗi định danh cần quy tắc so khớp; tập giá trị rất lớn có thể yêu cầu số nguyên độ chính xác tùy ý. Cùng một tên miền nghiệp vụ không bảo đảm cùng một biểu diễn phù hợp.

## 10. Quy trình soạn đặc tả từ một yêu cầu tự nhiên

Có thể làm lần lượt như sau:

1. **Xác định mục tiêu:** Cần tìm, tính, kiểm tra hay thay đổi điều gì?
2. **Liệt kê đầu vào:** Kể cả trạng thái môi trường nếu kết quả phụ thuộc vào nó.
3. **Chọn kiểu và đơn vị:** Số nguyên/số thực, chuỗi, mảng, đồ thị, VND, giây, UTC, chỉ số từ 0 hay 1.
4. **Viết điều kiện hợp lệ:** Hình dạng, khoảng giá trị, thứ tự, tính duy nhất, quan hệ giữa các trường, giới hạn tài nguyên.
5. **Mô tả đầu ra:** Hình dạng, ý nghĩa, thứ tự, trường hợp rỗng và trường hợp nhiều đáp án.
6. **Phát biểu tiền điều kiện và hậu điều kiện:** Điều kiện nào phải đúng trước khi chạy và kết quả đúng cần thỏa gì?
7. **Quy định lỗi:** Cú pháp, dữ liệu, nghiệp vụ, vận hành; có tác dụng phụ khi lỗi hay không?
8. **Viết ví dụ và ca biên:** Có ít nhất một trường hợp hợp lệ, không hợp lệ và trường hợp sát biên.
9. **Đánh giá tài nguyên và sự nhất quán:** Phạm vi dữ liệu có phù hợp thuật toán, kiểu số và môi trường thực thi không?

### 10.1. Mẫu đặc tả có thể tái sử dụng

```text
TÊN BÀI TOÁN / MỤC TIÊU:

ĐẦU VÀO:
  - Từng trường, kiểu, đơn vị, giá trị mặc định nếu có

ĐIỀU KIỆN HỢP LỆ:
  - Phạm vi giá trị, độ dài, thứ tự, quan hệ, trạng thái

ĐẦU RA THÀNH CÔNG:
  - Kiểu, cấu trúc, thứ tự, đơn vị, độ chính xác, làm tròn

QUY TẮC KẾT QUẢ ĐÚNG:
  - Quan hệ giữa đầu vào và đầu ra; hậu điều kiện

TRƯỜNG HỢP ĐẶC BIỆT:
  - Rỗng, không tìm thấy, nhiều nghiệm, dữ liệu trùng

ĐẦU VÀO KHÔNG HỢP LỆ / LỖI VẬN HÀNH:
  - Cách phát hiện, mã lỗi, dữ liệu lỗi, tác dụng phụ

GIỚI HẠN:
  - Kích thước, thời gian, bộ nhớ, kiểu số, tính đồng thời

VÍ DỤ VÀ KIỂM THỬ:
  - Bình thường, biên hợp lệ, biên không hợp lệ, xung đột
```

## 11. Những sai lầm thường gặp

**Chỉ ghi kiểu mà không ghi ý nghĩa.** “Hai số nguyên” chưa đủ nếu một số là độ dài theo mét và số kia là nhiệt độ theo độ C. Đơn vị và quan hệ giữa các trường cần được mô tả.

**Không phân biệt không tìm thấy với đầu vào sai.** Dãy hợp lệ không chứa mục tiêu là một trường hợp tính toán bình thường; dãy chưa sắp xếp vi phạm tiền điều kiện của thuật toán đã chọn.

**Dùng từ mơ hồ.** “Độ dài hợp lý”, “kết quả gần đúng” hay “xử lý nhanh” không tự tạo được kiểm thử. Cần thay bằng giới hạn, sai số cho phép hoặc mục tiêu hiệu năng có thể đo.

**Quên dấu bằng tại biên.** “Lớn hơn 18” khác “từ 18 trở lên”; ký hiệu $<$ và $\leq$ tạo ra miền hợp lệ khác nhau.

**Ép kiểu âm thầm.** Chuyển `"001"` thành `1` có thể làm mất thông tin của mã định danh; chuyển `1.9` thành `1` làm sai số lượng. Việc ép kiểu chỉ nên thực hiện khi hợp đồng cho phép.

**Không định nghĩa làm tròn và đơn vị.** Một phép tính tiền có thể đúng về toán học nhưng sai nghiệp vụ nếu làm tròn tại bước khác. Tương tự, mili giây khác giây và giờ địa phương khác UTC.

**Kiểm tra trạng thái một lần rồi mặc định không đổi.** Tệp, quyền truy cập, số dư và số lượng tồn kho có thể thay đổi giữa kiểm tra và sử dụng.

**Đánh giá tốc độ mà quên giả định.** Mốc $O(\log n)$ của tìm kiếm nhị phân không tự đúng khi dữ liệu chưa sắp xếp hoặc mỗi lần phải xác thực cả dãy.

## 12. Bài luyện tập và lời giải định hướng

### Bài 1 — Lọc điểm đạt ngưỡng

Hàm nhận dãy điểm và ngưỡng $t$, trả danh sách chỉ số của những điểm $\ge t$ theo **thứ tự xuất hiện**. Thang điểm là 0–10.

**Yêu cầu:** Hãy đề xuất miền đầu vào, miền đầu ra và kết quả khi dãy rỗng.

**Lời giải định hướng:** Có thể chọn danh sách hữu hạn dài $n\ge0$; mỗi điểm là số hữu hạn trong đoạn $[0,10]$ và $t\in[0,10]$. Đầu ra là danh sách các chỉ số trong đoạn từ $0$ đến $n-1$ theo thứ tự tăng; khi không có điểm đạt ngưỡng hoặc dãy rỗng, trả `[]`. Quy định rõ có nhận điểm thập phân và có chấp nhận `null` hay không.

### Bài 2 — Sửa yêu cầu mơ hồ

Một yêu cầu được viết: “Nhập số ngày thuê xe, tính tổng tiền. Số ngày phải hợp lý; có thể giảm giá.”

**Yêu cầu:** Chỉ ra ít nhất sáu chi tiết cần bổ sung.

**Lời giải định hướng:** Kiểu số ngày; cận nhỏ nhất và lớn nhất; cho phép 0 ngày không; đơn giá và loại tiền; định nghĩa điều kiện giảm giá; công thức tính; thứ tự làm tròn; số tiền tối đa; hình dạng đầu ra; hành vi với đầu vào không hợp lệ.

### Bài 3 — Đặt phòng học

API đặt lịch nhận `room_id`, `start_time` và `end_time`. Hãy nêu những điều kiện mà kiểm tra kiểu riêng từng trường **không thể bảo đảm**.

**Lời giải định hướng:** Thời gian kết thúc phải sau thời gian bắt đầu; múi giờ và cách biểu diễn phải nhất quán; phòng phải tồn tại và cho phép đặt; lịch không được chồng chéo với lượt đặt đã xác nhận. Điều kiện còn trống cần được bảo đảm trong lúc ghi giao dịch để tránh hai yêu cầu cùng đặt được một phòng.

### Bài 4 — Kiểu hợp lệ nhưng kết quả sai

Hàm tìm kiếm trả `3` khi tìm `x=2` trong `[1,2,2,2,5]`.

**Yêu cầu:** Kết quả thuộc miền đầu ra không? Có đúng hậu điều kiện của bài toán ở phần 3 không?

**Lời giải định hướng:** `3` là chỉ số hợp lệ và `a[3]=2`, nhưng không phải lần xuất hiện đầu tiên. Kết quả đúng là `1`. Điều này cho thấy kiểm tra kiểu và phạm vi của đầu ra chưa đủ để kiểm tra tính đúng đắn.

### Bài 5 — Kiểm tra công thức giảm giá

Tổng đơn là 105 VND, giảm 10%. Một hệ thống trả `total_vnd=94`, hệ thống khác trả `95`.

**Yêu cầu:** Phần đặc tả nào còn thiếu? Theo quy tắc ở phần 4, kết quả nào đúng?

**Lời giải định hướng:** Cần quy định *làm tròn tiền giảm* hay *làm tròn tiền sau giảm*. Theo phần 4, $D=\lfloor105\times10/100\rfloor=10$ VND nên $T=105-10=95$ VND.

## 13. Bảng tự kiểm tra đặc tả trước khi triển khai

Hãy tự hỏi:

- Người khác có thể tạo một **đầu vào hợp lệ** mà không phải hỏi lại về kiểu, phạm vi hay quan hệ giữa các trường không?
- Có xác định được rõ ràng những **đầu vào không hợp lệ**, kể cả thiếu dữ liệu, rỗng và sát biên không?
- Với đầu vào hợp lệ, có thể phân biệt **kết quả đúng** với một kết quả chỉ đúng kiểu không?
- Trường hợp không có kết quả, nhiều kết quả cùng tối ưu và lỗi có được quy định rõ không?
- Đơn vị, múi giờ, quy tắc làm tròn, cách đánh chỉ số và giới hạn tài nguyên đã được xác định chưa?
- Khi dữ liệu hệ thống thay đổi hoặc thao tác thất bại, giao diện có hành vi được mô tả không?

Một đặc tả tốt xác định rõ **điều gì được phép** và **điều gì phải xảy ra** trước khi quyết định **làm thế nào để tính**. Nhờ đó, thiết kế thuật toán, chứng minh tính đúng đắn, phân tích độ phức tạp và kiểm thử cùng dựa trên một hợp đồng nhất quán. Đây cũng là cách các chương trình phối hợp trong hệ điều hành, mạng và cơ sở dữ liệu mà không phải dựa vào những giả định ngầm.
