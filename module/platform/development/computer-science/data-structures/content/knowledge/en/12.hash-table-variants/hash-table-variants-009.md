# Băm nhất quán khi phân chia khóa giữa các nút lưu trữ

Một dịch vụ lưu dữ liệu có ba máy chủ `A`, `B` và `C`. Ứng dụng cần quyết định **khóa `user:42` sẽ được lưu ở máy nào**. Nếu chia khóa bằng công thức đơn giản `hash(key) % 3`, việc thêm máy chủ thứ tư làm công thức chuyển thành `hash(key) % 4`. Rất nhiều khóa lập tức được ánh xạ đến máy khác; hệ thống có thể phải chuyển một lượng dữ liệu lớn, ngay cả khi máy mới chỉ bổ sung một phần năng lực lưu trữ.

**Băm nhất quán (*consistent hashing*)** giải quyết một phần quan trọng của vấn đề: khi tập nút thay đổi, cố gắng giữ nguyên ánh xạ của **phần lớn khóa**, chỉ phân công lại những vùng khóa thực sự bị ảnh hưởng. Phương pháp này được dùng như một chiến lược **phân vùng và định tuyến** trong hệ thống lưu trữ phân tán, bộ nhớ đệm và dịch vụ được mở rộng theo số nút.

Bài thuộc chương **Biến thể bảng băm** trong học phần cấu trúc dữ liệu. Ta sẽ kết nối hàm băm với **thứ tự vòng**, thao tác tìm kiếm, bất biến khi thành viên thay đổi, độ phức tạp thời gian/bộ nhớ và các lựa chọn khác như modulo, phân vùng theo khoảng, băm rendezvous hoặc cây/bảng định tuyến.

> **Phân biệt từ đầu:** bảng băm trong một tiến trình ánh xạ khóa tới bucket/ô trong bộ nhớ; consistent hashing ở bài này ánh xạ khóa tới **nút lưu trữ hoặc phân vùng logic**. Hai lớp có thể cùng dùng hash, nhưng có mục đích, bất biến và chi phí khác nhau.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích vì sao `hash(key) % N` gây thay đổi ánh xạ trên diện rộng khi số nút `N` thay đổi.
2. Vẽ vòng băm, đặt token của nút và vị trí của khóa trên cùng không gian hash, rồi tìm **nút đầu tiên theo chiều kim đồng hồ**.
3. Chứng minh phạm vi khóa được chuyển khi **thêm** hoặc **loại bỏ** một nút.
4. Phân biệt phần khóa di chuyển **kỳ vọng** với phân bố tải thực tế và ảnh hưởng của **virtual node**.
5. Giải thích sự khác nhau giữa nút vật lý, token ảo, chủ sở hữu chính và các bản sao.
6. Cài đặt một vòng consistent hashing xác định bằng Python, tra cứu bằng tìm kiếm nhị phân và mô phỏng thay đổi thành viên.
7. Phân tích thời gian tìm chủ sở hữu, chi phí cập nhật vòng, chi phí chuyển dữ liệu và các giới hạn về an toàn dữ liệu.

## 1. Bài toán cơ bản: ánh xạ khóa vào một tập nút

Giả sử mỗi khóa `k` được một hàm băm ổn định chuyển thành số nguyên `h(k)`. Hệ thống có `N` nút lưu trữ được gắn số `0,1,\ldots,N-1`.

Một phương án đơn giản là:

\[
\operatorname{owner}(k)=h(k)\bmod N.
\]

Với `N=3`, các chỉ số hợp lệ là `0, 1, 2`. Khi có thêm một nút, `N=4`, các chỉ số là `0, 1, 2, 3`.

| Mã băm `h(k)` | `h(k) % 3` | `h(k) % 4` | Có đổi chủ sở hữu số hiệu không? |
|---:|---:|---:|---|
| 0 | 0 | 0 | Không |
| 1 | 1 | 1 | Không |
| 2 | 2 | 2 | Không |
| 3 | 0 | 3 | Có |
| 4 | 1 | 0 | Có |
| 5 | 2 | 1 | Có |
| 6 | 0 | 2 | Có |
| 7 | 1 | 3 | Có |
| 8 | 2 | 0 | Có |
| 9 | 0 | 1 | Có |
| 10 | 1 | 2 | Có |
| 11 | 2 | 3 | Có |

Nếu `h(k)` phân bố đều trên các lớp dư của `N(N+1)` và các số hiệu nút cũ được giữ nguyên, tỷ lệ khóa **giữ cùng chỉ số** khi tăng từ `N` lên `N+1` bằng `1/(N+1)`; tỷ lệ **đổi chỉ số** bằng `N/(N+1)`. Với `N=3`, khoảng **75%** khóa đổi chủ theo mô hình modulo này.

Lý do là `h % N` và `h % (N+1)` chỉ bằng nhau tại những phần dư trùng nhau; khi thay mẫu số, các ranh giới chia khóa toàn cục đều thay đổi.

**Đây là vấn đề lớn của modulo trực tiếp:** hệ thống chỉ thêm một nút nhưng có thể phải chuyển hầu hết khóa giữa các nút cũ. Trong hệ thống có nhiều terabyte dữ liệu hoặc cache lớn, chi phí mạng, I/O và thời gian khôi phục tính ổn định có thể rất cao.

Một số hệ thống dùng **số lượng phân vùng logic cố định** rồi gán phân vùng đó cho nút vật lý. Cách này cũng có thể tránh ánh xạ lại toàn bộ khóa khi thay máy chủ. Consistent hashing là **một** giải pháp thiết kế, không phải cách duy nhất.

## 2. Ý tưởng: đặt cả khóa và nút trên một vòng băm

Chọn một miền số băm tuần hoàn, chẳng hạn `0..99` để minh họa hoặc `0..2^{256}-1` khi dùng SHA-256. Hai đầu của miền được xem là nối với nhau thành **một vòng**.

- Mỗi **nút lưu trữ** có một vị trí/token trên vòng, thường tạo bằng `hash(node_id)`.
- Mỗi **khóa dữ liệu** có một vị trí riêng, tạo bằng `hash(key)`.
- **Nút chủ sở hữu chính** của khóa là nút có token đầu tiên gặp được khi đi **theo chiều kim đồng hồ** từ vị trí của khóa, tính cả token ở đúng vị trí đó.
- Nếu đi quá vị trí lớn nhất mà chưa gặp token, ta **quay vòng về token nhỏ nhất**.

