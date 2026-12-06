# Đẳng cấu đồ thị và các tính chất được bảo toàn

Trong module **Computer Science Mathematical Foundations**, đồ thị dùng để mô hình hóa mạng máy tính, quan hệ phụ thuộc, đường đi, kết nối và nhiều cấu trúc rời rạc. Hai đồ thị có thể được vẽ theo hình dạng hoặc gắn nhãn rất khác nhau nhưng vẫn mô tả cùng một cấu trúc. Khái niệm **đẳng cấu đồ thị** cho phép nhận ra khi nào hai cách biểu diễn chỉ khác tên đỉnh hoặc cách sắp xếp. Từ đó, ta hiểu được những tính chất nào luôn được bảo toàn và vì sao một vài đặc trưng giống nhau vẫn chưa đủ để kết luận hai đồ thị đẳng cấu.

## 1. Đồ thị và cách biểu diễn

Trong bài này, trước hết xét đồ thị vô hướng đơn:

```text
G = (V(G), E(G))
```

Trong đó `V(G)` là tập đỉnh và `E(G)` là tập cạnh; mỗi cạnh là một tập gồm hai đỉnh phân biệt. Đồ thị đơn không có khuyên và không có cạnh song song.

Ví dụ, đồ thị có:

```text
V(G) = {a, b, c, d}
E(G) = {{a,b}, {b,c}, {c,d}, {d,a}}
```

là một chu trình bốn đỉnh `C₄`. Ta có thể vẽ nó thành hình vuông, hình thoi hoặc một hình méo bất kỳ miễn các quan hệ kề nhau không đổi.

Đỉnh `u` và `v` **kề nhau** nếu `{u,v}∈E(G)`. Bậc `deg(u)` là số cạnh liên thuộc với `u`. Một cách mô tả đồ thị chỉ quan tâm đến quan hệ kề nhau, không phụ thuộc vị trí hình học của các đỉnh trên trang.

## 2. Định nghĩa đẳng cấu đồ thị

Hai đồ thị đơn vô hướng `G` và `H` **đẳng cấu** nếu tồn tại một song ánh:

```text
φ: V(G) → V(H)
```

sao cho với mọi `u,v∈V(G)`:

```text
{u,v} ∈ E(G)  ⇔  {φ(u),φ(v)} ∈ E(H)
```

Điều kiện này nói rằng `φ` bảo toàn và phản ánh quan hệ kề nhau: hai đỉnh kề trong `G` khi và chỉ khi ảnh của chúng kề trong `H`.

Ta viết `G ≅ H` khi hai đồ thị đẳng cấu.

Ba điểm cần nhớ:

- `φ` phải là song ánh, nên hai đồ thị có cùng số đỉnh.
- Mọi cặp đỉnh phải giữ nguyên trạng thái kề hoặc không kề.
- Tên đỉnh, vị trí, hướng xoay hoặc hình dạng hình vẽ không phải thành phần của cấu trúc đồ thị.

Đẳng cấu là phép đổi tên đỉnh một cách nhất quán. Nếu chỉ đổi tên một vài đỉnh nhưng không cập nhật các cạnh tương ứng, quan hệ kề có thể bị thay đổi và phép biến đổi không còn là đẳng cấu.

## 3. Ví dụ về hai đồ thị đẳng cấu

Xét đồ thị `G` có:

```text
V(G) = {a,b,c,d}
E(G) = {{a,b}, {b,c}, {c,d}, {d,a}}
```

và đồ thị `H` có:

```text
V(H) = {1,2,3,4}
E(H) = {{1,3}, {3,2}, {2,4}, {4,1}}
```

Xét ánh xạ:

```text
φ(a)=1
φ(b)=3
φ(c)=2
φ(d)=4
```

Ánh xạ này là song ánh. Các cạnh của `G` được chuyển thành:

```text
{a,b} ↦ {1,3}
{b,c} ↦ {3,2}
{c,d} ↦ {2,4}
{d,a} ↦ {4,1}
```

Đó chính xác là tập cạnh của `H`, nên `G ≅ H`.

Hai hình vẽ có thể trông khác nhau, nhưng mỗi đỉnh và mỗi quan hệ kề của đồ thị thứ nhất đều có một đối tượng tương ứng trong đồ thị thứ hai.

## 4. Đẳng cấu là một quan hệ tương đương

Quan hệ đẳng cấu có ba tính chất:

