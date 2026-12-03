# Chi phí biểu diễn một phần tử khi kích thước giá trị không cố định

Khi phân tích bộ nhớ của một mảng hoặc danh sách, ta thường bắt đầu bằng cách nhân số phần tử với kích thước của một phần tử. Cách tính này phù hợp nếu mọi phần tử có độ rộng cố định, chẳng hạn một mảng gồm các số nguyên 32 bit. Nhưng với số nguyên lớn, chuỗi, bản ghi có trường biến độ dài hoặc dữ liệu nén, hai phần tử có thể cần lượng bộ nhớ rất khác nhau.

Trong trường hợp đó, chi phí biểu diễn một phần tử phụ thuộc vào chính giá trị được lưu và cách mã hóa nó. Ta cần tính độ dài payload, thông tin mô tả ranh giới hoặc độ dài, cùng overhead của cấu trúc lưu trữ và cấp phát. Vì thế, chỉ biết số phần tử `n` thường chưa đủ để mô tả chính xác không gian cần dùng.

Bài học này thuộc phần Không gian và cấp phát của học phần phân tích thuật toán. Nó kết nối mô hình chi phí bit với phân tích không gian phụ trợ, giúp chọn đúng tham số kích thước khi dữ liệu chứa các giá trị có độ dài thay đổi.

## 1. Phần tử không phải lúc nào cũng có kích thước cố định

Với kiểu dữ liệu có độ rộng cố định, mỗi phần tử chiếm cùng một số bit trong mô hình lưu trữ đã chọn. Ví dụ, nếu mỗi số nguyên dùng 32 bit, một mảng `n` phần tử cần:

\[
S(n)=32n\text{ bit}=4n\text{ byte}.
\]

Với kiểu dữ liệu có độ dài thay đổi, lượng dữ liệu cần lưu phụ thuộc vào từng giá trị:

- Số nguyên lớn có thể cần ít bit khi giá trị nhỏ và nhiều bit khi giá trị lớn.
- Chuỗi có độ dài thay đổi theo số ký hiệu và cách mã hóa.
- Một bản ghi có thể chứa tên, mô tả, danh sách hoặc trường nhị phân có kích thước không cố định.
- Một số dữ liệu nén có thể dùng ít bit cho giá trị thường gặp và nhiều bit cho giá trị hiếm.

Gọi `ℓᵢ` là số bit của payload phần tử thứ `i`. Với `n` phần tử, tổng payload là:

\[
L=\sum_{i=1}^{n}\ell_i.
\]

Nếu các phần tử có độ dài khác nhau, `L` phản ánh lượng nội dung cần lưu tốt hơn biểu thức `n × kích thước phần tử` với một kích thước giả định duy nhất.

## 2. Một phần tử thường gồm payload và overhead

Chi phí biểu diễn một phần tử không chỉ gồm các bit mang giá trị. Hệ thống còn có thể cần lưu thông tin để biết phần tử bắt đầu ở đâu, kết thúc ở đâu, dài bao nhiêu và được diễn giải theo kiểu nào.

Có thể phân tách khái niệm như sau:

\[
S_i= P_i+F_i+M_i,
\]

trong đó:

- `Pᵢ` là payload: bit hoặc byte trực tiếp mã hóa giá trị.
- `Fᵢ` là framing: thông tin xác định ranh giới, độ dài hoặc cách phân tách trường.
- `Mᵢ` là metadata và overhead lưu trữ: thẻ kiểu, con trỏ, header đối tượng, căn chỉnh hoặc thông tin quản lý bộ nhớ.

Đây là cách phân loại để lập mô hình. Một định dạng cụ thể có thể gộp các thành phần này hoặc không cần một số thành phần nào. Ví dụ, mảng byte có độ dài đã biết không cần lưu dấu phân cách sau từng byte; một danh sách chuỗi có thể cần độ dài từng chuỗi hoặc một bảng offset.

Với cả tập dữ liệu, ta có thể mô tả:

\[
S_{\text{total}}
=\sum_{i=1}^{n}(P_i+F_i+M_i)+M_{\text{container}},
\]

trong đó `M_container` là metadata của mảng, danh sách, bảng offset hoặc cấu trúc bao ngoài. Khi phân tích thực tế, cần tránh cộng trùng metadata đã nằm trong payload hoặc trong cấu trúc chứa.

## 3. Biểu diễn số nguyên có độ dài thay đổi

Với số nguyên không âm `x`, độ dài biểu diễn nhị phân chuẩn là:

