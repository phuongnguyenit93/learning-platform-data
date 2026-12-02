# Tiền điều kiện, hậu điều kiện và hợp đồng của lời giải

Một thuật toán có thể chạy không lỗi, trả về một giá trị có vẻ hợp lý, nhưng vẫn giải **sai bài toán**. Chẳng hạn, hàm tìm kiếm trả về “không tìm thấy” khi phần tử thực ra có trong danh sách; nguyên nhân không phải luôn nằm ở một dòng mã sai, mà có thể ở chỗ người viết hàm **ngầm giả định danh sách đã được sắp xếp**, còn người gọi lại không biết giả định ấy.

Để trao đổi rõ ràng giữa người đặt bài toán, người thiết kế và người triển khai, ta cần một **đặc tả (specification)**: lời mô tả có thể kiểm chứng về điều gì phải đúng trước khi thực hiện lời giải, điều gì được bảo đảm sau khi thực hiện và những trường hợp nào nằm ngoài phạm vi cam kết. Trong khoa học máy tính, cách diễn đạt này thường dùng **tiền điều kiện**, **hậu điều kiện**, **bất biến** và **hợp đồng**.

Bài học thuộc chương *Bài toán và đặc tả*, đồng thời nối tư duy tính toán với logic, thuật toán, cấu trúc dữ liệu, độ phức tạp và cách chương trình tương tác với cơ sở dữ liệu, hệ điều hành, mạng. Mục tiêu không chỉ là viết lời giải đúng cho vài ví dụ, mà còn là **nêu được thế nào là đúng trước khi viết mã**.

## 1. Từ yêu cầu mơ hồ đến đặc tả có thể kiểm tra

Xét yêu cầu: “Viết hàm tìm vị trí của một số trong danh sách”.

Yêu cầu đó chưa nói rõ:

- Danh sách có được sắp xếp trước hay không?
- Có được sửa danh sách đầu vào không?
- Nếu số xuất hiện nhiều lần, trả về một vị trí bất kỳ hay vị trí đầu tiên?
- Nếu không tìm thấy thì trả về gì?
- Chỉ số bắt đầu từ 0 hay từ 1?
- Hàm có cần hiệu quả với danh sách rất dài không?

Hai chương trình trả về vị trí khác nhau của cùng một phần tử trùng lặp có thể đều đúng, nếu đặc tả chỉ yêu cầu **một vị trí hợp lệ**. Ngược lại, nếu đặc tả yêu cầu **vị trí đầu tiên**, chỉ một trong hai có thể đúng. Vì vậy, không thể đánh giá kết quả của chương trình mà không biết **hợp đồng mà nó phải thực hiện**.

Một đặc tả tối thiểu nên làm rõ bốn thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ với tìm kiếm |
| --- | --- | --- |
| **Đầu vào và miền hợp lệ** | Lời giải nhận gì? Giá trị hoặc trạng thái nào được phép? | Danh sách số nguyên đã sắp tăng không nghiêm ngặt và số nguyên cần tìm. |
| **Tiền điều kiện** | Phải đúng điều gì trước khi bắt đầu? | Các phần tử trong danh sách có thứ tự không giảm. |
| **Hậu điều kiện** | Nếu hoàn thành theo hợp đồng, kết quả và trạng thái phải như thế nào? | Trả về một chỉ số đúng với số cần tìm, hoặc dấu hiệu không tìm thấy khi số đó vắng mặt. |
| **Các cam kết bổ sung** | Có yêu cầu về thay đổi dữ liệu, lỗi, hiệu năng hoặc tài nguyên không? | Không sửa danh sách; thời gian tìm kiếm cấp logarit dưới các giả định phù hợp. |

Từ đây có thể phân biệt **đặc tả** với **cài đặt**. “Dùng vòng lặp `while`, hai biến `left`, `right` và chia đôi đoạn tìm” mô tả *cách làm*. “Nếu danh sách có thứ tự, kết quả là một vị trí hợp lệ hoặc thông báo vắng mặt” mô tả *kết quả phải đạt*. Nhiều thuật toán có thể cùng thỏa một đặc tả.

## 2. Tiền điều kiện: lời giải được phép giả định điều gì?

**Tiền điều kiện (precondition)** là một mệnh đề phải đúng về đầu vào hoặc trạng thái của hệ thống **trước** khi lời giải bắt đầu, để các bảo đảm theo hợp đồng có hiệu lực.

Ví dụ, với phép chia số nguyên `divide(a, b)`, một tiền điều kiện tự nhiên là `b != 0`. Với phép tìm kiếm nhị phân, tiền điều kiện quan trọng là danh sách được sắp xếp theo cùng quan hệ thứ tự mà thuật toán dùng để so sánh.

Tiền điều kiện không nhất thiết chỉ nói về một tham số riêng lẻ; nó có thể mô tả **quan hệ giữa nhiều giá trị** hoặc trạng thái của cả hệ thống.