1. **Phản xạ:** mọi đồ thị `G` đẳng cấu với chính nó qua ánh xạ đồng nhất `φ(v)=v`.
2. **Đối xứng:** nếu `φ:V(G)→V(H)` là đẳng cấu, thì ánh xạ ngược `φ⁻¹:V(H)→V(G)` cũng là đẳng cấu.
3. **Bắc cầu:** nếu `φ:G→H` và `ψ:H→K` là các đẳng cấu, thì hợp thành `ψ∘φ:G→K` cũng là đẳng cấu.

Vì vậy, các đồ thị có thể được chia thành những lớp tương đương: mọi đồ thị trong cùng một lớp chỉ khác nhau ở cách đặt tên đỉnh hoặc biểu diễn.

Trong phân loại đồ thị, ta thường quan tâm đến lớp đẳng cấu thay vì từng đồ thị có nhãn riêng. Điều này tránh xem nhiều bản sao chỉ đổi tên đỉnh như những cấu trúc khác nhau.

## 5. Những tính chất được bảo toàn

Nếu `G ≅ H`, các đặc trưng cấu trúc dưới đây phải giống nhau. Chúng được gọi là **bất biến đẳng cấu** (isomorphism invariants).

### 5.1. Số đỉnh và số cạnh

Vì có song ánh giữa hai tập đỉnh:

```text
|V(G)| = |V(H)|
```

Ánh xạ đẳng cấu cũng tạo song ánh giữa hai tập cạnh, do mỗi cạnh `{u,v}` tương ứng duy nhất với `{φ(u),φ(v)}`. Do đó:

```text
|E(G)| = |E(H)|
```

Nếu số đỉnh hoặc số cạnh khác nhau, hai đồ thị chắc chắn không đẳng cấu.

### 5.2. Bậc đỉnh và dãy bậc

Với mỗi đỉnh `v`, đẳng cấu bảo toàn các đỉnh kề với nó. Vì vậy:

```text
deg_G(v) = deg_H(φ(v))
```

Do đó, đa tập các bậc đỉnh của hai đồ thị phải giống nhau. Khi sắp xếp bậc theo thứ tự giảm dần, ta thu được **dãy bậc** (degree sequence); hai đồ thị đẳng cấu phải có cùng dãy bậc.

Ví dụ, dãy bậc `(3,2,2,1)` khác `(2,2,2,2)`, nên hai đồ thị tương ứng không thể đẳng cấu.

### 5.3. Tính liên thông và số thành phần liên thông

Đường đi từ `u` đến `v` trong `G` được ánh xạ thành đường đi từ `φ(u)` đến `φ(v)` trong `H`. Chiều ngược lại cũng đúng vì điều kiện kề được bảo toàn theo cả hai hướng.

Vì vậy:

- `G` liên thông khi và chỉ khi `H` liên thông.
- Số thành phần liên thông của hai đồ thị bằng nhau.
- Kích thước các thành phần liên thông tương ứng được bảo toàn.

### 5.4. Chu trình và độ dài chu trình

Đẳng cấu biến một chu trình thành một chu trình có cùng độ dài. Vì vậy, số chu trình độ dài `k` và sự tồn tại của chu trình độ dài `k` được bảo toàn.

Các tính chất như có tam giác (`C₃`), có chu trình Hamilton hoặc có chu trình Euler cũng được bảo toàn. Với chu trình Hamilton, ảnh của chu trình đi qua mỗi đỉnh đúng một lần vẫn có tính chất đó trong đồ thị kia.

### 5.5. Tính hai phía và số sắc

Đồ thị hai phía (bipartite) có thể chia tập đỉnh thành hai phần sao cho mọi cạnh nối hai phần khác nhau. Ánh xạ đẳng cấu chuyển hai phần này thành một cách chia tương ứng, nên tính hai phía được bảo toàn.

Tương tự, một phép tô màu hợp lệ của `G` chuyển thành phép tô màu hợp lệ của `H` bằng cách gán cho `φ(v)` màu của `v`. Vì ánh xạ ngược cũng tồn tại, **số sắc** `χ(G)` bằng `χ(H)`.

### 5.6. Cầu, đỉnh khớp và cây

Một cạnh là **cầu** nếu xóa cạnh đó làm tăng số thành phần liên thông. Một đỉnh là **đỉnh khớp** nếu xóa đỉnh cùng các cạnh liên thuộc làm tăng số thành phần liên thông. Các định nghĩa này chỉ phụ thuộc cấu trúc kề nhau, nên đẳng cấu bảo toàn cầu và đỉnh khớp.