Các token của nút và vị trí của khóa phải dùng **cùng một không gian tọa độ số** và quy tắc hash ổn định giữa các thành viên. Định danh nút không nhất thiết được băm giống hệt chuỗi khóa: có thể dùng tiền tố tách miền `node:` và `key:` để tránh trùng loại định danh; quan trọng là cả hai cho ra tọa độ trong cùng miền.

### Ví dụ với không gian 0..99

Ba token nút:

```text
A ở tọa độ 10
B ở tọa độ 40
C ở tọa độ 75
```

Các khoảng khóa được phục vụ theo chiều kim đồng hồ:

```text
                 ... 0 ... 10 ... 40 ... 75 ... 99 ...
                      ^     ^     ^     ^
                  quay vòng A     B     C

A sở hữu:  (75, 99] ∪ [0, 10]
B sở hữu:  (10, 40]
C sở hữu:  (40, 75]

Điểm 0..99 là vòng: sau 99 lại trở về 0.
```

Ký hiệu khoảng `(u,v]` nghĩa là **bỏ điểm u nhưng lấy điểm v** khi đi trên vòng. Với khoảng quấn qua 0, ta diễn đạt thành hai đoạn như trên.

| Khóa giả định | Vị trí `h(key)` | Token đầu tiên theo chiều kim đồng hồ | Chủ sở hữu |
|---|---:|---:|---|
| `k1` | 3 | 10 | A |
| `k2` | 25 | 40 | B |
| `k3` | 58 | 75 | C |
| `k4` | 90 | 10 sau khi quấn vòng | A |
| `k5` | 40 | 40, trùng token | B |

**Lưu ý:** bảng này sử dụng tọa độ hash do bài toán **cho sẵn để minh họa**. Không được suy ra các số 3, 25, 58, 90 là kết quả hash mặc định của các chuỗi `k1`, `k2`, v.v.

### Bất biến ánh xạ

Với tập token được sắp xếp `t_0<t_1<\cdots<t_{V-1}`, chủ sở hữu của một khóa ở `x=h(k)` là token nhỏ nhất thỏa `t_i\ge x`; nếu không có, chọn `t_0`:

\[
j=\operatorname{lower\_bound}(\{t_0,\ldots,t_{V-1}\}, x),
\qquad
\operatorname{owner}(k)=
\begin{cases}
\text{node}(t_j), & j<V,\\
\text{node}(t_0), & j=V.
\end{cases}
\]

Đây chính là một thao tác **tìm cận dưới (lower bound)** trong mảng token đã sắp xếp. Vì có thứ tự, ta có thể dùng **tìm kiếm nhị phân O(log V)** thay vì quét toàn bộ vòng.

## 3. Thêm một nút: chỉ một khoảng khóa đổi chủ

Tiếp tục ví dụ `A=10`, `B=40`, `C=75`. Thêm nút `D` với token `60`, nằm giữa `B` và `C`.

```text
Trước:
A(10) ---- B(40) ---------------- C(75) ---- vòng về A

Sau:
A(10) ---- B(40) ---- D(60) ---- C(75) ---- vòng về A
```

Trước khi có D, C sở hữu khoảng `(40,75]`. Sau khi thêm D:

- **D sở hữu `(40,60]`**, lấy lại đúng vùng này từ C.
- **C sở hữu `(60,75]`**.
- A và B vẫn sở hữu các khoảng cũ.

| Vị trí khóa | Chủ sở hữu trước thêm D | Chủ sở hữu sau thêm D | Có chuyển? |
|---:|---|---|---|
| 3 | A | A | Không |
| 25 | B | B | Không |
| 58 | C | **D** | Có |
| 68 | C | C | Không |
| 90 | A | A | Không |

**Bất biến dịch chuyển tối thiểu (đối với một token mới):** thêm token D ở giữa B và C chỉ thay đổi chủ sở hữu các khóa nằm trong **khoảng từ ngay sau B đến D**. Những khóa ngoài khoảng đó không bị đổi ánh xạ.

Nếu thêm nút tại vị trí nhỏ nhất hoặc lớn nhất, quy tắc vẫn đúng vì vòng có đoạn quấn qua điểm 0.

### Tại sao đúng?

Xét một khóa `x` nằm ngoài `(B,D]`. Trước và sau khi thêm D, token đầu tiên theo chiều kim đồng hồ từ `x` vẫn là một token cũ. Chỉ những khóa trong `(B,D]` mới gặp D **trước khi** gặp C. Do đó, chúng đổi từ C sang D.

Không có thao tác chuyển dữ liệu giữa hai nút cũ không liên quan chỉ vì thêm D. Đây là khác biệt cốt lõi so với `hash(key) % N`.

**Phân biệt:** thay đổi **kết quả định tuyến** là bước logic. Các byte dữ liệu **không tự di chuyển** theo hàm hash; phải có quy trình sao chép, đối soát, thay đổi định tuyến và dọn bản cũ phù hợp để thực sự chuyển sở hữu.

## 4. Rút một nút: khoảng của nút đó được chuyển cho nút kế tiếp

Xét vòng ban đầu chưa thêm D: `A=10`, `B=40`, `C=75`.

Nếu B rời hệ thống, phần khóa B từng sở hữu là `(10,40]` sẽ được **chuyển quyền sở hữu chính sang C**, nút kế tiếp theo chiều kim đồng hồ:

```text
Trước khi rút B:
A(10) ---- B(40) ---- C(75) ---- vòng về A

Sau khi rút B:
A(10) --------------- C(75) ---- vòng về A

Những khóa thuộc (10,40] trước đây đi tới B, nay đi tới C.
```

Nếu đã thêm D ở vị trí 60 **trước khi** rút B, nút kế tiếp sau B sẽ là **D**, không còn là C. Điều quyết định đích nhận là **cấu hình vòng tại thời điểm thay đổi**, không phải danh sách cố định các nút.

### Hai tình huống rất khác về an toàn dữ liệu