| Bài toán | Tiền điều kiện ví dụ | Vì sao cần? |
| --- | --- | --- |
| Chia `a / b` | `b ≠ 0` | Phép chia cho 0 không xác định trong số học thông thường. |
| Truy cập `a[i]` | `0 ≤ i < len(a)` | Chỉ số phải nằm trong phạm vi mảng. |
| Tìm kiếm nhị phân | `a[0] ≤ a[1] ≤ ... ≤ a[n-1]` | Việc loại bỏ nửa khoảng dựa trên thứ tự. |
| Rút tiền từ số dư | `amount > 0` và `balance ≥ amount` | Đảm bảo giao dịch thành công không tạo số dư âm theo quy tắc đã chọn. |
| Duyệt một đồ thị | Mã đỉnh xuất phát tồn tại | Đảm bảo việc bắt đầu duyệt có ý nghĩa. |

Một **tiền điều kiện yếu hơn** chấp nhận nhiều trạng thái đầu vào hơn. Ví dụ, yêu cầu “danh sách không rỗng” mạnh hơn yêu cầu “danh sách bất kỳ” vì nó loại bỏ trường hợp rỗng. Khi tạo thư viện dùng chung, nên cố gắng tránh đặt điều kiện **chặt hơn mức thuật toán thực sự cần**, bởi điều đó khiến hàm khó tái sử dụng.

Không nên nhầm tiền điều kiện với **điều mong ước**. Viết “người dùng luôn gửi dữ liệu đúng” không khiến dữ liệu tự nhiên trở nên hợp lệ. Nếu giá trị đến từ biểu mẫu, tệp hay mạng, hệ thống cần có chỗ thực hiện kiểm tra, chuyển đổi hoặc xử lý lỗi. Một hợp đồng chỉ đáng tin khi biết rõ **ai chịu trách nhiệm bảo đảm tiền điều kiện**.

## 3. Hậu điều kiện: lời giải phải bảo đảm điều gì?

**Hậu điều kiện (postcondition)** là mệnh đề phải đúng sau khi lời giải kết thúc thành công theo những điều kiện đã công bố. Nó có thể mô tả:

1. **Giá trị trả về:** kết quả thuộc tập nào và thỏa quan hệ gì với đầu vào.
2. **Trạng thái sau thực hiện:** dữ liệu nào đã đổi, dữ liệu nào giữ nguyên.
3. **Tính chất bảo toàn:** ví dụ tổng tiền giữa hai tài khoản không đổi sau một lệnh chuyển tiền nội bộ thành công.
4. **Các trường hợp kết quả khác nhau:** thành công, không tìm thấy, dữ liệu không hợp lệ hoặc thất bại theo nghiệp vụ.

Ví dụ, với hàm thuần túy tính bình phương `square(x)`, ta có thể yêu cầu:

```text
Pre:  x là một số nguyên trong miền mà kiểu dữ liệu và phép nhân hỗ trợ an toàn
Post: result = x * x
Frame: x không bị thay đổi
```

Để viết hậu điều kiện của thao tác làm thay đổi dữ liệu, thường cần phân biệt **trạng thái trước** và **trạng thái sau**. Có thể ký hiệu `balance_before` và `balance_after`, hoặc ký hiệu `B` và `B'`.

Ví dụ, thao tác rút số tiền `m` từ số dư `B` khi đủ tiền:

\[
P:\quad m>0 \land B\ge m
\]

\[
Q:\quad B'=B-m \land B'\ge 0.
\]

Mệnh đề `B' ≥ 0` là hệ quả của tiền điều kiện và công thức cập nhật, nhưng viết rõ giúp người đọc nhận ra **bất biến nghiệp vụ** cần được giữ. Nếu thao tác còn cập nhật lịch sử, hậu điều kiện phải nói thêm về bản ghi được thêm hoặc hiệu ứng được quan sát.

### Điều gì **không** thay đổi cũng là một phần của hợp đồng

Giả sử `updateProfile(userId, displayName)` chỉ được phép đổi tên hiển thị. Dù kết quả trả về “Thành công”, một cài đặt vô tình xóa ảnh đại diện vẫn sai. Điều khoản như “các trường khác của hồ sơ không đổi” gọi là **điều kiện bảo toàn phần không liên quan (frame condition)**.

Hậu điều kiện chỉ nói “đã cập nhật tên” thường chưa đủ để cấm các tác dụng phụ khác. Trong hệ thống có cơ sở dữ liệu, tệp tin, bộ nhớ đệm hay giao tiếp mạng, cần xác định **phạm vi trạng thái** đang được cam kết bảo toàn.

## 4. Hợp đồng của lời giải và bộ ba Hoare

Trong logic chương trình, một cách viết tiêu biểu là **bộ ba Hoare**:

\[
\{P\}\;C\;\{Q\}
\]

Trong đó:

- `P` là tiền điều kiện, mệnh đề về trạng thái trước khi chạy.
- `C` là câu lệnh, đoạn chương trình hoặc thuật toán.
- `Q` là hậu điều kiện, mệnh đề về trạng thái sau khi chạy.

Cách hiểu cơ bản: **Nếu `P` đúng khi bắt đầu, và `C` kết thúc bình thường, thì `Q` phải đúng sau khi kết thúc.**

Ví dụ:

\[
\{x\ge0\}\quad y:=x+1\quad\{y>0\}
\]

Nếu `x` không âm, việc gán `y = x + 1` làm `y` dương trong mô hình số nguyên toán học. Khi hiện thực bằng kiểu số nguyên có giới hạn, ta phải tính thêm trường hợp **tràn số**; đây là một ví dụ tiền điều kiện phải được điều chỉnh để khớp với mô hình thực thi.