Đồ thị là cây khi và chỉ khi nó liên thông và không có chu trình. Vì cả hai tính chất đều được bảo toàn, tính chất cây cũng được bảo toàn.

### 5.7. Khoảng cách và đường đi ngắn nhất

Với hai đỉnh `u,v` cùng thuộc một thành phần liên thông, khoảng cách `d_G(u,v)` là độ dài đường đi ngắn nhất giữa chúng. Đẳng cấu bảo toàn độ dài mọi đường đi và có ánh xạ ngược, nên:

```text
d_G(u,v) = d_H(φ(u),φ(v))
```

Do đó đường kính và bán kính của một đồ thị liên thông, hoặc của từng thành phần liên thông, đều được bảo toàn.

### 5.8. Tính phẳng

Đồ thị phẳng (planar) nếu có thể vẽ trên mặt phẳng sao cho các cạnh chỉ gặp nhau tại đầu mút chung. Đẳng cấu chỉ đổi tên đỉnh, không thay cấu trúc, nên tính phẳng được bảo toàn.

Việc một hình vẽ cụ thể có cạnh cắt nhau không chứng minh đồ thị không phẳng; có thể tồn tại một cách vẽ khác không có giao cắt. Tính phẳng là thuộc tính của đồ thị, không phải của một bản vẽ tùy ý.

## 6. Bất biến cần thiết nhưng thường chưa đủ

Nếu hai đồ thị đẳng cấu thì mọi bất biến đẳng cấu phải giống nhau. Tuy nhiên, chiều ngược lại nói chung không đúng: hai đồ thị có thể cùng số đỉnh, số cạnh và dãy bậc nhưng vẫn không đẳng cấu.

Xét hai đồ thị trên sáu đỉnh:

- `G = C₆`, một chu trình gồm sáu đỉnh.
- `H = C₃ ⊔ C₃`, hợp rời của hai tam giác.

Cả hai đều có:

```text
|V| = 6
|E| = 6
degree sequence = (2,2,2,2,2,2)
```

Nhưng `G` liên thông, còn `H` có hai thành phần liên thông. Vì tính liên thông được bảo toàn, `G` và `H` không đẳng cấu.

Ví dụ này cho thấy dãy bậc là một phép kiểm tra hữu ích để loại trừ, nhưng không phải tiêu chuẩn đầy đủ để kết luận đẳng cấu.

## 7. Bảng tóm tắt các bất biến

| Bất biến | Điều được giữ nguyên dưới đẳng cấu |
|---|---|
| Số đỉnh | `|V|` |
| Số cạnh | `|E|` |
| Dãy bậc | Đa tập bậc của các đỉnh |
| Liên thông | Tính liên thông và số thành phần |
| Chu trình | Sự tồn tại và số lượng chu trình theo độ dài |
| Hai phía | Có hoặc không có phân hoạch hai phía |
| Số sắc | `χ(G)` |
| Cầu và đỉnh khớp | Các cạnh cầu và đỉnh khớp tương ứng |
| Cây | Tính liên thông và không có chu trình |
| Khoảng cách | Độ dài đường đi ngắn nhất tương ứng |
| Phẳng | Có hoặc không có cách vẽ phẳng |

Ta có thể dùng nhiều bất biến cùng lúc. Mỗi bất biến bổ sung thêm một cách phát hiện sự khác biệt, nhưng một tập bất biến hữu hạn được chọn tùy ý vẫn có thể không phân biệt được mọi lớp đẳng cấu.

## 8. Ma trận kề và phép hoán vị

Với đồ thị đơn có thứ tự đỉnh `v₁,...,vₙ`, **ma trận kề** `A_G` là ma trận `n×n` được xác định bởi:

```text
(A_G)ᵢⱼ = 1 nếu {vᵢ,vⱼ} ∈ E(G)
(A_G)ᵢⱼ = 0 nếu không có cạnh
```

Đối với đồ thị vô hướng đơn, ma trận kề đối xứng và đường chéo chính bằng `0`.

Hai đồ thị đơn có cùng số đỉnh đẳng cấu khi và chỉ khi tồn tại một ma trận hoán vị `P` sao cho:

```text
A_H = Pᵀ A_G P
```

Ma trận hoán vị chỉ sắp xếp lại thứ tự các hàng và cột theo cùng một phép hoán vị đỉnh. Việc dùng cùng phép hoán vị cho cả hàng và cột giữ nguyên quan hệ kề giữa từng cặp đỉnh.