- **Rút nút có kế hoạch:** hệ thống có thể chuyển hoặc sao chép dữ liệu, xác minh hoàn tất, rồi ngừng định tuyến đến nút cũ.
- **Nút chết đột ngột:** vòng có thể tính ra chủ sở hữu mới, nhưng nếu dữ liệu chỉ có ở nút vừa mất thì dữ liệu **không tự xuất hiện** ở nút kế tiếp. Muốn tiếp tục đọc, cần bản sao, bản lưu bền vững hoặc cơ chế phục hồi khác.

Consistent hashing giải quyết **ai nên chịu trách nhiệm với khóa**, không tự giải quyết **dữ liệu có sẵn ở đâu**, **mất dữ liệu**, **nhất quán giữa các bản sao** hoặc **phát hiện lỗi**.

## 5. Bao nhiêu khóa phải chuyển? Phân tích kỳ vọng

Giả sử có `N` nút, mỗi nút được đặt vào một vị trí độc lập và phân phối đều trên vòng; các khóa cũng phân phối đều trong không gian băm.

Khi **thêm nút thứ N+1**, vòng có N+1 khoảng thuộc các token. Do tính đối xứng của các vị trí ngẫu nhiên, độ dài kỳ vọng của khoảng do **nút mới** sở hữu là:

\[
\mathbb{E}[\text{tỷ lệ khóa chuyển sang nút mới}]
=\frac{1}{N+1}.
\]

Với `K` khóa đủ nhiều và phân phối đều, số khóa cần chuyển đến nút mới có kỳ vọng gần:

\[
\mathbb{E}[M_{\text{add}}]=\frac{K}{N+1}.
\]

Khi **rút một trong N nút** dưới mô hình đối xứng tương tự, tỷ lệ khóa mà nút bị rút từng sở hữu có kỳ vọng:

\[
\mathbb{E}[\text{tỷ lệ khóa đổi chủ do rút một nút}]
=\frac1N.
\]

Ví dụ `K=1.000.000` khóa và `N=9` nút có trọng số như nhau:

- Thêm nút thứ 10: **kỳ vọng** khoảng 100.000 khóa đổi chủ chính.
- Rút ngẫu nhiên một trong 9 nút ban đầu: **kỳ vọng** khoảng 111.111 khóa đã thuộc nút đó phải gán lại.

Những con số này là **kỳ vọng theo mô hình phân bố đều**, không phải số chính xác của một vòng cụ thể.

### So với modulo trực tiếp

Khi thay `N=9` thành `N=10`, modulo trực tiếp có thể đổi khoảng `9/10` = **90%** khóa dưới mô hình các lớp dư đều, trong khi consistent hashing lý tưởng chỉ cần chuyển khoảng **1/10 = 10%** khóa sang nút mới.

Sự khác biệt càng rõ khi số nút lớn, nhưng cần ghi rõ giả định. Nếu hash phân phối lệch, token đặt lệch hoặc tập khóa có các điểm nóng, phân bố tải thực tế có thể khác nhiều so với tỷ lệ kỳ vọng.

**Quan trọng:** các cận trên nói về **khóa có chủ sở hữu chính đổi** khi không xét bản sao. Nếu hệ thống duy trì nhiều bản sao, việc thêm/rút nút có thể thay đổi **tập vị trí replica** cho các khóa khác ngoài những khóa đổi chủ chính. Chi phí sao chép thực tế phải phân tích theo thuật toán replica.

## 6. Vì sao một token cho mỗi nút vẫn có thể mất cân bằng?

Nếu chỉ đặt một token cho mỗi nút, độ dài các khoảng ngẫu nhiên trên vòng **không bằng nhau**. Một nút vô tình nhận một cung rất dài có thể phải chứa nhiều khóa và chịu nhiều yêu cầu hơn các nút khác.

Ví dụ `A=10`, `B=40`, `C=75` trên vòng 100 vị trí:

| Nút | Khoảng sở hữu | Độ dài cung |
|---|---|---:|
| A | `(75,10]` quấn qua 0 | 35 |
| B | `(10,40]` | 30 |
| C | `(40,75]` | 35 |

Bảng này khá cân bằng, nhưng nếu ba token là `10,11,90` thì các cung dài lần lượt `20,1,79` theo thứ tự token vòng: có nút nhận gần **79%** miền hash, nút khác chỉ **1%**.

Do đó, tính chất **ít khóa bị chuyển khi membership thay đổi** không đồng nghĩa hệ thống **tự cân bằng tải hoàn hảo**.

Còn hai vấn đề độc lập:

1. **Mức phân bố số khóa/dung lượng:** token và dữ liệu có phân phối đồng đều không?
2. **Mức phân bố lưu lượng:** một khóa “nóng” có thể nhận 90% lượt truy cập dù chỉ là một khóa; chia đều số khóa không chia đều số request.

Virtual node giải quyết phần nào vấn đề thứ nhất, **không tự giải quyết** vấn đề thứ hai.

## 7. Virtual node (vnode): mỗi máy có nhiều token trên vòng

Thay vì mỗi nút vật lý có một token, hệ thống tạo `v` **token ảo** cho mỗi máy.

Ví dụ:

```text
Nút vật lý A -> token A#0, A#1, A#2, ...
Nút vật lý B -> token B#0, B#1, B#2, ...
Nút vật lý C -> token C#0, C#1, C#2, ...
```

Tất cả token ảo được hash rồi đặt trong **cùng một vòng sắp xếp**. Mỗi token có một đoạn khóa ngay trước nó; toàn bộ các đoạn gắn với token của A hợp lại thành phần khóa do nút vật lý A chịu trách nhiệm.

```mermaid
flowchart LR
    K["Khóa k"] --> H["Băm key thành tọa độ"]
    H --> R["Vòng gồm nhiều token ảo đã sắp xếp"]
    R --> T["Chọn token kế tiếp"]
    T --> P["Tra token -> nút vật lý"]
```

### Lợi ích

- **Làm mịn sự mất cân bằng:** phần sở hữu của một nút là tổng nhiều đoạn nhỏ phân tán, thường ổn định hơn một cung duy nhất.
- **Thêm/bớt nút nhẹ nhàng hơn:** mỗi token mới chỉ lấy một đoạn từ token cũ kế tiếp; tổng các đoạn gắn với nút mới tạo thành lượng dữ liệu cần chuyển.
- **Cân nhắc năng lực khác nhau:** nút có nhiều dung lượng hoặc năng lực hơn có thể được cấp **nhiều vnode hơn**, gần tương ứng trọng số mong muốn.