### Đúng một phần và đúng hoàn toàn

Hai khái niệm quan trọng:

- **Tính đúng một phần (partial correctness):** nếu chương trình kết thúc thì hậu điều kiện đúng. Nó chưa khẳng định chương trình chắc chắn sẽ kết thúc.
- **Tính đúng hoàn toàn (total correctness):** với đầu vào thỏa tiền điều kiện, chương trình **kết thúc** và hậu điều kiện đúng.

Một vòng lặp vô hạn có thể không tạo ra kết quả sai, nhưng cũng không hoàn thành bài toán. Đối với thuật toán cần luôn trả lời, phải lập luận cả về **tính đúng** lẫn **tính kết thúc**.

Lưu ý: bộ ba Hoare đơn giản diễn tả hành vi kết thúc bình thường; nếu bài toán có ngoại lệ, lỗi I/O, thất bại mạng hoặc hủy thao tác, hợp đồng cần mở rộng để nói rõ các kết quả đó. Hợp đồng của hệ thống thực tế thường bao gồm nhiều nhánh hơn một mệnh đề `Q` duy nhất.

### Một cảnh báo logic: tiền điều kiện không được biến thành “lối thoát”

Nếu tiền điều kiện **không thể thỏa mãn**, chẳng hạn `x > 10 ∧ x < 0`, thì phát biểu “với mọi đầu vào thỏa `P`, lời giải đúng” đúng một cách **rỗng**: không có đầu vào nào để thử. Một bản đặc tả kiểu này không giúp giải nhu cầu thực tế.

Tương tự, hậu điều kiện “kết quả là một giá trị nào đó” có thể quá yếu để phát hiện lời giải sai. Một hợp đồng tốt cần **miền đầu vào có ý nghĩa** và **hậu điều kiện đủ mạnh để phân biệt kết quả đúng với sai**.

## 5. Ví dụ đầy đủ: tìm kiếm nhị phân

Tìm kiếm nhị phân là ví dụ điển hình cho thấy sự gắn kết giữa đặc tả, thuật toán, bất biến vòng lặp và độ phức tạp.

### 5.1. Phát biểu hợp đồng

Hàm `binary_search(a, target)` nhận một dãy số nguyên `a` và số nguyên `target`, trả về vị trí xuất hiện của `target` hoặc `-1`.

**Tiền điều kiện:**

\[
\forall i\in\{0,\ldots,n-2\}:\ a[i]\le a[i+1],
\]

với `n = len(a)`. Nghĩa là `a` được sắp **không giảm**. Danh sách rỗng và các phần tử trùng nhau **được phép**.

**Hậu điều kiện:**

\[
\begin{aligned}
&result=-1 \implies \forall i\in[0,n):a[i]\ne target,\\
&result\ne-1 \implies 0\le result<n\land a[result]=target.
\end{aligned}
\]

**Điều kiện bảo toàn:** danh sách `a` không bị sửa. **Quy tắc với trùng lặp:** trả về **một** vị trí hợp lệ, không bắt buộc là vị trí đầu tiên.

Đây là hợp đồng đủ để kiểm tra nhiều cách cài đặt khác nhau. Nếu yêu cầu sản phẩm thay đổi thành “tìm vị trí xuất hiện **đầu tiên**”, hậu điều kiện phải thêm mệnh đề `∀i < result: a[i] ≠ target` với trường hợp tìm thấy, và thuật toán cũng cần chỉnh tương ứng.

### 5.2. Một cài đặt bằng Python

```python
def binary_search(a: list[int], target: int) -> int:
    """Yêu cầu a đã sắp không giảm; trả về một vị trí hoặc -1.

    Không thay đổi a. Cho phép a rỗng và các phần tử trùng nhau.
    """
    left, right = 0, len(a)  # Khoảng tìm kiếm [left, right)

    while left < right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return -1
```

Giả sử `a = [2, 4, 4, 7, 9]`. Khi tìm `4`, thuật toán có thể trả về `2`; đây là kết quả hợp lệ dù `4` còn xuất hiện ở vị trí `1`. Khi tìm `6`, thuật toán loại lần lượt các khoảng không thể chứa `6` rồi trả về `-1`.

Việc chọn cách biểu diễn `[left, right)` (bao gồm đầu trái, loại trừ đầu phải) có lợi vì ban đầu `right = len(a)` và độ dài khoảng là `right - left`. Đây là **chi tiết cài đặt**; bản thân hậu điều kiện không bắt người gọi phải biết cách chia khoảng.

### 5.3. Bất biến vòng lặp: điều gì luôn đúng trong quá trình chạy?

**Bất biến vòng lặp (loop invariant)** là mệnh đề đúng **trước mỗi lần kiểm tra điều kiện lặp** và được duy trì qua mỗi lần lặp. Đối với thuật toán trên, một bất biến thích hợp là:

1. `0 ≤ left ≤ right ≤ n`.
2. Với mọi chỉ số nằm **ngoài** đoạn `[left, right)`, phần tử tại đó **không thể bằng** `target`:

\[
\forall i\in[0,left)\cup[right,n):\ a[i]\ne target.
\]

Ta có thể lập luận qua ba bước:

**Khởi tạo.** Khi `left = 0` và `right = n`, khoảng tìm kiếm là toàn bộ danh sách; phần nằm ngoài khoảng rỗng nên bất biến đúng.

**Duy trì.** Nếu `a[mid] < target`, do dãy đã sắp không giảm, mọi vị trí từ `left` đến `mid` đều có giá trị nhỏ hơn `target`. Loại chúng bằng cách gán `left = mid + 1` là an toàn. Nếu `a[mid] > target`, mọi vị trí từ `mid` đến trước `right` đều lớn hơn `target`; gán `right = mid` là an toàn. Nếu bằng nhau, hàm trả về ngay chỉ số hợp lệ.

**Kết thúc.** Nếu không tìm thấy và vòng lặp kết thúc thì `left = right`, nên khoảng tìm kiếm rỗng. Bất biến nói rằng tất cả vị trí đều không chứa `target`, do đó trả về `-1` thỏa hậu điều kiện.

Để chứng minh **vòng lặp kết thúc**, xét đại lượng nguyên không âm `right - left`. Mỗi lần lặp không trả về, đại lượng này **giảm ít nhất 1**, nên vòng lặp không thể tiếp tục vô hạn.

### 5.4. Độ phức tạp là một cam kết khác

Mỗi lần lặp, thuật toán giữ lại không quá khoảng một nửa số phần tử đang xét, vì vậy số lần lặp là `O(log(n+1))`, tính cả trường hợp `n = 0`. Không dùng thêm mảng phụ, nên bộ nhớ phụ là `O(1)`.

Các phát biểu trên có **giả định về mô hình tính toán**: truy cập `a[mid]` và so sánh hai phần tử có chi phí hằng số; ví dụ, `a` là mảng hoặc cấu trúc hỗ trợ truy cập theo chỉ số hiệu quả. Nếu dữ liệu nằm ở nguồn truy cập tuần tự hoặc ở dịch vụ từ xa, chi phí thực tế có thể khác nhiều. Độ phức tạp không thay thế được hậu điều kiện chức năng, và hậu điều kiện chức năng cũng không tự chứng minh được độ phức tạp.

## 6. Phân biệt tiền điều kiện với kiểm tra dữ liệu và xử lý lỗi

Giả sử thư viện nội bộ có hàm tìm kiếm nhị phân. Hợp đồng có thể yêu cầu người gọi cung cấp dãy đã sắp xếp. Nhưng một **API công khai nhận dữ liệu từ người dùng** thường không thể chỉ giả định người dùng luôn tuân thủ.

Có ít nhất ba lựa chọn thiết kế, mỗi lựa chọn mang hợp đồng khác nhau:

| Thiết kế | Tiền điều kiện hoặc hành vi | Đánh đổi |
| --- | --- | --- |
| **Yêu cầu đầu vào đã sắp** | Người gọi phải giữ thứ tự; hàm tìm nhanh. | Đòi hỏi người gọi biết và bảo đảm điều kiện. |
| **Kiểm tra thứ tự trước khi tìm** | Nếu chưa sắp, trả lỗi có mô tả; nếu đúng thì tìm. | Kiểm tra toàn dãy mất `O(n)`, làm thay đổi chi phí tổng. |
| **Tự sắp trước khi tìm** | Hàm nhận dãy bất kỳ và tìm trên bản sao đã sắp. | Tốn thời gian/bộ nhớ cho sắp xếp; chỉ số trong bản sao không còn là chỉ số ban đầu. |

Lựa chọn thứ ba đặc biệt dễ gây lỗi hợp đồng: nếu người dùng cần **chỉ số trong danh sách ban đầu**, trả về chỉ số từ danh sách đã sắp là sai dù đã tìm đúng giá trị.

### Lỗi là một nhánh của đặc tả, không phải phần bị bỏ quên

Có hai cách phổ biến để mô tả dữ liệu không hợp lệ:

**Cách A — tiền điều kiện thuộc trách nhiệm người gọi.**

```text
search_sorted(a, target)
Pre:  a đã sắp không giảm
Post: trả vị trí hợp lệ hoặc -1, không sửa a
Nếu Pre không thỏa: hàm không cam kết kết quả theo hợp đồng này
```

**Cách B — hàm công bố cách xử lý đầu vào không hợp lệ.**

```text
search_checked(a, target)
Pre:  a là một danh sách số nguyên (không bắt buộc đã sắp)
Post:
  - Nếu a đã sắp: trả vị trí hợp lệ hoặc -1
  - Nếu a chưa sắp: trả lỗi UnsortedInput
  - Không sửa a trong mọi trường hợp
```

Không có lựa chọn nào luôn tốt hơn: chúng phục vụ **ranh giới trách nhiệm** khác nhau. Trong Python, câu lệnh `assert` có ích cho bất biến nội bộ và phát hiện lỗi khi phát triển, nhưng không nên xem là cơ chế duy nhất để kiểm tra dữ liệu không đáng tin, vì assertions có thể bị tắt khi chạy ở chế độ tối ưu. Kiểm tra nghiệp vụ cần được thực hiện bằng mã xử lý lỗi rõ ràng.

## 7. Hợp đồng cho thao tác có trạng thái: chuyển tiền

Hợp đồng của hàm thuần túy thường mô tả giá trị trả về. Hợp đồng của thao tác **ghi dữ liệu** phải mô tả thêm trạng thái hệ thống trước và sau, đồng thời xét tính đồng thời và khả năng lỗi.