Vì `P` là ma trận trực giao (`PᵀP=I`), hai ma trận kề liên hệ với nhau bằng phép đồng dạng. Do đó chúng có cùng đa tập trị riêng, hay cùng **phổ đồ thị** (graph spectrum).

Phổ đồ thị là một bất biến mạnh hơn một số đặc trưng cơ bản, nhưng phổ giống nhau vẫn chưa bảo đảm hai đồ thị đẳng cấu: tồn tại các đồ thị không đẳng cấu nhưng đồng phổ.

## 9. Ví dụ ma trận kề của một chu trình

Với chu trình `C₄` có thứ tự đỉnh `(1,2,3,4)` và cạnh `{1,2}`, `{2,3}`, `{3,4}`, `{4,1}`, ma trận kề là:

```text
A = 0 1 0 1
    1 0 1 0
    0 1 0 1
    1 0 1 0
```

Nếu đổi thứ tự đỉnh thành `(1,3,2,4)`, ma trận sẽ có hàng và cột đổi theo cùng thứ tự. Các số `0` và `1` có thể xuất hiện ở vị trí khác, nhưng đồ thị được biểu diễn vẫn là cùng một cấu trúc.

Không nên so sánh hai ma trận kề theo từng ô trước khi cho phép hoán vị đỉnh. Hai ma trận khác nhau có thể biểu diễn hai đồ thị đẳng cấu.

## 10. Tự đẳng cấu và đối xứng của đồ thị

Một **tự đẳng cấu** (automorphism) là một đẳng cấu từ đồ thị `G` đến chính nó:

```text
φ: V(G) → V(G)
```

sao cho quan hệ kề được bảo toàn. Tự đẳng cấu biểu diễn một phép đối xứng cấu trúc của đồ thị, kể cả khi hình vẽ không thể hiện đối xứng hình học rõ ràng.

Ví dụ, chu trình `C₄` có các phép quay và phép phản xạ đỉnh vẫn giữ nguyên cạnh. Một đồ thị mà mọi đỉnh có vai trò cấu trúc giống nhau có thể có nhiều tự đẳng cấu.

Tập tất cả tự đẳng cấu của `G` tạo thành một nhóm dưới phép hợp thành, gọi là nhóm tự đẳng cấu `Aut(G)`. Số phần tử của nhóm này đo số phép hoán vị đỉnh bảo toàn cấu trúc.

## 11. Cách kiểm tra hai đồ thị có thể đẳng cấu hay không

Để kiểm tra `G ≅ H`, có thể dùng quy trình loại trừ rồi tìm ánh xạ:

1. So sánh số đỉnh và số cạnh. Nếu khác nhau, kết luận không đẳng cấu.
2. So sánh dãy bậc. Nếu khác nhau, kết luận không đẳng cấu.
3. So sánh số thành phần liên thông và kích thước từng thành phần.
4. So sánh các bất biến bổ sung như số tam giác, số chu trình ngắn, tính hai phía, số sắc hoặc số đỉnh khớp.
5. Nếu chưa loại trừ được, thử xây dựng song ánh `φ` giữa các đỉnh.
6. Với mỗi cặp đỉnh, kiểm tra quan hệ kề được bảo toàn theo cả hai chiều.
7. Nếu tìm được ánh xạ thỏa định nghĩa, kết luận hai đồ thị đẳng cấu; nếu loại trừ được mọi khả năng, kết luận không đẳng cấu.

Các bước đầu thường rất rẻ và loại bỏ được nhiều cặp đồ thị. Nhưng nếu các bất biến cơ bản đều giống nhau, vẫn có thể cần một thuật toán tìm kiếm hoặc chứng minh cấu trúc.

### 11.1. Thuật toán tìm ánh xạ ở mức cơ bản

Với đồ thị nhỏ, có thể thử ghép các đỉnh có cùng bậc:

- Chọn một đỉnh `v` của `G` và một ứng viên `w` của `H` có cùng bậc.
- Gán tạm `φ(v)=w`.
- Kiểm tra quan hệ kề giữa `v` với các đỉnh đã ghép có khớp với quan hệ kề của `w` hay không.
- Tiếp tục mở rộng; nếu phát hiện mâu thuẫn thì quay lui và thử ứng viên khác.

Đây là ý tưởng của tìm kiếm quay lui. Trong thuật toán thực tế, có thể tinh chỉnh ứng viên bằng màu đỉnh, cấu trúc lân cận và các bất biến cục bộ để giảm số trường hợp cần thử.