\[
b(x)=
\begin{cases}
1, & x=0,\\
\lfloor\log_2 x\rfloor+1, & x>0.
\end{cases}
\]

Ví dụ:

| Giá trị | Dạng nhị phân | Số bit |
| --- | --- | ---: |
| `0` | `0` | 1 |
| `5` | `101` | 3 |
| `15` | `1111` | 4 |
| `256` | `100000000` | 9 |

Nếu lưu `n` số nguyên bằng biểu diễn độ dài biến đổi, tổng payload là:

\[
L=\sum_{i=1}^{n}b(x_i).
\]

Nếu mỗi phần tử còn có một header độ dài cố định `h` bit, tổng bộ nhớ theo mô hình bit là:

\[
S(n)=\sum_{i=1}^{n}(b(x_i)+h)
=L+nh.
\]

Nếu header có độ dài phụ thuộc số bit cần để mã hóa độ dài, phải cộng chi phí header tương ứng thay vì xem `h` là hằng số.

### Số nguyên độ chính xác tùy ý

Một số nguyên độ chính xác tùy ý có thể vượt quá độ rộng của một từ máy. Nếu từ máy có `w` bit, số nguyên dài `b` bit cần khoảng:

\[
\left\lceil\frac{b}{w}\right\rceil
\]

từ để lưu các limb (nhóm bit), cộng dấu, độ dài và metadata của thư viện. Với `w` cố định, payload vẫn có không gian `Θ(b)` bit.

Do đó, một biến số nguyên duy nhất không nhất thiết có bộ nhớ `O(1)` theo mô hình bit. Nó chỉ có thể được tính `O(1)` từ máy nếu giá trị luôn nằm trong một từ có độ rộng cố định.

Với số nguyên có dấu, cách biểu diễn có thể dùng bit dấu, bù hai ở độ rộng cố định hoặc dạng dấu cộng độ lớn trong thư viện số lớn. Cần xác định mô hình mã hóa cụ thể; về bậc tiệm cận, một bit dấu không làm thay đổi kết luận `Θ(b)`.

## 4. Biểu diễn chuỗi và văn bản

Với chuỗi `s`, kích thước biểu diễn phụ thuộc số ký hiệu và bảng mã. Gọi `bytes(s)` là số byte cần để mã hóa chuỗi. Với một tập `n` chuỗi `s₁, ..., sₙ`, tổng payload là:

\[
L=\sum_{i=1}^{n}\operatorname{bytes}(s_i).
\]

Không nên mặc định một ký tự luôn bằng một byte. Trong UTF-8, các điểm mã Unicode có thể chiếm số byte khác nhau. Một chuỗi có `m` điểm mã có thể cần nhiều hơn `m` byte; số byte chính xác phụ thuộc nội dung.

Ngoài payload, định dạng có thể cần lưu độ dài chuỗi, vị trí bắt đầu hoặc dấu phân cách. Ví dụ, một mảng chuỗi có thể được biểu diễn theo hai cách:

- Mỗi chuỗi được lưu thành một đối tượng riêng, kèm header độ dài và một tham chiếu trong mảng.
- Toàn bộ nội dung được nối vào một vùng byte liên tục, kèm mảng offset hoặc độ dài để xác định từng chuỗi.

Hai cách đều cần lưu nội dung `L` byte, nhưng overhead và đặc điểm truy cập khác nhau. Nếu có một từ máy cho mỗi độ dài hoặc offset, metadata có thể là `Θ(n)` từ máy.

## 5. Hai cách tổ chức dữ liệu biến độ dài

### Lưu trực tiếp trong vùng liên tục

Một định dạng có thể nối payload của các phần tử thành một dãy liên tục và lưu offset hoặc độ dài để xác định ranh giới:

```text
payload:  [value_1 bytes][value_2 bytes][value_3 bytes]...
offsets:  [0, start_2, start_3, ...]
lengths:  [len_1, len_2, len_3, ...]
```

Nếu offset và độ dài mỗi phần tử dùng một từ máy, không gian là xấp xỉ `L` byte payload cộng `O(n)` từ metadata. Vùng liên tục thường có tính cục bộ bộ nhớ tốt và ít đối tượng cấp phát riêng.

### Lưu mỗi phần tử thành một đối tượng

Một mảng có thể chứa `n` con trỏ đến các đối tượng riêng trên heap. Mỗi đối tượng lưu payload và header riêng:

```text
array: [ptr_1, ptr_2, ptr_3, ...]
          |      |      |
          v      v      v
        object object object
        header header header
        bytes  bytes  bytes
```

Không gian lúc này gồm payload, `n` tham chiếu, header từng đối tượng và phần căn chỉnh của bộ cấp phát. Nếu overhead mỗi đối tượng bị chặn bởi một hằng số, tổng overhead vẫn là `O(n)` từ máy, nhưng hệ số có thể đáng kể với nhiều phần tử nhỏ.

| Đặc điểm | Vùng liên tục kèm offset | Đối tượng riêng trên heap |
| --- | --- | --- |
| Payload | Nối trong một vùng | Phân tán theo từng đối tượng |
| Metadata | Offset/độ dài trong bảng | Tham chiếu và header từng đối tượng |
| Cấp phát | Có thể cấp phát một hoặc vài vùng lớn | Thường có nhiều lần cấp phát |
| Truy cập tuần tự | Thường có tính cục bộ tốt | Có thể phân tán hơn |
| Chi phí quản lý | Ít đối tượng riêng | Có thể có overhead cấp phát và thu hồi cao hơn |

Đây là các đặc điểm phổ biến, không phải bảo đảm của mọi ngôn ngữ hoặc bộ cấp phát. Khi phân tích thuật toán trừu tượng, ta có thể mô hình hóa overhead theo một hằng số trên mỗi phần tử; khi đo trên hệ thống thật, cần xem cấu trúc và bộ cấp phát cụ thể.

## 6. Tổng không gian của tập giá trị biến độ dài

Giả sử mỗi phần tử có payload `ℓᵢ` bit và metadata có tối đa `c` bit cố định. Khi đó:

\[
S(n)=\sum_{i=1}^{n}(\ell_i+c)
=\sum_{i=1}^{n}\ell_i+cn.
\]

Đặt `L = Σℓᵢ`, ta có:

\[
\boxed{S(n)=\Theta(L+n)}
\]

nếu mỗi phần tử đều cần một overhead cố định và không có vùng nhớ dùng chung lớn hơn. Nếu `L` đã lớn hơn `n` nhiều lần, payload chi phối; nếu các giá trị rất nhỏ, overhead trên mỗi phần tử có thể chi phối.

Nếu metadata của phần tử `i` có kích thước `O(log ℓᵢ)` bit để mã hóa độ dài, một mô hình khác là:

\[
S(n)=O\left(\sum_{i=1}^{n}(\ell_i+\log(\ell_i+1))+n\right).
\]

Biểu thức cụ thể phụ thuộc định dạng. Ví dụ, nếu độ dài được lưu trong một từ máy cố định thì metadata là `O(nw)` bit, với `w` là số bit mỗi từ.

### Ví dụ tính tổng kích thước

Giả sử một danh sách chứa ba số nguyên lớn có payload lần lượt là `8`, `1.024` và `1.000.000` bit. Tổng payload là:

\[
L=8+1.024+1.000.000=1.001.032\text{ bit}.
\]

Nếu mỗi phần tử có thêm một header 32 bit, overhead header là `96` bit và tổng là `1.001.128` bit, chưa tính metadata của container hoặc căn chỉnh bộ nhớ. Số phần tử chỉ là `3`, nhưng bộ nhớ chủ yếu do số bit của giá trị lớn nhất quyết định.

## 7. Vì sao chỉ dùng n có thể gây sai lệch?

Hai tập dữ liệu cùng có `n` phần tử có thể cần lượng bộ nhớ khác nhau rất lớn. Ví dụ, một mảng có `n` số nguyên nhỏ, mỗi số chỉ cần vài bit, có thể nhỏ hơn nhiều so với một mảng có `n` số nguyên lớn, mỗi số có hàng nghìn bit.

Với các phần tử biến độ dài, nên sử dụng thêm một hoặc nhiều tham số:

- `n`: số phần tử.
- `L`: tổng độ dài payload của mọi phần tử, tính bằng bit hoặc byte.
- `ℓ_max`: độ dài lớn nhất của một phần tử.
- `ℓ_avg = L/n`: độ dài trung bình nếu `n > 0`.
- `w`: độ rộng từ máy nếu cần đổi giữa bit và từ.

Khi có overhead cố định trên mỗi phần tử, không gian thường được biểu diễn bằng `Θ(n + L)` theo đơn vị tương thích. Nếu mọi phần tử có độ dài tối đa `B` và `B` là hằng số độc lập với `n`, ta có `L = O(n)` và tổng không gian là `O(n)`. Nếu `B` tăng theo đầu vào, cần giữ `B` hoặc `L` trong phân tích.