Giả sử dịch vụ `transfer(source, destination, amount)` chuyển tiền giữa hai tài khoản trong cùng hệ thống. Ta dùng số nguyên theo **đơn vị tiền nhỏ nhất** để tránh sai số nhị phân khi cộng trừ tiền; chi tiết đơn vị và phạm vi số phải được thống nhất từ đầu.

Đặt `B_s` và `B_d` là số dư trước thao tác; `B'_s` và `B'_d` là số dư sau thao tác; `m` là số tiền chuyển.

### 7.1. Điều kiện để chuyển tiền thành công

Một trường hợp thành công yêu cầu tài khoản nguồn và đích tồn tại, khác nhau, cùng loại tiền hỗ trợ, `m > 0` và `B_s ≥ m`. Khi thành công, hậu điều kiện có thể là:

\[
B'_s=B_s-m,\qquad B'_d=B_d+m.
\]

\[
B'_s+B'_d=B_s+B_d.
\]

Ngoài ra, số dư các tài khoản không liên quan không đổi, và giao dịch được ghi nhận theo quy tắc kế toán của hệ thống. Đẳng thức tổng tiền là **bất biến bảo toàn** của ví dụ chuyển nội bộ này; nó sẽ cần sửa nếu nghiệp vụ có thu phí, đổi tiền hoặc phát sinh dòng tiền khác.

### 7.2. Tiền không đủ là trường hợp hợp lệ cần xử lý

Với API hướng tới người dùng, tốt hơn nên quy định rõ nhánh thất bại thay vì mặc nhiên yêu cầu người gọi đã kiểm tra đủ tiền. Hợp đồng minh họa:

| Trường hợp | Kết quả được trả về | Trạng thái được phép thay đổi |
| --- | --- | --- |
| Đầu vào hợp lệ, đủ tiền, thao tác hoàn tất | `Success` | Trừ `m` ở nguồn và cộng `m` ở đích một cách nhất quán. |
| Đầu vào hợp lệ nhưng không đủ tiền | `InsufficientFunds` | Không đổi số dư của các tài khoản. |
| Mã tài khoản sai, chuyển cho chính mình hoặc số tiền không hợp lệ | `InvalidRequest` | Không đổi số dư của các tài khoản. |

Việc phân biệt **trường hợp thành công** và **trường hợp lỗi nghiệp vụ** làm cho hợp đồng dễ sử dụng và kiểm thử. Nó cũng tránh một cách xử lý mơ hồ như âm thầm chuyển ít hơn số tiền được yêu cầu.

### 7.3. Hậu điều kiện phải giữ được khi hai yêu cầu chạy đồng thời

Giả sử tài khoản có 100 đơn vị, đồng thời nhận hai yêu cầu chuyển đi 80 đơn vị. Nếu hai tiến trình đều đọc số dư 100 trước khi ghi, cả hai có thể nghĩ mình đủ tiền. Kiểm tra `B_s ≥ m` trong mã ứng dụng **không tự đảm bảo** bất biến khi có cạnh tranh ghi.

Ở mức cơ sở dữ liệu, hệ thống có thể cần **giao dịch (transaction)**, cơ chế khóa hoặc cập nhật có điều kiện đủ mạnh để tránh mất cập nhật và số dư âm. Tính đúng phải được xét trên các trạng thái có thể quan sát được trong môi trường đồng thời, không chỉ khi chạy tuần tự một lời gọi.

Một sơ đồ trách nhiệm khái quát:

```mermaid
flowchart TD
    A[Nhận yêu cầu chuyển tiền] --> B{Đầu vào hợp lệ?}
    B -- Không --> X[Trả InvalidRequest, giữ nguyên số dư]
    B -- Có --> C[Bắt đầu thao tác giao dịch nhất quán]
    C --> D{Đủ số dư khi thực hiện cập nhật?}
    D -- Không --> E[Hủy thao tác, trả InsufficientFunds]
    D -- Có --> F[Trừ nguồn và cộng đích]
    F --> G{Lưu thay đổi thành công?}
    G -- Có --> H[Hoàn tất, trả Success]
    G -- Không --> I[Hủy theo cơ chế giao dịch hoặc báo lỗi phù hợp]
```

Sơ đồ minh họa **hợp đồng mong muốn**, không thay thế cho kiểm chứng tính nguyên tử và cơ chế cô lập của một hệ quản trị cụ thể.

### 7.4. Mạng có thể làm trạng thái kết quả trở nên không chắc chắn

Giả sử máy chủ đã lưu giao dịch thành công nhưng **phản hồi bị mất**. Ứng dụng khách chỉ thấy hết thời gian chờ, không biết lệnh đã được thực hiện hay chưa. Vì vậy, không thể suy từ “timeout” thành “tiền chưa chuyển”.

Một hợp đồng dịch vụ thường cần làm rõ cách **thử lại an toàn**, chẳng hạn chấp nhận khóa định danh yêu cầu (`idempotency key`) và cho phép tra cứu trạng thái giao dịch. Khả năng chống tạo lệnh trùng khi thử lại là một cam kết **xuyên qua API, lưu trữ và mạng**, không thể bảo đảm bằng mỗi hậu điều kiện của phép trừ `B_s - m`.