Không nên chỉ ghép hai đỉnh cùng bậc rồi kết luận. Bậc là điều kiện cần, nhưng quan hệ giữa các lân cận cũng phải được bảo toàn.

## 12. Đẳng cấu trong đồ thị có hướng và có trọng số

Định nghĩa cần điều chỉnh theo loại đồ thị:

**Đồ thị có hướng:** ánh xạ phải bảo toàn cung có thứ tự. Nếu `(u,v)` là cung trong `G`, thì `(φ(u),φ(v))` phải là cung trong `H`, và chiều ngược lại cũng đúng. Bậc vào và bậc ra của các đỉnh tương ứng được bảo toàn.

**Đồ thị có trọng số:** nếu cạnh `{u,v}` có trọng số `w_G(u,v)`, thì cạnh tương ứng phải có cùng trọng số trong `H`:

```text
w_G(u,v) = w_H(φ(u),φ(v))
```

**Đồ thị có nhãn:** nếu đỉnh hoặc cạnh mang nhãn có ý nghĩa, ánh xạ phải bảo toàn những nhãn được xem là một phần của cấu trúc.

Vì vậy, trước khi kiểm tra đẳng cấu, phải nói rõ loại đồ thị và thông tin nào được xem là có ý nghĩa. Nếu bỏ qua trọng số hoặc nhãn trong khi bài toán yêu cầu giữ chúng, ta có thể kết luận sai.

## 13. Phân biệt đẳng cấu với các khái niệm gần gũi

- **Bằng nhau theo cách biểu diễn:** hai đồ thị có thể dùng cùng tên đỉnh và cùng danh sách cạnh. Đây là trường hợp biểu diễn trùng nhau, mạnh hơn yêu cầu đẳng cấu.
- **Đẳng cấu:** cho phép đổi tên đỉnh bằng một song ánh bảo toàn kề.
- **Đồng dạng hình học:** yêu cầu hình vẽ giữ các đặc trưng hình học như góc hoặc khoảng cách; đẳng cấu đồ thị không yêu cầu điều đó.
- **Đồ thị con:** một đồ thị có thể được tạo bằng cách lấy một phần đỉnh/cạnh của đồ thị khác; quan hệ này không đòi hỏi hai đồ thị có cùng số đỉnh.
- **Đồng phôi đồ thị:** là khái niệm liên quan đến việc chia cạnh thành các đường đi và có điều kiện khác; không đồng nghĩa với đẳng cấu.

Đẳng cấu chỉ quan tâm đến cấu trúc tổ hợp được quy định trong định nghĩa. Nó không bảo toàn vị trí tọa độ, độ dài cạnh trên hình vẽ hoặc cách bố trí trực quan.

## 14. Ứng dụng trong khoa học máy tính

**So khớp mạng và cấu hình.** Hai mạng có thể dùng mã định danh thiết bị khác nhau nhưng có cùng cấu trúc kết nối. Đẳng cấu giúp xác định chúng có cùng mẫu kết nối hay không.

**Phát hiện cấu trúc lặp.** Trong phân tích chương trình, đồ thị phụ thuộc hoặc đồ thị trạng thái có thể chứa các vùng cấu trúc tương đương dù tên nút khác nhau. Bất biến giúp nhận diện ứng viên để so sánh.

**Chuẩn hóa dữ liệu.** Khi lưu đồ thị, tên đỉnh thường là chi tiết tùy ý. Phân loại theo lớp đẳng cấu giúp tránh lưu nhiều bản sao chỉ khác cách đánh nhãn.

**Kiểm chứng mô hình.** Hai mô hình trạng thái hữu hạn có thể được so sánh cấu trúc bằng một ánh xạ bảo toàn chuyển tiếp, tương tự ý tưởng đẳng cấu đồ thị.

**Tối ưu thuật toán.** Bất biến như dãy bậc, thành phần liên thông hoặc số tam giác cho phép loại trừ nhanh nhiều cặp đồ thị trước khi chạy phép kiểm tra đẳng cấu đầy đủ.

## 15. Những lỗi thường gặp