Ví dụ nếu A có năng lực gấp đôi B, có thể bắt đầu với `v_A=64` và `v_B=32`, rồi kiểm tra phân phối thực tế. Đây là **cân bằng theo trọng số xấp xỉ**, không phải một chứng minh rằng A sẽ nhận đúng 2/3 dữ liệu ở mọi lần chạy.

### Đánh đổi

- Tổng số token tăng từ `N` lên `V=\sum_j v_j`, cần thêm metadata.
- Cập nhật vòng và sắp xếp token tốn công hơn.
- Một lần thêm nút tạo nhiều khoảng cần lên kế hoạch chuyển dữ liệu.
- Nhiều vnode **không làm một khóa nóng bị chia thành nhiều bản** nếu chính sách vẫn chỉ gán khóa cho một nút chính.

Một vòng có nhiều vnode thường **giảm độ lệch thống kê** nhưng không bảo đảm hoàn toàn công bằng. Cần theo dõi dữ liệu, throughput, dung lượng đĩa, lưu lượng và các khóa nóng trong thực tế.

## 8. Cài đặt Python: vòng băm xác định và tìm kiếm nhị phân

Ví dụ sau dùng `hashlib.sha256` để ánh xạ định danh nút và khóa vào miền nguyên **256 bit không âm**, cùng với `bisect_left` để tìm token đầu tiên không nhỏ hơn vị trí khóa.

**Đây là mã học tập để mô phỏng ánh xạ và membership, không phải dịch vụ lưu trữ hoàn chỉnh.** Không có kết nối mạng, tự động chuyển byte dữ liệu, giám sát lỗi, đồng bộ hoặc giao thức nhất quán.

```python
from __future__ import annotations

from bisect import bisect_left
from hashlib import sha256


class ConsistentHashRing:
    def __init__(self, virtual_nodes: int = 32) -> None:
        if virtual_nodes < 1:
            raise ValueError("virtual_nodes phải dương")
        self.virtual_nodes = virtual_nodes
        self._physical_nodes: set[str] = set()
        self._positions: list[int] = []
        self._owners: list[str] = []

    @staticmethod
    def _hash(data: bytes) -> int:
        return int.from_bytes(sha256(data).digest(), "big")

    @classmethod
    def _node_position(cls, node_id: str, ordinal: int) -> int:
        # Mã hóa có phân miền và độ dài để định danh không nhập nhằng.
        name = node_id.encode("utf-8")
        label = (
            b"node:" + len(name).to_bytes(4, "big")
            + name + ordinal.to_bytes(4, "big")
        )
        return cls._hash(label)

    @classmethod
    def _key_position(cls, key: str) -> int:
        return cls._hash(b"key:" + key.encode("utf-8"))

    def _rebuild(self) -> None:
        # Đơn giản và rõ ràng: dựng lại toàn bộ vòng khi membership đổi.
        entries = [
            (self._node_position(node_id, ordinal), node_id, ordinal)
            for node_id in sorted(self._physical_nodes)
            for ordinal in range(self.virtual_nodes)
        ]
        entries.sort()  # Khi hash trùng: có quy tắc sắp thứ tự rõ ràng.
        self._positions = [position for position, _, _ in entries]
        self._owners = [node_id for _, node_id, _ in entries]

    def add_node(self, node_id: str) -> None:
        if not node_id or node_id in self._physical_nodes:
            raise ValueError("node_id phải mới và không rỗng")
        self._physical_nodes.add(node_id)
        self._rebuild()

    def remove_node(self, node_id: str) -> None:
        if node_id not in self._physical_nodes:
            raise KeyError(node_id)
        self._physical_nodes.remove(node_id)
        self._rebuild()

    def _start_index(self, key: str) -> int:
        if not self._positions:
            raise LookupError("Chưa có nút lưu trữ")
        position = self._key_position(key)
        index = bisect_left(self._positions, position)
        return 0 if index == len(self._positions) else index

    def owner(self, key: str) -> str:
        """Chủ sở hữu chính theo token đầu tiên theo chiều kim đồng hồ."""
        return self._owners[self._start_index(key)]

    def replica_nodes(self, key: str, copies: int) -> tuple[str, ...]:
        """Chọn các nút vật lý khác nhau khi đi theo vòng.

        Trả về tối đa số nút hiện có; không tự ghi dữ liệu hoặc đạt quorum.
        """
        if copies < 1:
            raise ValueError("copies phải dương")
        index = self._start_index(key)
        target = min(copies, len(self._physical_nodes))
        result: list[str] = []
        seen: set[str] = set()

        while len(result) < target:
            node_id = self._owners[index]
            if node_id not in seen:
                result.append(node_id)
                seen.add(node_id)
            index = (index + 1) % len(self._positions)

        return tuple(result)


ring = ConsistentHashRing(virtual_nodes=32)
for machine in ("A", "B", "C"):
    ring.add_node(machine)

keys = [f"user:{i}" for i in range(2000)]
before = {key: ring.owner(key) for key in keys}

ring.add_node("D")
after = {key: ring.owner(key) for key in keys}
changed = [key for key in keys if before[key] != after[key]]

# Khi thêm D, khóa có đổi chủ chính phải chuyển SANG D.
assert all(after[key] == "D" for key in changed)

# Các replica phải là nút vật lý khác nhau, không phải hai vnode của A.
replicas = ring.replica_nodes("user:42", 3)
assert len(replicas) == 3
assert len(set(replicas)) == 3
assert replicas[0] == ring.owner("user:42")

ring.remove_node("D")
assert all(ring.owner(key) == before[key] for key in keys)
```

### Vì sao dùng SHA-256 trong ví dụ?

Ví dụ cần một hàm băm **xác định giữa các lần chạy**, không phụ thuộc vào cách runtime chọn seed cho hash chuỗi. `sha256(data)` với cùng bytes tạo cùng digest, nên các nút với cùng danh sách membership và quy tắc mã hóa sẽ dựng cùng vòng.

Mục đích ở đây là **tọa độ ổn định và dễ tái lập**, không phải mã hóa dữ liệu hay bảo vệ bí mật. Một hệ thống thực có thể chọn hàm hash nhanh hơn và đáp ứng phân bố cần thiết; cũng phải tính chi phí hàm hash trong đo lường hiệu năng.