Đây là lý do khi chuyển từ thuật toán đơn lẻ sang hệ thống thực tế, đặc tả phải mở rộng cho kết quả lỗi, tác dụng phụ, đồng thời và trường hợp phản hồi không chắc chắn.

## 8. Bất biến: cầu nối từ hợp đồng tới lời giải

**Bất biến (invariant)** là tính chất được duy trì tại những thời điểm được xác định rõ. Nó liên quan chặt chẽ tới tiền điều kiện và hậu điều kiện nhưng có phạm vi riêng:

| Loại bất biến | Phạm vi giữ đúng | Ví dụ |
| --- | --- | --- |
| **Bất biến vòng lặp** | Trước mỗi lần kiểm tra điều kiện lặp, sau các bước duy trì. | Mọi vị trí ngoài khoảng tìm kiếm không chứa mục tiêu. |
| **Bất biến cấu trúc dữ liệu** | Tại ranh giới các thao tác công khai trên cấu trúc. | Kích thước khai báo của tập hợp bằng số phần tử thực sự được quản lý. |
| **Bất biến đối tượng / nghiệp vụ** | Ở các trạng thái hợp lệ được công bố. | Số dư không âm nếu sản phẩm cấm thấu chi. |
| **Bất biến hệ thống** | Trong các trạng thái hoặc điểm quan sát được hợp đồng quy định. | Một giao dịch chuyển tiền đã hoàn tất không làm mất tiền giữa hai tài khoản nội bộ. |

Một bất biến không nhất thiết đúng ở **mọi thời điểm của từng lệnh máy**. Ví dụ, trong một transaction, hệ thống có thể thực hiện thao tác trừ rồi cộng trước khi commit. Điều quan trọng là các trạng thái trung gian đó có được lộ ra cho tiến trình khác và có thể dẫn đến cam kết bị vi phạm hay không. Vì thế, khi viết bất biến, nên nêu cả **ranh giới quan sát**.

Một khuôn mẫu chứng minh vòng lặp thường là:

1. **Khởi tạo:** bất biến đúng trước vòng lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng trước một lượt, chứng minh nó vẫn đúng sau lượt đó.
3. **Kết thúc:** kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.
4. **Tiến triển:** tìm một đại lượng có giới hạn dưới và giảm (hoặc tăng có giới hạn trên) qua mỗi lượt để lập luận việc kết thúc.

Viết bất biến tốt giúp phát hiện lỗi lệch chỉ số, trường hợp rỗng, đếm trùng hoặc làm mất dữ liệu ngay từ khi thiết kế thuật toán.

## 9. Ghép các hợp đồng để xây chương trình lớn

Một hệ thống có nhiều thành phần: đọc yêu cầu, kiểm tra dữ liệu, xử lý nghiệp vụ, lưu kết quả và tạo phản hồi. Nếu mỗi phần có hợp đồng, việc ghép các phần trở nên dễ lập luận hơn.

Giả sử bước `parse_score(text)` bảo đảm: khi trả thành công, `score` là số nguyên trong đoạn `[0,100]`. Bước tiếp theo `grade(score)` yêu cầu tiền điều kiện `0 ≤ score ≤ 100` và trả về một mức đánh giá tương ứng với quy tắc đã định nghĩa.

Vì **hậu điều kiện thành công của bước đầu** bảo đảm **tiền điều kiện của bước sau**, hai bước có thể nối tiếp an toàn trên đường xử lý thành công. Nếu `parse_score` có thể trả lỗi, chương trình phải rẽ nhánh, không được gọi `grade` bằng một giá trị lỗi.

Trong logic chương trình, nguyên lý ghép tuần tự có dạng:

\[
\frac{\{P\}\ C_1\ \{R\}\qquad\{R\}\ C_2\ \{Q\}}
{\{P\}\ C_1;C_2\ \{Q\}}.
\]

Điểm thực tế cần kiểm tra là: **bước trước có thực sự bảo đảm mọi điều bước sau cần không?**

Chỉ có kiểu dữ liệu khớp nhau chưa đủ. Một hàm trả về `int` có thể sinh số `-1` để báo lỗi, trong khi hàm tiếp theo yêu cầu giá trị từ 0 đến 100. Các kiểu đại số (ví dụ `Success(value) | Error(reason)`), kiểu dữ liệu chặt hơn và bộ kiểm tra tĩnh có thể giúp làm rõ hợp đồng, nhưng không thay cho việc xác định ý nghĩa của giá trị.

## 10. Biến đặc tả thành kiểm thử

Đặc tả cho ta cơ sở để thiết kế **test case**, thay vì chỉ thử vài đầu vào tiện tay. Với tìm kiếm nhị phân, bảng kiểm tra theo hợp đồng có thể là:

| Đầu vào `a` | `target` | Điều cần kiểm tra |
| --- | ---: | --- |
| `[]` | 3 | Trả `-1`, không truy cập chỉ số ngoài mảng. |
| `[5]` | 5 | Trả `0`. |
| `[5]` | 2 | Trả `-1`. |
| `[2,4,4,7,9]` | 4 | Trả `1` **hoặc** `2`, không sửa mảng. |
| `[2,4,4,7,9]` | 6 | Trả `-1`. |
| `[-5,-1,0,8]` | -1 | Trả chỉ số `1`. |
| `[9,2,5]` | 2 | **Không thuộc tiền điều kiện**; nếu cần xử lý phải bổ sung hợp đồng. |