## 8. Chi phí biểu diễn ảnh hưởng đến thời gian xử lý

Độ dài giá trị không chỉ ảnh hưởng bộ nhớ. Nhiều phép toán phải đọc hoặc xử lý một phần đáng kể của biểu diễn:

- So sánh hai số nguyên lớn có thể cần xem các bit hoặc limb sau khi kiểm tra dấu và độ dài.
- Cộng hai số nguyên `b` bit thường cần `O(b)` thao tác bit.
- Nhân hai số nguyên lớn phụ thuộc thuật toán nhân; cách phổ thông có cận `O(b²)` với hai toán hạng dài khoảng `b` bit.
- So sánh hai chuỗi có thể dừng ở ký hiệu khác nhau đầu tiên, nhưng trường hợp xấu nhất cần xem một đoạn dài tỷ lệ với độ dài tiền tố chung.
- Sao chép hoặc ghi một giá trị cần thời gian ít nhất tỷ lệ với lượng dữ liệu phải chuyển.

Vì vậy, khi phân tích thuật toán xử lý các giá trị biến độ dài, không nên chỉ đếm số lần gọi phép toán. Cần kết hợp số lần thực hiện với độ dài toán hạng của từng lần.

## 9. Cấp phát, căn chỉnh và dung lượng dự trữ

Trong triển khai, bộ nhớ được cấp phát có thể lớn hơn số bit payload. Một số nguyên nhân thường gặp:

- **Header đối tượng:** lưu kiểu, độ dài, trạng thái hoặc thông tin quản lý.
- **Con trỏ/tham chiếu:** liên kết container với đối tượng được lưu riêng.
- **Căn chỉnh:** bộ cấp phát làm tròn kích thước để đáp ứng yêu cầu căn chỉnh.
- **Dung lượng dự trữ:** mảng động có capacity lớn hơn số phần tử đang chứa.
- **Phân mảnh:** các khối trống có thể không ghép được thành vùng đủ lớn cho yêu cầu tiếp theo.

Với một overhead bị chặn bởi hằng số trên mỗi đối tượng, mô hình tiệm cận của `n` đối tượng vẫn thường có dạng payload cộng `O(n)` metadata. Tuy nhiên, bộ nhớ thực tế có thể khác đáng kể do kích thước header, quy tắc căn chỉnh và chính sách cấp phát. Phân tích lý thuyết nên nêu rõ có tính các khoản này hay không; đo thực nghiệm nên đo bộ nhớ của tiến trình theo đúng môi trường triển khai.

Đối với mảng động, cần phân biệt:

- `size`: số phần tử hiện đang chứa.
- `capacity`: số phần tử có thể chứa trước khi phải cấp phát lại.

Nếu mỗi phần tử có payload biến độ dài và được lưu trong các đối tượng riêng, capacity của mảng tham chiếu chỉ mô tả vùng chứa tham chiếu; nó không mô tả tổng payload của các đối tượng. Cần tính cả hai phần.

## 10. Ví dụ: danh sách các chuỗi có độ dài khác nhau

Giả sử một ứng dụng lưu `n` tên tệp. Tên thứ `i` cần `ℓᵢ` byte theo mã hóa được chọn. Gọi `L = Σℓᵢ` là tổng số byte nội dung.

Nếu lưu nội dung liên tục và có một offset 64 bit cho mỗi chuỗi, bộ nhớ xấp xỉ:

\[
S_{\text{flat}}=L+8n+O(1)\text{ byte}.
\]

Nếu lưu mỗi chuỗi thành đối tượng riêng, mảng tham chiếu 64 bit cần khoảng `8n` byte, cộng payload, header đối tượng và căn chỉnh:

\[
S_{\text{objects}}=L+8n+\sum_{i=1}^{n}h_i+\text{padding},
\]

trong đó `hᵢ` là header của đối tượng thứ `i`. Nếu header và padding mỗi đối tượng được chặn bởi hằng số, bậc tổng thể là `Θ(L+n)` byte. Nhưng khi `n` rất lớn và các chuỗi rất ngắn, metadata có thể chiếm tỷ lệ đáng kể trong tổng bộ nhớ.

Đây là lý do một hệ thống lưu hàng triệu chuỗi ngắn có thể tiêu tốn nhiều RAM hơn ước tính chỉ bằng cách cộng số byte của nội dung.