Mã ví dụ cho vị trí nút dựa trên **định danh nút + thứ tự vnode**, dùng tiền tố tách biệt với khóa. Khi thay node ID, vị trí token đổi; vì thế **định danh nút cần ổn định** trong suốt vòng đời thành viên.

### Cảnh báo về xung đột token và khả năng tương thích

Miền 256 bit khiến việc hai token độc lập trùng chính xác rất khó xảy ra trong kích thước thực tế, nhưng về lý thuyết hash vẫn có thể va chạm. Ví dụ dùng thứ tự bộ ba `(tọa độ, node_id, ordinal)` để tạo kết quả sắp xếp xác định khi token trùng. Một thiết kế sản phẩm cần quy ước rõ về xử lý va chạm token, phiên bản hàm hash và cách các thành viên đồng bộ cùng cấu hình vòng.

Mọi nút định tuyến phải thống nhất về **cách mã hóa khóa**, tập nút, số vnode/trọng số và hàm hash. Nếu một client dùng UTF-8 của `"é"` dựng sẵn nhưng client khác dùng `"e"` cộng dấu kết hợp, dữ liệu byte khác nhau sẽ cho vị trí hash khác nhau. Nếu nghiệp vụ xem chúng là cùng khóa, cần **chuẩn hóa khóa nhất quán trước khi băm**.

## 9. Kiểm tra quy tắc “chỉ chuyển tới nút mới”

Gọi `owner_old(k)` là chủ chính trước khi thêm D và `owner_new(k)` sau khi thêm D. Với các token cũ không đổi:

\[
owner_{\text{old}}(k)\neq owner_{\text{new}}(k)
\implies owner_{\text{new}}(k)=D.
\]

Nói cách khác, **nếu một khóa đổi chủ chính khi thêm một nút vật lý D, chủ mới phải là D** — kể cả khi D có nhiều vnode, miễn mọi token cũ giữ nguyên vị trí.

Đây là lý do đoạn mã có kiểm tra:

```python
assert all(after[key] == "D" for key in changed)
```

Khi xóa nút D vừa thêm mà chưa thay bất kỳ token cũ nào, ánh xạ trở về cấu hình trước, nên mọi khóa trong tập kiểm thử phải quay lại chủ cũ. Điều này **xác minh thuật toán định tuyến trên tập khóa được thử**, không kiểm tra tính sẵn sàng của dữ liệu vật lý hoặc chứng minh số khóa di chuyển luôn bằng kỳ vọng.

Nếu sau khi thêm D mà lại thay **số vnode của A**, **đổi hash**, **đổi tên nút** hoặc **thay toàn bộ seed**, nhiều khóa khác có thể chuyển giữa các nút cũ. Tính “dịch chuyển tối thiểu” chỉ có ý nghĩa khi **định danh và tọa độ token cũ ổn định**.

## 10. Độ phức tạp thời gian và bộ nhớ

Ký hiệu:

- `N`: số nút vật lý.
- `v`: số vnode trung bình mỗi nút.
- `V=\sum_{j=1}^{N}v_j`: tổng số token trên vòng, xấp xỉ `Nv` khi đồng đều.
- `K`: số khóa dữ liệu đang được lưu/định tuyến.
- `L`: số byte UTF-8 đầu vào của khóa cần hash.

| Thao tác | Bài cài đặt Python | Lưu ý |
|---|---|---|
| Tính vị trí `hash(key)` | O(L) thời gian | Hàm phải đọc dữ liệu của khóa; SHA-256 xử lý mọi byte. |
| Tìm token tiếp theo bằng `bisect_left` | O(log V) thời gian | Giả sử mảng token đã sắp xếp; truy cập mảng O(1). |
| Tìm chủ sở hữu chính `owner(key)` | **O(L + log V)** | Chưa kể tìm máy qua mạng hoặc đọc dữ liệu. |
| Tìm `R` chủ bản sao vật lý khác nhau | O(L + log V + V) xấu nhất | Có thể quét nhiều vnode cùng thuộc một máy; dùng tập đã gặp. |
| Thêm/rút nút trong **mã minh họa** | O(V log V) | Mã dựng lại và sort **toàn bộ** vòng; chưa tính chuyển dữ liệu. |
| Dung lượng metadata vòng | O(V) | Mảng vị trí token + mảng node ID. |
| Chuyển khóa khi thêm nút | Kỳ vọng khoảng `K/(N+1)` với các giả định đều và một chủ chính | Đây là **khối lượng di chuyển dữ liệu**, không phải thời gian tìm token. |

Một triển khai hiệu quả có thể duy trì token trong **cây cân bằng** hoặc cấu trúc tìm kiếm có thứ tự để thêm/xóa `v` token mới với khoảng **O(v log V)** cho thao tác chỉ mục, thay vì sort toàn bộ. Tuy nhiên, vẫn phải trả chi phí **truyền các khóa bị đổi chủ** và cập nhật metadata định tuyến.

Nếu hệ thống cần tìm chủ sở hữu cho hàng triệu khóa, bước tra cứu có thể được **cache** theo phiên bản vòng hoặc phân vùng; khi membership thay đổi phải kiểm soát tính hợp lệ cache. Đừng cộng O(K) cho **mỗi** phép tra cứu: `K` ảnh hưởng chi phí tái cân bằng toàn bộ hệ thống, không phải chi phí binary search cho một khóa.

### Chi phí mạng và dữ liệu không phải O(log V)

Gọi `S` là tổng byte dữ liệu thuộc các khóa phải chuyển. Dù chọn chủ sở hữu bằng O(log V), quá trình chuyển dữ liệu còn cần truyền và ghi **Θ(S) byte** ở mức tối thiểu, bên cạnh xác minh, sao chép, retry hoặc đồng bộ.

Độ phức tạp chỉ mục là **một phần** của chi phí hệ thống phân tán, tương tự bảng băm O(1) kỳ vọng vẫn phải trả chi phí hash khóa, so sánh khóa và cấp phát bảng.

## 11. Replication: lưu nhiều bản sao trên các nút khác nhau

Với hệ thống yêu cầu chịu lỗi, có thể lưu `R` bản sao của mỗi khóa. Một chính sách đơn giản dựa trên vòng:

1. Chọn **chủ sở hữu chính** bằng token đầu tiên theo chiều kim đồng hồ.
2. Tiếp tục đi theo vòng, chọn các **nút vật lý khác nhau** làm nơi giữ bản sao.
3. Dừng khi đã chọn `R` máy hoặc không còn máy khác.

Ví dụ mã `replica_nodes(key, 3)` đã dùng `set` để tránh chọn hai vnode thuộc **cùng một máy vật lý** làm hai replica độc lập.

**Điều kiện quan trọng:** nếu có ít hơn `R` nút vật lý, không thể có đủ `R` bản sao trên `R` máy khác nhau. Ví dụ trả về tối đa số nút hiện có thay vì giả vờ đủ bản sao.

### Chủ sở hữu và replica là hai khái niệm

- **Primary owner**: nút đầu tiên theo quy tắc vòng.
- **Replica holders**: tập các nút chịu trách nhiệm lưu thêm bản sao.
- **Data actually present**: những máy **đã thực sự ghi/đồng bộ dữ liệu thành công**.

Ba tập này có thể khác nhau trong giai đoạn thay đổi membership hoặc khi có sự cố.

Chọn `R` nút **không tự bảo đảm** các bản sao nhất quán, độ bền dữ liệu hay quorum. Cần cơ chế ghi, đọc, ghi nhận thành công, sửa sai khác, khôi phục và lựa chọn phiên bản dữ liệu theo yêu cầu của hệ thống.

Một nút vật lý có nhiều vnode có thể xuất hiện nhiều lần liên tiếp trên vòng. Vì vậy, không thể chọn `R` token liên tiếp rồi khẳng định đã có `R` bản sao ở `R` máy độc lập.

### Tác động đến khối lượng di chuyển

Khi thay đổi số nút, các **tập nút replica** có thể thay đổi cho cả những khóa **không đổi primary owner**. Do đó, công thức chuyển kỳ vọng `K/(N+1)` ở mục 5 chỉ mô tả **chuyển chủ sở hữu chính** trong mô hình lý tưởng, **không phải công thức tổng số bản sao phải truyền** khi replication factor lớn hơn 1.

## 12. Membership, chuyển dữ liệu và đồng bộ: hàm ánh xạ chưa đủ

Trong hệ thống thật, các máy và client cần thống nhất một **phiên bản cấu hình vòng**: danh sách node ID, token, vnode/trọng số, loại hash và quy tắc replica.

Giả sử client X thấy vòng mới có D, còn client Y vẫn dùng vòng cũ. Cùng một khóa `k` có thể được X định tuyến tới D nhưng Y định tuyến tới C. Nếu không có cơ chế điều phối, hệ thống có thể gặp:

- Đọc không thấy dữ liệu do bản ghi chưa được chuyển tới D.
- Ghi vào hai nơi khác nhau trong cùng một giai đoạn thay đổi.
- Bản sao không nhất quán hoặc có bản cập nhật bị ghi đè.
- Router giữ cache ánh xạ cũ và tiếp tục gửi yêu cầu tới nút đã rời.

### Ví dụ quy trình thêm nút có kế hoạch

Một hệ thống có thể áp dụng quy trình tổng quát:

1. **Chuẩn bị D:** tạo node ID/token và xác định các khoảng khóa D sẽ nhận.
2. **Sao chép dữ liệu:** chuyển dữ liệu các khoảng đó từ chủ cũ tới D trong khi xử lý các thay đổi phát sinh.
3. **Đối soát:** kiểm tra dữ liệu đã chuyển đủ, giải quyết các ghi mới xảy ra trong quá trình sao chép.
4. **Chuyển định tuyến có kiểm soát:** công bố phiên bản vòng mới và áp dụng cơ chế đọc/ghi chuyển tiếp hoặc đồng bộ trong giai đoạn chuyển tiếp.
5. **Dọn dữ liệu cũ:** chỉ xóa hoặc giảm vai trò chủ cũ khi điều kiện độ bền và khôi phục đã đáp ứng.

Đây là **sơ đồ thiết kế**, không phải một giao thức duy nhất đúng cho mọi hệ thống. Một số dịch vụ chọn thay routing trước rồi forward yêu cầu; một số duy trì dual writes, log thay đổi hoặc nền tảng replication để tránh gián đoạn. Cần nêu rõ điểm nhất quán, khả năng rollback và hành vi khi một bước thất bại.

### Nút hỏng đột ngột

Phát hiện lỗi, loại thành viên, chọn replica, khôi phục dữ liệu và quay lại khi nút phục hồi là những việc **ngoài thuật toán successor trên vòng**. Nếu không có replica hay bản lưu bền vững ở nơi khác, chỉ đổi `owner(key)` không phục hồi được byte dữ liệu đã mất.

### Sự đồng thuận về cấu hình

Các thành phần định tuyến phải có một cách **nhận cùng danh sách membership** hoặc hiểu và xử lý nhiều phiên bản chuyển tiếp. Hệ thống có thể dùng một bộ điều phối metadata, giao thức quản lý membership hay cơ chế được thiết kế riêng; consistent hashing **không tự cung cấp consensus** hoặc giải quyết trường hợp phân mảnh mạng.

## 13. Phân bổ theo trọng số và khóa nóng

Khi các máy có cấu hình khác nhau, chia đều số khóa có thể không tối ưu. Ví dụ:

- Máy A có 8 TB đĩa, máy B có 4 TB.
- Máy A có CPU và băng thông mạnh hơn B.
- Dung lượng lưu trữ một khóa không giống nhau: vài khóa có object rất lớn.
- Một khóa có rất nhiều request dù chỉ lưu một record nhỏ.

Có thể tăng số vnode của A so với B để **xấp xỉ** phân bổ theo trọng số. Tuy nhiên, hãy phân biệt:

1. **Weight theo dung lượng dữ liệu:** số byte lưu, không chỉ số khóa.
2. **Weight theo lưu lượng:** request/giây, CPU, I/O.
3. **Weight theo số replica:** một vật lý có thể chứa nhiều bản sao của các khóa khác nhau.

Số vnode tỷ lệ với trọng số chỉ là **điểm xuất phát**. Cần đo kết quả, theo dõi ngưỡng dung lượng, tránh quá tải và có thể thực hiện cân bằng lại.