Test tốt kiểm tra **mệnh đề hậu điều kiện** thay vì ghim một kết quả cụ thể khi hợp đồng cho phép nhiều kết quả. Ví dụ:

```python
def check_search_contract(a: list[int], target: int) -> None:
    # Chỉ dùng cho a đã được sắp không giảm.
    original = a.copy()
    result = binary_search(a, target)

    assert a == original                         # Không thay đổi đầu vào
    if result == -1:
        assert all(value != target for value in a)
    else:
        assert 0 <= result < len(a)
        assert a[result] == target
```

Có thể chạy kiểm tra này trên nhiều danh sách sinh ngẫu nhiên **được sắp xếp trước**, với mục tiêu có trong hoặc ngoài danh sách. Đó là một dạng **kiểm thử dựa trên thuộc tính (property-based testing)**. Cách này dễ phát hiện trường hợp biên hơn so với chỉ cố định vài đáp án, nhưng việc vượt qua các phép thử **không phải chứng minh hình thức** rằng thuật toán đúng cho mọi đầu vào.

Với thao tác chuyển tiền, cần các phép thử khác:

- Thành công: số dư nguồn giảm đúng số tiền, đích tăng đúng số tiền, tổng được bảo toàn.
- Không đủ tiền hoặc đầu vào lỗi: trạng thái không đổi.
- Hai yêu cầu tranh chấp số dư: không tạo trạng thái vi phạm bất biến.
- Retry sau khi mất phản hồi: không tạo thêm giao dịch ngoài hợp đồng về định danh yêu cầu.

Các thử nghiệm đồng thời và mạng cần môi trường/thiết lập phù hợp; một test đơn vị thuần túy khó xác nhận toàn bộ cam kết đó.

## 11. Những lỗi đặc tả thường gặp

### Lỗi 1: Viết điều kiện đầu vào quá yếu

“Nhận một danh sách và tìm nhị phân” thiếu điều kiện **danh sách đã sắp**. Thuật toán có thể trả sai mà không có dấu hiệu rõ ràng. Cách khắc phục là phát biểu quan hệ thứ tự ngay trong hợp đồng.

### Lỗi 2: Viết hậu điều kiện chỉ lặp lại tên hàm

“`calculateAverage` trả về trung bình” không làm rõ có tính giá trị rỗng, dữ liệu thiếu hay trọng số không. Cách khắc phục là dùng công thức, miền hợp lệ và định nghĩa trường hợp biên.

### Lỗi 3: Không nêu điều kiện bảo toàn

“Tìm thấy dữ liệu” không có nghĩa được phép sắp xếp lại danh sách đầu vào. Cách khắc phục là bổ sung “không sửa dữ liệu đầu vào” hoặc công bố rõ thao tác có tác dụng phụ.

### Lỗi 4: Nhầm kiểm thử với chứng minh

Một nghìn ví dụ đúng chưa đảm bảo đúng với mọi đầu vào. Cách khắc phục là kết hợp kiểm thử, bất biến, lập luận về trường hợp biên và chứng minh khi mức bảo đảm cần thiết.

### Lỗi 5: Bỏ qua chấm dứt và tài nguyên

Chương trình có thể không bao giờ kết thúc, hoặc có kết quả đúng nhưng không chạy nổi với dữ liệu lớn. Cách khắc phục là nêu yêu cầu kết thúc và giới hạn hiệu năng/tài nguyên khi chúng là một phần của nhu cầu.

### Lỗi 6: Nghĩ rằng thành công ở một hàm bảo đảm thành công toàn hệ thống

Hai phép cộng trừ đúng không đảm bảo hai cập nhật cơ sở dữ liệu được lưu nguyên tử; máy chủ xử lý thành công cũng không đảm bảo khách nhận được phản hồi. Cách khắc phục là bổ sung hợp đồng ở **ranh giới cơ sở dữ liệu, tiến trình, mạng và giao diện** nơi xuất hiện rủi ro.

## 12. Quy trình thực hành viết hợp đồng

Khi nhận một bài toán mới, có thể dùng quy trình sau:

1. **Nêu mục tiêu:** kết quả cần tạo ra là gì, cho ai và có ý nghĩa thế nào?
2. **Xác định trạng thái và miền dữ liệu:** đầu vào, đơn vị, phạm vi, cách biểu diễn, dữ liệu có thể rỗng/trùng/thiếu không?
3. **Viết tiền điều kiện:** điều gì người gọi phải bảo đảm; điều gì hệ thống tự kiểm tra?
4. **Viết hậu điều kiện theo từng kết quả:** thành công, không tìm thấy, lỗi nghiệp vụ, lỗi kỹ thuật; nêu rõ phần trạng thái không được đổi.
5. **Định nghĩa bất biến:** những tính chất phải luôn được giữ ở các ranh giới đã xác định.
6. **Lựa chọn thuật toán hoặc thiết kế:** chỉ sau khi đã biết phải đáp ứng những mệnh đề nào.
7. **Lập luận về tính đúng và kết thúc:** dùng bất biến, trường hợp biên và đại lượng tiến triển khi phù hợp.
8. **Kiểm tra bằng phản ví dụ:** đầu vào rỗng, trùng, sát biên, khối lượng lớn, lỗi mạng, truy cập đồng thời.
9. **Ghi các cam kết phi chức năng:** thời gian, bộ nhớ, tính nhất quán, thời gian chờ hoặc độ mới dữ liệu nếu chúng ảnh hưởng việc chấp nhận lời giải.