## 11. Quy trình phân tích chi phí biểu diễn

Khi làm việc với một cấu trúc dữ liệu có phần tử biến độ dài, hãy tiến hành theo các bước:

1. Xác định cách mã hóa giá trị: số nguyên nhị phân, UTF-8, chuỗi byte, định dạng nén hay cấu trúc riêng.
2. Chọn đơn vị đo nhất quán: bit, byte hoặc từ máy.
3. Đặt `ℓᵢ` là độ dài payload của từng phần tử và tính tổng `L = Σℓᵢ`.
4. Liệt kê framing và metadata: độ dài, offset, dấu phân cách, thẻ kiểu, tham chiếu hoặc header.
5. Xác định cách tổ chức: vùng liên tục, mảng các tham chiếu hay đối tượng riêng.
6. Tính dung lượng dự trữ, căn chỉnh và overhead cấp phát nếu mô hình yêu cầu.
7. Theo dõi bộ nhớ sống đồng thời để tìm không gian cực đại.
8. Khi phân tích thời gian, kết hợp số lần thao tác với độ dài toán hạng hoặc chuỗi mà thao tác phải xử lý.
9. Trình bày kết quả theo `n`, `L`, `ℓ_max` hoặc các tham số phù hợp, không chỉ theo số phần tử.

```mermaid
flowchart TD
    A[Xác định kiểu giá trị và mã hóa] --> B[Đo payload từng phần tử ℓᵢ]
    B --> C[Tính tổng payload L]
    C --> D[Thêm framing và metadata]
    D --> E[Xét container, cấp phát và căn chỉnh]
    E --> F[Tính bộ nhớ cực đại]
    F --> G[Phân tích thao tác theo độ dài giá trị]
    G --> H[Viết cận theo n và L]
```

## 12. Những lỗi thường gặp

- **Nhân `n` với một kích thước cố định khi phần tử biến độ dài:** cần tính tổng độ dài thực tế hoặc dùng một cận trên đã được đặc tả.
- **Chỉ tính payload:** framing, độ dài, con trỏ, header và căn chỉnh có thể tạo overhead đáng kể.
- **Đồng nhất ký tự với byte:** các bảng mã như UTF-8 có độ dài mã hóa thay đổi theo điểm mã.
- **Đếm số biến thay vì kích thước biểu diễn:** một biến số nguyên lớn có thể chiếm hàng nghìn hoặc hàng triệu bit.
- **Bỏ qua cấu trúc chứa:** mảng tham chiếu, bảng offset và header đối tượng cũng cần bộ nhớ.
- **Nhầm size với capacity:** vùng chứa có thể dự trữ nhiều chỗ hơn số phần tử hiện tại.
- **Bỏ qua thời gian xử lý theo độ dài:** một phép so sánh hoặc phép cộng không luôn có chi phí hằng số khi giá trị có kích thước không giới hạn.
- **Không nêu mô hình:** cận theo bit, byte và từ máy có thể khác nhau nếu độ rộng từ hoặc giới hạn giá trị thay đổi.

## 13. Danh sách kiểm tra

Trước khi kết luận chi phí biểu diễn của một tập phần tử biến độ dài, hãy tự hỏi:

- Mỗi phần tử được mã hóa bằng định dạng nào?
- Độ dài payload của phần tử `i` là bao nhiêu bit hoặc byte?
- Tổng độ dài `L` và số phần tử `n` đã được phân biệt chưa?
- Có cần lưu độ dài, offset, dấu phân cách hoặc thẻ kiểu không?
- Các giá trị nằm inline, trong một vùng liên tục hay ở các đối tượng riêng?
- Có con trỏ, header, padding hoặc capacity dự trữ không?
- Đang đo payload, tổng không gian hay không gian phụ trợ?
- Các phép toán có chi phí phụ thuộc độ dài toán hạng không?
- Kết quả đã nêu rõ mô hình bit, byte hay từ máy chưa?

Khi kích thước giá trị không cố định, chi phí của một phần tử phải được xác định từ biểu diễn thực tế của nó và phần thông tin phụ trợ cần để quản lý biểu diễn đó. Dùng cả số phần tử `n` và tổng độ dài payload `L` giúp mô tả đúng hơn bộ nhớ cần thiết, đồng thời tạo cơ sở để phân tích thời gian xử lý các giá trị lớn hoặc chuỗi dài.