### Khóa nóng (hot key)

Nếu khóa `video:popular` chiếm 80% lượt đọc, nhất quán băm vẫn có thể ánh xạ toàn bộ lượt đọc đến một primary. **Nhiều vnode không chia một khóa thành nhiều khóa**.

Biện pháp bổ sung có thể gồm: cache nhiều tầng, nhân bản để đọc, chia nhỏ dữ liệu/nhiệm vụ, phân tán request theo nhiều replica nếu hệ thống cho phép, hoặc xử lý riêng hot key. Các lựa chọn này ảnh hưởng consistency và cần chính sách riêng.

## 14. So sánh với các chiến lược phân vùng khác

| Chiến lược | Cách chọn vị trí | Khi thêm/rút nút | Đánh đổi chính |
|---|---|---|---|
| **Modulo trực tiếp `h(key)%N`** | Chỉ số theo số nút N | Thay N thường đổi ánh xạ phần lớn khóa | Rất đơn giản, không tốt cho tập nút thay đổi liên tục. |
| **Consistent hashing ring** | Hash khóa + token nút, chọn successor theo vòng | Thường chỉ đổi chủ chính cho các khoảng liên quan | Metadata vòng, lệch cung, vnode, chuyển dữ liệu và replica. |
| **Cố định nhiều phân vùng logic** | `h(key)%P` với P ít thay đổi; ánh xạ partition→node tách biệt | Chuyển một số partition từ nút cũ sang nút mới | Dễ quản lý partition nhưng độ hạt chịu giới hạn P. |
| **Rendezvous/HRW hashing** | Chấm điểm một khóa với từng nút, chọn điểm cao nhất | Có tính chất đổi chủ ít khi thêm/rút nút dưới quy tắc ổn định | Cách đơn giản có thể cần đánh giá O(N) nút mỗi lookup. |
| **Jump consistent hash** | Tính một bucket từ khóa nguyên và số bucket | Di chuyển ít khi tăng số bucket theo quy tắc thuật toán | Thường dùng khi bucket được đánh số liên tiếp và không cần trọng số trực tiếp. |
| **Phân vùng theo khoảng khóa** | Ranh giới khóa có thứ tự | Có thể tách/gộp khoảng được chọn | Hữu ích cho truy vấn khoảng; cần tránh điểm nóng theo khóa. |

Consistent hashing thường được chọn khi hệ thống cần **thêm/rút nút thường xuyên** và có thể duy trì một bản đồ token nhất quán. Nhưng nếu hệ thống cần truy vấn **khoảng khóa theo thứ tự**, phân vùng range hoặc cây chỉ mục có thể tốt hơn; nếu muốn quản lý các partition cố định và rebalance bằng metadata, phương án partition logic cũng rất phổ biến.

**Không nhầm consistent hashing với một mức nhất quán dữ liệu** (*strong consistency*, *eventual consistency*). Tên gọi “consistent” nói về **sự ổn định của ánh xạ khi tập nút thay đổi**, không bảo đảm rằng mọi bản sao của dữ liệu luôn bằng nhau.

## 15. Các lỗi thiết kế thường gặp

1. **Băm trực tiếp `hash(key) % số_nút` rồi gọi là consistent hashing.** Thay số nút sẽ thường đổi rất nhiều khóa.
2. **Đặt nút theo thứ tự tên `A,B,C` thay vì token băm ổn định.** Khi thay danh sách tên hoặc thứ tự hiển thị, ánh xạ có thể bị thay không cần thiết.
3. **Quên quấn vòng ở token cuối.** Khóa có vị trí lớn hơn token tối đa phải chọn token nhỏ nhất.
4. **Chọn token trước khóa thay vì token kế tiếp theo chiều kim đồng hồ** khi quy ước bài dùng successor.
5. **Tin rằng các khoảng luôn bằng nhau.** Một token/máy có thể gây mất cân bằng đáng kể.
6. **Chọn nhiều vnode cùng máy làm nhiều replica.** Cần phân biệt nút vật lý với token ảo.
7. **Dùng `hash()` của runtime có seed thay đổi giữa tiến trình** mà không bảo đảm cùng kết quả trên các router.
8. **Đổi node ID, số vnode hoặc hàm hash mà không coi đó là thay đổi lớn về placement.** Token có thể di chuyển trên diện rộng.
9. **Cho rằng cập nhật vòng đồng nghĩa dữ liệu đã chuyển xong.** Routing mới có thể trỏ tới máy chưa có dữ liệu.
10. **Rút nút bị lỗi nhưng không có bản sao.** Tính ra chủ mới không cứu được dữ liệu chỉ nằm trên nút chết.
11. **Không chuẩn hóa biểu diễn khóa giữa client.** Khác byte UTF-8 hoặc thứ tự điểm mã có thể dẫn tới hash khác.
12. **Không đồng bộ membership.** Client dùng các phiên bản vòng khác nhau có thể định tuyến cùng khóa tới các máy khác nhau.
13. **Bỏ qua khóa nóng.** Băm phân bố số khóa không bảo đảm phân bố số request.
14. **Khẳng định O(1) cho mọi lookup.** Trong biểu diễn token sắp xếp, tìm successor bằng binary search là O(log V), chưa tính hash khóa; có thể có cấu trúc khác nhưng cần nói rõ.
15. **Dùng hash làm mật mã hay bảo mật dữ liệu.** Hash token không mã hóa nội dung, không tự xác thực client hoặc phân quyền.
16. **Đánh đồng chi phí định tuyến với chi phí chuyển dữ liệu.** Cần tính byte, I/O, retry, kiểm tra và thời gian đồng bộ.

## 16. Bài tập tự kiểm tra

**Câu 1.** Một hệ thống dùng `owner(k)=h(k)%5`. Khi mở rộng thành 6 nút, vì sao nhiều khóa đổi chủ? Nếu mã băm phân bố đều theo các lớp dư, tỷ lệ khóa **giữ chỉ số cũ** là khoảng bao nhiêu?

**Câu 2.** Vòng có token A=10, B=40, C=75 trên miền `0..99`. Hãy tìm chủ sở hữu của khóa có các vị trí `0`, `10`, `26`, `40`, `58`, `88`.