Một mẫu hợp đồng ngắn có thể tái sử dụng:

```text
Tên thao tác:
Mục đích:
Đầu vào / kiểu / đơn vị:
Tiền điều kiện:
Kết quả thành công và hậu điều kiện:
Kết quả thất bại và hậu điều kiện:
Trạng thái / dữ liệu không được thay đổi:
Bất biến cần bảo toàn:
Giả định môi trường (nếu có):
Giới hạn hiệu năng / tài nguyên (nếu có):
Ví dụ biên và cách kiểm tra:
```

Không phải bài tập nhỏ nào cũng cần viết toàn bộ mẫu. Nhưng nếu bỏ một mục, nên là vì mục đó **không liên quan đến câu hỏi đang giải**, chứ không phải vì chưa nhận ra ràng buộc của bài toán.

## 13. Bài tập tự đánh giá

**Bài 1 — Tính trung bình.** Thiết kế hợp đồng cho `average(scores)`, trong đó `scores` là danh sách điểm từ 0 đến 10. Hãy xác định tiền điều kiện, hậu điều kiện và cách xử lý danh sách rỗng. Có thể chọn một trong hai cách: cấm danh sách rỗng bằng tiền điều kiện hoặc công bố kết quả lỗi khi rỗng. Chú ý đến số thực và độ chính xác mong đợi.

**Bài 2 — Tìm phần tử nhỏ nhất.** Với thuật toán duyệt danh sách để tìm giá trị nhỏ nhất, hãy viết bất biến vòng lặp cho biến lưu giá trị nhỏ nhất đã thấy. Cần tiền điều kiện nào nếu hàm chỉ trả về một số? Nếu muốn chấp nhận danh sách rỗng, thay hợp đồng thế nào?

**Bài 3 — Ghi danh sách việc cần làm.** Hàm `markDone(taskId)` có thể được gọi hai lần liên tiếp hoặc thử lại sau timeout. Thiết kế hậu điều kiện để việc đánh dấu hoàn thành không bị “đảo lại” do gửi yêu cầu trùng. Xác định hành vi khi mã công việc không tồn tại.

**Bài 4 — Kết hợp hai thao tác.** Hàm `parseAge(text)` trả về số nguyên khi phân tích thành công; hàm `allowRegistration(age)` yêu cầu tuổi nằm trong đoạn từ 0 đến 120. Điều kiện “`parseAge` trả về số nguyên” đã đủ để gọi `allowRegistration` chưa? Cần tăng cường hợp đồng của bước nào hoặc bổ sung phép kiểm tra nào?

### Gợi ý đối chiếu

- **Bài 1:** Nếu tiền điều kiện yêu cầu danh sách không rỗng, mọi điểm đều thuộc `[0,10]`; hậu điều kiện là tổng điểm chia số phần tử và không đổi danh sách. Nếu chấp nhận rỗng, nên trả một trạng thái lỗi/không có kết quả riêng thay vì chia cho 0. Đặc tả cần nói rõ sai số hoặc làm tròn nếu có.
- **Bài 2:** Sau khi xử lý `k ≥ 1` phần tử, biến `best` bằng giá trị nhỏ nhất của `k` phần tử đầu. Nếu hàm chỉ trả về một giá trị, cần danh sách không rỗng; nếu chấp nhận rỗng, có thể trả `None` hoặc kết quả lỗi được định nghĩa.
- **Bài 3:** Đánh dấu lại công việc đã hoàn thành vẫn giữ trạng thái hoàn thành; hai yêu cầu cùng định danh không được tạo các tác dụng phụ ngoài dự kiến. Trường hợp mã không tồn tại cần một kết quả lỗi được quy định.
- **Bài 4:** Chưa đủ: số nguyên có thể âm hoặc lớn hơn 120. Cần bảo đảm `0 ≤ age ≤ 120` trước lời gọi thứ hai, bằng cách làm rõ hậu điều kiện của `parseAge` trên nhánh thành công hoặc bằng kiểm tra bổ sung.

## 14. Ghi nhớ

**Tiền điều kiện** nói điều gì phải đúng *trước khi bắt đầu*; **hậu điều kiện** nói điều gì phải đúng *sau khi kết thúc theo hợp đồng*; **bất biến** giúp giải thích điều gì phải được duy trì *trong quá trình thực hiện hoặc tại các ranh giới quan sát được*. Hợp đồng tốt còn quy định những dữ liệu không được đổi, các trường hợp lỗi, và khi cần, cả giới hạn tài nguyên hoặc hành vi trong môi trường nhiều tiến trình.

Khi xây dựng một lời giải, hãy viết hợp đồng đủ rõ để người khác có thể **phát hiện một cài đặt sai** mà không cần đoán ý định người viết. Chính sự rõ ràng ấy nối tư duy tính toán và logic với việc chứng minh thuật toán, kiểm thử chương trình và vận hành hệ thống tin cậy.