1. **So sánh tên đỉnh:** tên đỉnh không quan trọng nếu có thể đổi tên bằng song ánh.
2. **Chỉ so sánh số đỉnh và số cạnh:** hai đại lượng bằng nhau chưa đủ để kết luận đẳng cấu.
3. **Coi dãy bậc là tiêu chuẩn đầy đủ:** hai đồ thị không đẳng cấu có thể cùng dãy bậc.
4. **Chỉ bảo toàn cạnh mà quên cặp không kề:** định nghĩa yêu cầu tương đương hai chiều `⇔`.
5. **Dùng ánh xạ không song ánh:** hai đỉnh không được ghép vào cùng một ảnh và mọi đỉnh đích phải được dùng.
6. **Nhầm hình vẽ với đồ thị:** cạnh cắt nhau trên hình không nhất thiết làm đồ thị không phẳng.
7. **So sánh ma trận kề theo đúng thứ tự hàng/cột:** cần xét phép hoán vị đỉnh đồng thời trên hàng và cột.
8. **Cho rằng cùng phổ là đẳng cấu:** phổ giống nhau vẫn có thể thuộc về hai đồ thị không đẳng cấu.
9. **Bỏ qua trọng số hoặc hướng:** với đồ thị có hướng/trọng số, các thuộc tính này phải được bảo toàn nếu chúng thuộc mô hình.
10. **Kết luận từ một vài bất biến:** bất biến khác nhau chứng minh không đẳng cấu; bất biến giống nhau chỉ giữ lại khả năng đẳng cấu.

## 16. Quy trình viết chứng minh đẳng cấu

Khi cần chứng minh hai đồ thị `G` và `H` đẳng cấu:

1. Ghi rõ tập đỉnh và tập cạnh của từng đồ thị.
2. Đề xuất một song ánh `φ:V(G)→V(H)`.
3. Kiểm tra mỗi đỉnh xuất hiện đúng một lần trong ảnh.
4. Liệt kê hoặc lập luận rằng mỗi cạnh của `G` được chuyển thành cạnh của `H`.
5. Kiểm tra chiều ngược lại: mọi cạnh của `H` tương ứng với một cạnh của `G`.
6. Kết luận quan hệ kề được bảo toàn và do đó `G≅H`.

Khi cần chứng minh không đẳng cấu:

1. Tìm một bất biến đẳng cấu.
2. Tính bất biến đó cho hai đồ thị.
3. Chỉ ra giá trị khác nhau.
4. Kết luận không tồn tại song ánh bảo toàn kề.

Chọn bất biến càng đơn giản càng tốt. Nếu các bất biến cơ bản đều giống nhau, cần tìm đặc trưng cấu trúc sâu hơn hoặc chứng minh trực tiếp.

## 17. Tự kiểm tra

1. Đẳng cấu đồ thị cần một ánh xạ có tính chất gì? Đáp án: song ánh và bảo toàn quan hệ kề theo cả hai chiều.
2. Hai đồ thị đẳng cấu có cùng số cạnh không? Có, ánh xạ đỉnh tạo ra song ánh giữa các tập cạnh.
3. Dãy bậc có phải bất biến đẳng cấu không? Có, vì bậc của từng đỉnh được bảo toàn dưới ánh xạ.
4. Hai đồ thị cùng dãy bậc có nhất thiết đẳng cấu không? Không; `C₆` và `C₃⊔C₃` cùng dãy bậc nhưng khác số thành phần liên thông.
5. Tính liên thông có được bảo toàn không? Có, vì đường đi được ánh xạ thành đường đi và ngược lại.
6. Đẳng cấu có bảo toàn tính hai phía không? Có, phân hoạch hai phía được chuyển qua song ánh.
7. Ma trận kề của hai đồ thị đẳng cấu liên hệ thế nào? Có ma trận hoán vị `P` sao cho `A_H=PᵀA_GP`.
8. Phổ đồ thị có phải bất biến không? Có; tuy nhiên cùng phổ chưa đủ để kết luận đẳng cấu.
9. Tự đẳng cấu là gì? Là đẳng cấu từ một đồ thị đến chính nó, biểu diễn đối xứng cấu trúc.
10. Nếu một bất biến của hai đồ thị khác nhau, ta kết luận gì? Hai đồ thị không đẳng cấu.

Đẳng cấu đồ thị diễn đạt chính xác ý tưởng hai đồ thị chỉ khác cách đặt tên hoặc sắp xếp đỉnh. Các bất biến như số đỉnh, số cạnh, dãy bậc, liên thông, chu trình và số sắc giúp so sánh cấu trúc, nhưng thường chỉ là điều kiện cần. Muốn kết luận hai đồ thị đẳng cấu, cần đưa ra một song ánh bảo toàn quan hệ kề; muốn bác bỏ, chỉ cần tìm một bất biến có giá trị khác nhau.