**Câu 3.** Thêm D ở token 60 vào vòng của câu 2. Khoảng nào chuyển chủ chính? Khóa ở vị trí 58 và 68 được ánh xạ tới nút nào trước và sau?

**Câu 4.** Trên vòng A=10, B=40, C=75, nếu rút B mà chưa có D, khóa nào đổi chủ và chuyển sang đâu? Nếu D=60 đã được thêm trước, đáp án thay đổi ra sao?

**Câu 5.** Giả sử có `N=19` nút, `K=1.000.000` khóa, mỗi nút có phân bố đều lý tưởng. Khi thêm nút thứ 20, số khóa kỳ vọng chuyển **chủ chính** là bao nhiêu? Đây có phải số byte phải truyền chính xác không?

**Câu 6.** Vì sao việc mỗi nút sở hữu một token ngẫu nhiên không bảo đảm chia đều dữ liệu? Virtual node có thể giúp gì và không giúp gì?

**Câu 7.** Tại sao cần bỏ qua những token thuộc **cùng một máy vật lý** khi chọn `R=3` replica cho một khóa?

**Câu 8.** Trong mã Python, tổng số token là `V`. Phân tích thời gian của `owner(key)` khi khóa có `L` byte UTF-8; tại sao `add_node` của ví dụ tốn O(V log V) chứ không phải O(log V)?

**Câu 9.** Sau khi thêm nút D, một router dùng cấu hình mới, router khác chưa cập nhật. Nêu hai lỗi có thể xảy ra và một cách tiếp cận an toàn cho giai đoạn chuyển tiếp.

**Câu 10.** Nếu cùng văn bản `é` có thể được biểu diễn bằng một điểm mã dựng sẵn hoặc bằng `e` cộng dấu kết hợp, điều gì xảy ra khi hai client hash nguyên văn bytes? Nên định nghĩa gì trong hợp đồng khóa?

**Câu 11.** Một khóa nhận 60% request, trong khi số khóa giữa các máy khá đều. Tăng số vnode có giải quyết chắc chắn vấn đề không? Nêu biện pháp khác.

**Câu 12.** Tại sao băm nhất quán **không đồng nghĩa** dữ liệu có strong consistency? Nếu hai replica đã được chọn, vấn đề nào vẫn cần giải quyết?

### Gợi ý đáp án

1. Mẫu số modulo đổi nên nhiều chỉ số đổi. Với `N=5` sang `6` và hash phân bố đều, tỷ lệ **giữ cùng chỉ số** là `1/6`, khoảng 16,7%; phần còn lại đổi.
2. Vị trí `0→A`, `10→A`, `26→B`, `40→B`, `58→C`, `88→A`. Dùng token đầu tiên có tọa độ không nhỏ hơn khóa, nếu không có thì quấn về A.
3. Khoảng `(40,60]` chuyển từ C sang D. Vị trí `58: C→D`; `68: C→C`, không đổi.
4. Rút B làm `(10,40]` chuyển sang **C** khi chỉ còn A và C. Nếu D=60 đã tồn tại, nút ngay sau B là **D**, nên khoảng đó chuyển sang D.
5. Kỳ vọng `K/(N+1)=1.000.000/20=50.000` khóa đổi primary. Không phải số byte chính xác: kích thước mỗi khóa, dữ liệu replica và giao thức chuyển đều có thể khác.
6. Các khoảng giữa token ngẫu nhiên có độ dài lệch nhau. Vnode gộp nhiều khoảng nhỏ để giảm độ lệch và có thể xấp xỉ trọng số; nó không tự giải quyết hot key hoặc đảm bảo phân chia chính xác.
7. Nhiều vnode có thể thuộc một máy: ba token không tương đương ba máy chịu lỗi độc lập. Phải chọn ba **nút vật lý khác nhau**, nếu có đủ máy.
8. Hash khóa O(L); binary search trên V token O(log V), nên `owner` O(L+log V). `add_node` của mã dựng và sắp xếp **lại toàn bộ** V token, O(V log V), trong khi cấu trúc cập nhật từng token có thể khác.
9. Có thể đọc thiếu vì máy mới chưa nhận dữ liệu, hoặc ghi vào hai máy theo hai cấu hình. Có thể dùng phiên bản membership rõ ràng, sao chép trước, điều phối dual write/forwarding hoặc cutover sau khi đối soát.
10. Byte đầu vào khác nên hash có thể khác, khiến cùng tên nghiệp vụ đi tới chủ khác. Cần định nghĩa chuẩn hóa Unicode (chẳng hạn NFC) và cách mã hóa UTF-8 giống nhau trước khi hash.
11. Không. Một hot key vẫn có thể chỉ đi tới một primary dù có nhiều vnode. Cân nhắc cache, read replicas, chia tải request, sharding khóa nóng hoặc thiết kế nghiệp vụ riêng.
12. Tính ổn định ánh xạ không bảo đảm dữ liệu được sao chép, đồng bộ hay đọc mới nhất. Cần quy tắc ghi/đọc, quorum hoặc cơ chế nhất quán tương ứng, phát hiện lỗi và phục hồi bản sao.

## Ghi nhớ

**Băm nhất quán** đặt **khóa và token nút trên cùng một vòng số băm**, rồi chọn **token đầu tiên theo chiều kim đồng hồ** làm chủ sở hữu chính. Khi thêm hoặc rút nút, thường chỉ các khoảng khóa gắn với token liên quan phải đổi chủ, thay vì phần lớn khóa đổi như cách `hash(key) % số_nút`.

Trong mô hình vị trí đồng đều với `N` nút, thêm nút mới làm khoảng `1/(N+1)` số khóa **kỳ vọng** chuyển chủ chính. **Virtual node** giúp làm mịn phân bố và hỗ trợ trọng số, nhưng không tự giải quyết khóa nóng.

Cuối cùng, **ánh xạ ổn định không phải là một hệ thống phân tán hoàn chỉnh**: dữ liệu vẫn cần chuyển thật, replica cần đồng bộ, các router cần thống nhất membership và hệ thống phải xử lý lỗi/nút hỏng. Hãy đánh giá cả **độ phức tạp tìm token, bộ nhớ metadata, byte dữ liệu phải chuyển và ràng buộc sẵn sàng/nhất quán** khi lựa chọn chiến lược phân chia khóa.
