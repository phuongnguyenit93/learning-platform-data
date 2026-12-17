# Logic vị từ với biến, lượng từ và quan hệ giữa thực thể

Trong bài toán AI, một hệ thống thường cần diễn đạt những điều tổng quát hơn một tập mệnh đề đúng/sai đơn lẻ: **“Mọi khách hàng đều có ít nhất một đơn hàng”**, **“Một đơn thuộc kho nào đó”**, hay **“Nếu khách đặt đơn và đơn được lưu tại kho ở Hà Nội thì khách có đơn tại Hà Nội”**. Logic vị từ bậc nhất (*first-order predicate logic*, thường viết **FOL**) cho phép biểu diễn đối tượng, thuộc tính, quan hệ, biến và lượng từ để kiểm tra hoặc suy ra những kết luận như vậy.

Trong chương **Tri thức và suy luận** của mô-đun **AI_MACHINE_LEARNING**, logic vị từ là công cụ chuyển phát biểu nghiệp vụ thành tri thức có cấu trúc. Đây là hướng **suy luận** bên cạnh tìm kiếm và học máy. Một hệ thống thực tế có thể dùng luật logic để kiểm tra ràng buộc, thuật toán tìm kiếm để lập kế hoạch, rồi sử dụng dữ liệu đã chuẩn bị và đặc trưng thích hợp để huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào **cách biểu diễn và hiểu đúng tri thức**, trước khi chọn cơ chế suy luận hoặc thư viện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt logic mệnh đề với logic vị từ; nhận diện **hằng**, **biến**, **vị từ**, **quan hệ**, **hàm** và **miền xét**.
2. Viết công thức với **lượng từ phổ quát** \(\forall\) và **lượng từ tồn tại** \(\exists\), đặt đúng ngoặc và phạm vi của biến.
3. Phân biệt những phát biểu dễ nhầm như \(\forall x\exists y\) và \(\exists y\forall x\), hoặc “mọi” với “có ít nhất một”.
4. Mô hình hóa quan hệ giữa khách hàng, đơn hàng, kho và thành phố; áp dụng quy tắc để suy ra quan hệ mới.
5. Phân biệt **điều được suy ra từ tri thức** với **điều chưa biết do thiếu dữ kiện**, tránh suy diễn phủ định từ sự vắng mặt của một sự kiện.
6. Đối chiếu một số công thức trên mô hình hữu hạn bằng Python và nhận diện giới hạn của cách kiểm tra này.

## 1. Từ câu tiếng Việt đến các thực thể và quan hệ

Xét hệ thống quản lý giao hàng giả định. Ta quan tâm đến bốn loại thực thể:

| Loại thực thể | Các cá thể dùng trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Khách hàng | `lan`, `minh` | Hai khách hàng |
| Đơn hàng | `d01`, `d02` | Hai đơn đã được ghi nhận |
| Kho | `k1`, `k2` | Hai kho lưu hàng |
| Thành phố | `ha_noi`, `da_nang` | Vị trí của hai kho |

Và các sự kiện **được giả định là đã xác nhận**:

~~~text
Customer(lan)             Customer(minh)
Order(d01)                Order(d02)
Warehouse(k1)             Warehouse(k2)
City(ha_noi)              City(da_nang)

Placed(lan, d01)          Placed(minh, d02)
StoredAt(d01, k1)         StoredAt(d02, k2)
LocatedIn(k1, ha_noi)     LocatedIn(k2, da_nang)
~~~

Có thể đọc `Placed(lan, d01)` là “Lan đã đặt đơn D01”, `StoredAt(d01, k1)` là “Đơn D01 được lưu ở kho K1”, và `LocatedIn(k1, ha_noi)` là “Kho K1 ở Hà Nội”. Tên của các vị từ là **quy ước mô hình**; chúng không phải từ khóa có sẵn của Python hay của logic.

~~~mermaid
flowchart LR
    L["Khách lan"] -->|"Placed"| D1["Đơn d01"]
    D1 -->|"StoredAt"| K1["Kho k1"]
    K1 -->|"LocatedIn"| HN["Thành phố ha_noi"]
    M["Khách minh"] -->|"Placed"| D2["Đơn d02"]
    D2 -->|"StoredAt"| K2["Kho k2"]
    K2 -->|"LocatedIn"| DN["Thành phố da_nang"]
~~~

Một **quan hệ** mô tả sự liên kết giữa các thực thể. Trong FOL, quan hệ được biểu diễn bằng **vị từ** có nhiều đối số. Ví dụ, `Placed` là vị từ **hai ngôi**: đối số thứ nhất là khách hàng, đối số thứ hai là đơn hàng.

**Giới hạn của ví dụ:** những sự kiện trên chỉ là một phần tri thức được cung cấp cho bài tập. Ta chưa mặc định rằng không còn khách hàng, đơn hàng hay quan hệ nào khác trong thế giới thực.

## 2. Các thành phần của logic vị từ

### 2.1. Logic mệnh đề và logic vị từ khác nhau ở đâu?

Trong **logic mệnh đề**, ta có thể đặt:

~~~text
P = "Lan có đơn ở Hà Nội"
Q = "Minh có đơn ở Đà Nẵng"
~~~

Sau đó kết hợp bằng các phép nối như \(P\land Q\), \(P\lor Q\) hoặc \(P\rightarrow Q\). Tuy nhiên, ký hiệu `P` không nói rõ **ai**, **đơn nào**, **kho nào**; mỗi phát biểu mới thường cần một ký hiệu riêng.

Trong **logic vị từ**, ta diễn đạt cấu trúc:

\[
\operatorname{Placed}(lan,d01),\qquad
\operatorname{StoredAt}(d01,k1),\qquad
\operatorname{LocatedIn}(k1,ha\_noi).
\]

Và có thể thay cá thể cụ thể bằng biến để nói về **nhiều đối tượng cùng lúc**, chẳng hạn:

\[
\forall c\,\bigl(\operatorname{Customer}(c)\rightarrow
\exists o\,(\operatorname{Order}(o)\land\operatorname{Placed}(c,o))\bigr).
\]

Câu này đọc là: “**Với mọi** đối tượng \(c\), **nếu** \(c\) là khách hàng **thì tồn tại** một đơn hàng \(o\) mà \(c\) đã đặt.”

### 2.2. Hằng, biến, vị từ, hàm và công thức

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Hằng (constant)** | `lan`, `d01`, `ha_noi` | Gọi tên một cá thể trong miền xét |
| **Biến (variable)** | \(x,c,o,k,t\) | Đại diện cho đối tượng chưa xác định cụ thể |
| **Vị từ một ngôi** | \(\operatorname{Customer}(c)\) | Nêu thuộc tính hoặc loại của một đối tượng |
| **Vị từ hai ngôi** | \(\operatorname{Placed}(c,o)\) | Nêu quan hệ có hướng giữa hai đối tượng |
| **Vị từ ba ngôi** | \(\operatorname{DeliveredBy}(o,d,t)\) | Có thể biểu diễn quan hệ giữa đơn, tài xế và thời điểm |
| **Hàm (function)** | \(\operatorname{cityOf}(k)\) | Trả về **một đối tượng xác định** từ đầu vào, nếu được mô hình hóa hợp lệ |
| **Phép nối logic** | \(\neg,\land,\lor,\rightarrow,\leftrightarrow\) | Phủ định, và, hoặc, kéo theo, tương đương |
| **Lượng từ** | \(\forall,\exists\) | Ràng buộc biến theo “mọi” hoặc “tồn tại” |
| **Dấu bằng** | \(x=y\) | Khẳng định hai biểu thức cùng chỉ một đối tượng |

Vị từ khi áp dụng vào các đối số, chẳng hạn `Placed(lan, d01)`, tạo thành một **công thức nguyên tử** (*atomic formula*) có giá trị đúng/sai dưới một cách diễn giải cụ thể. Một vị từ khác với một hàm: `LocatedIn(k1, ha_noi)` là khẳng định có thể đúng hoặc sai; `cityOf(k1)` là một **biểu thức chỉ đối tượng**, không tự nó là mệnh đề.

Theo ngữ nghĩa FOL chuẩn, **hàm phải xác định và cho đúng một kết quả** với mọi bộ đối số trong miền của nó. Nếu một kho có thể thuộc nhiều khu vực hoặc chưa có thành phố xác định, quan hệ `LocatedIn(k,t)` thường phù hợp hơn là buộc dùng một hàm `cityOf(k)`. Không được coi quan hệ nhiều giá trị hoặc có thể thiếu giá trị là một hàm toàn phần nếu chưa có quy ước giải quyết.

### 2.3. Miền xét và cách diễn giải

Để đánh giá một công thức FOL, phải xác định:

1. **Miền xét** \(D\): các đối tượng mà biến có thể nhận giá trị.
2. **Ý nghĩa của hằng**: ví dụ hằng `lan` chỉ cá thể Lan trong miền.
3. **Ý nghĩa của vị từ**: tập những đối tượng hoặc bộ đối tượng làm vị từ đúng.
4. **Ý nghĩa của hàm** (nếu có): kết quả của hàm trên từng bộ đầu vào.

Trong ví dụ, miền xét có thể gồm **tất cả các cá thể thuộc bốn loại** khách hàng, đơn hàng, kho và thành phố. Do đó, công thức \(\forall x\,\operatorname{Customer}(x)\) có nghĩa “**mọi đối tượng** trong miền đều là khách hàng”, không phải “mọi khách hàng đều là khách hàng”. Nó sai trong mô hình ví dụ vì `d01` là đơn hàng.

Để nói “mọi khách hàng đều có một đơn”, ta dùng **điều kiện giới hạn**:

\[
\forall c\left(
\operatorname{Customer}(c)\rightarrow
\exists o\left[\operatorname{Order}(o)\land\operatorname{Placed}(c,o)\right]
\right).
\]

Ở đây lượng từ \(\forall c\) vẫn xét toàn miền; mệnh đề \(\operatorname{Customer}(c)\) **chọn những đối tượng mà quy tắc áp dụng**. Đây là mô hình một miền chung với vị từ chỉ loại. Một hệ logic nhiều kiểu (*many-sorted logic*) có thể diễn đạt bằng biến đã được giới hạn kiểu, nhưng không mặc nhiên coi đó là ký pháp của FOL một miền thông thường.

## 3. Hai lượng từ: “mọi” và “tồn tại”

### 3.1. Lượng từ phổ quát \(\forall\)

\[
\forall x\,P(x)
\]

nghĩa là: **với mọi đối tượng** \(x\) trong miền xét, \(P(x)\) đều đúng.

Ví dụ:

\[
\forall o\left(
\operatorname{Order}(o)\rightarrow
\exists k\,(\operatorname{Warehouse}(k)\land\operatorname{StoredAt}(o,k))
\right).
\]

Đọc: “Mọi đơn hàng đều được lưu tại **ít nhất một kho**.” Trong **mô hình hữu hạn nêu ở mục 1**, công thức này đúng vì `d01` ở `k1` và `d02` ở `k2`. Nếu bổ sung một đơn mới mà chưa biết kho của nó thì **không thể tự kết luận** quy tắc nghiệp vụ đã được thực hiện; cần phân biệt một quy tắc mong muốn với sự kiện thật đã có.

### 3.2. Lượng từ tồn tại \(\exists\)

\[
\exists x\,P(x)
\]

nghĩa là: **có ít nhất một đối tượng** \(x\) làm \(P(x)\) đúng. Nó **không có nghĩa “chỉ có một”**.

Ví dụ:

\[
\exists o\left(
\operatorname{Order}(o)\land\operatorname{Placed}(lan,o)
\right)
\]

đọc là “Có ít nhất một đơn do Lan đặt”. Sự kiện `Placed(lan,d01)` xác nhận điều này trong ví dụ.

Để diễn đạt “**Lan đặt đúng một đơn**” cần thêm điều kiện **tính duy nhất**:

\[
\begin{aligned}
\exists o\bigl(&\operatorname{Order}(o)\land\operatorname{Placed}(lan,o)\\
 &\land\ \forall q\bigl((\operatorname{Order}(q)\land\operatorname{Placed}(lan,q))
 \rightarrow q=o\bigr)\bigr).
\end{aligned}
\]

Điều kiện \(\forall q\) nói rằng bất kỳ đơn nào khác do Lan đặt cũng phải **chính là** đơn \(o\). Công thức này đúng với bộ sự kiện giả định ở mục 1 nếu ta hiểu bộ đó là mô hình hữu hạn đầy đủ; nhưng từ việc **chỉ biết** `Placed(lan,d01)` trong một kho tri thức mở, chưa thể kết luận Lan không có đơn thứ hai.

### 3.3. Chuyển ngôn ngữ tự nhiên thành công thức

| Câu cần diễn đạt | Công thức FOL |
| --- | --- |
| Lan là khách hàng | \(\operatorname{Customer}(lan)\) |
| Lan đặt D01 | \(\operatorname{Placed}(lan,d01)\) |
| Có khách đã đặt D01 | \(\exists c\,(\operatorname{Customer}(c)\land\operatorname{Placed}(c,d01))\) |
| Mọi khách đều đặt ít nhất một đơn | \(\forall c(\operatorname{Customer}(c)\rightarrow\exists o(\operatorname{Order}(o)\land\operatorname{Placed}(c,o)))\) |
| Mọi đơn được lưu tại ít nhất một kho | \(\forall o(\operatorname{Order}(o)\rightarrow\exists k(\operatorname{Warehouse}(k)\land\operatorname{StoredAt}(o,k)))\) |
| Có đơn được lưu tại K2 | \(\exists o(\operatorname{Order}(o)\land\operatorname{StoredAt}(o,k2))\) |
| Không có đơn nào được lưu tại K2 | \(\neg\exists o(\operatorname{Order}(o)\land\operatorname{StoredAt}(o,k2))\) |
| Chỉ Lan đặt D01 | \(\operatorname{Placed}(lan,d01)\land\forall c(\operatorname{Placed}(c,d01)\rightarrow c=lan)\) |

Hai dòng cuối về K2 là **hai câu trái nghĩa**; trong bộ sự kiện minh họa, câu “Có đơn được lưu tại K2” đúng vì `d02`, còn câu “Không có đơn nào…” sai.

**Quy tắc dịch cơ bản:** với “mọi A là B”, thường dùng \(\forall x(A(x)\rightarrow B(x))\); với “có một A là B”, dùng \(\exists x(A(x)\land B(x))\). Nếu vô tình dùng \(\land\) thay \(\rightarrow\) trong câu “mọi A…”, ta đang đòi **mọi đối tượng trong miền đều thuộc A**.

## 4. Phạm vi của biến và thứ tự lượng từ

### 4.1. Biến tự do và biến bị ràng buộc

Xét:

\[
\operatorname{Placed}(c,d01).
\]

Biến \(c\) là **biến tự do**: chưa có lượng từ nào chỉ rõ phải xét những giá trị nào của \(c\). Biểu thức này trở thành một phát biểu có giá trị đúng/sai cụ thể khi ta gán \(c\) cho một cá thể, hoặc khi dùng lượng từ:

\[
\exists c\,\operatorname{Placed}(c,d01).
\]

Trong công thức sau:

\[
\forall c\Bigl(
\operatorname{Customer}(c)\rightarrow
\exists o\,(\operatorname{Order}(o)\land\operatorname{Placed}(c,o))
\Bigr),
\]

cả \(c\) và \(o\) đều **bị ràng buộc**. Lượng từ \(\forall c\) có phạm vi bao ngoài; \(\exists o\) có phạm vi nằm trong vế kết luận. Một công thức không còn biến tự do thường được gọi là **câu đóng** (*sentence*).

**Ngoặc có ý nghĩa:** \(\forall x(P(x)\rightarrow Q(x))\) khác với \((\forall x P(x))\rightarrow Q(x)\); ở biểu thức thứ hai, \(x\) trong \(Q(x)\) không được lượng từ bên trái ràng buộc. Trong thực hành, hãy dùng ngoặc đầy đủ để tránh phụ thuộc quy ước ưu tiên ký hiệu.

### 4.2. \(\forall c\exists o\) khác \(\exists o\forall c\)

Hai câu sau **không tương đương**:

**Câu A — Mỗi khách hàng có thể có một đơn riêng:**

\[
\forall c\left(
\operatorname{Customer}(c)\rightarrow
\exists o\,[\operatorname{Order}(o)\land\operatorname{Placed}(c,o)]
\right).
\]

**Câu B — Có cùng một đơn được mọi khách hàng đặt:**

\[
\exists o\left(
\operatorname{Order}(o)\land
\forall c\,[\operatorname{Customer}(c)\rightarrow\operatorname{Placed}(c,o)]
\right).
\]

Trong mô hình hữu hạn ở mục 1:

- **A đúng**: Lan đặt D01, Minh đặt D02; mỗi khách đều có một đơn, có thể **khác nhau**.
- **B sai**: không có một đơn nào được **cả Lan và Minh** cùng đặt.

Thứ tự của những lượng từ **khác loại** thường thay đổi ý nghĩa. Hai lượng từ cùng loại liên tiếp có thể đổi thứ tự, chẳng hạn \(\forall x\forall y\,R(x,y)\) tương đương \(\forall y\forall x\,R(x,y)\) khi các phạm vi vẫn như nhau.

### 4.3. Phủ định lượng từ

Hai quy tắc phủ định cơ bản là:

\[
\neg\forall x\,P(x)\ \equiv\ \exists x\,\neg P(x)
\]

và

\[
\neg\exists x\,P(x)\ \equiv\ \forall x\,\neg P(x).
\]

Vì vậy, **“Không phải khách nào cũng có đơn”** có thể viết:

\[
\exists c\left(
\operatorname{Customer}(c)\land
\neg\exists o\,[\operatorname{Order}(o)\land\operatorname{Placed}(c,o)]
\right).
\]

Đây là câu **“Có ít nhất một khách hàng không có đơn”**, không phải “Không khách nào có đơn”. Tương tự, “Không có khách nào đặt D01” là:

\[
\neg\exists c\,[\operatorname{Customer}(c)\land\operatorname{Placed}(c,d01)].
\]

Câu này **sai** trong mô hình ví dụ do có sự kiện `Placed(lan,d01)`.

### 4.4. “Nếu… thì…” không đồng nghĩa quan hệ nhân quả

Trong logic cổ điển, \(P\rightarrow Q\) tương đương \(\neg P\lor Q\). Nó biểu diễn **điều kiện suy luận**, không tự chứng minh P là nguyên nhân gây ra Q.

Ví dụ quy tắc:

\[
\forall o\left(
\operatorname{PriorityOrder}(o)\rightarrow\operatorname{NeedsReview}(o)
\right)
\]

nói rằng **đơn ưu tiên thì cần rà soát**. Từ `PriorityOrder(d01)` và quy tắc này ta suy ra `NeedsReview(d01)`; nhưng **không thể suy ngược** từ `NeedsReview(d01)` rằng `PriorityOrder(d01)`, vì một đơn có thể cần rà soát bởi lý do khác.

## 5. Quan hệ giữa thực thể và quy tắc suy luận

### 5.1. Thứ tự đối số là một phần ý nghĩa

Trong `Placed(lan,d01)`, đối số thứ nhất là **khách hàng**, đối số thứ hai là **đơn hàng**. `Placed(d01,lan)` là một công thức có đối số đảo chiều; về mặt cú pháp một miền, nó vẫn có thể viết được, nhưng **không tuân hợp đồng kiểu** trong mô hình nghiệp vụ. Phải kiểm tra **số ngôi (arity)** và **kiểu vai trò** của từng vị trí:

| Vị từ | Số ngôi | Diễn giải và vai trò đối số |
| --- | ---: | --- |
| `Customer(c)` | 1 | \(c\) là khách hàng |
| `Order(o)` | 1 | \(o\) là đơn hàng |
| `Placed(c,o)` | 2 | Khách \(c\) đặt đơn \(o\) |
| `StoredAt(o,k)` | 2 | Đơn \(o\) được lưu ở kho \(k\) |
| `LocatedIn(k,t)` | 2 | Kho \(k\) nằm ở thành phố \(t\) |
| `HasOrderIn(c,t)` | 2 | Khách \(c\) có đơn được lưu tại kho thuộc thành phố \(t\) |

Việc định nghĩa `HasOrderIn` như trên **không có nghĩa** khách đang ở thành phố \(t\), đơn được giao tới đó, hay đơn chỉ có thể thuộc một thành phố. Nó chỉ nói về **vị trí kho đang lưu đơn** theo các sự kiện đã biết.

### 5.2. Tạo tri thức mới từ ba quan hệ đã có

Xét quy tắc tổng quát:

> Nếu khách \(c\) đặt đơn \(o\), đơn \(o\) lưu tại kho \(k\) và kho \(k\) ở thành phố \(t\), thì khách \(c\) có đơn ở kho thuộc thành phố \(t\).

Viết bằng FOL:

\[
\begin{aligned}
\forall c\,\forall o\,\forall k\,\forall t\ \bigl(&
\operatorname{Placed}(c,o)\land
\operatorname{StoredAt}(o,k)\land
\operatorname{LocatedIn}(k,t)\\
&\rightarrow\operatorname{HasOrderIn}(c,t)\bigr).
\end{aligned}
\]

Để làm rõ kiểu dữ liệu, có thể bổ sung các điều kiện `Customer(c)`, `Order(o)`, `Warehouse(k)` và `City(t)` vào vế trái nếu chúng được lưu dưới dạng vị từ. Bài này dùng quy tắc rút gọn vì từng quan hệ đã được xác định vai trò đối số rõ ràng.

Áp dụng các sự kiện:

~~~text
Placed(lan, d01)
StoredAt(d01, k1)
LocatedIn(k1, ha_noi)
-------------------------------
HasOrderIn(lan, ha_noi)
~~~

Tương tự:

~~~text
Placed(minh, d02)
StoredAt(d02, k2)
LocatedIn(k2, da_nang)
---------------------------------
HasOrderIn(minh, da_nang)
~~~

Đây là **suy luận diễn dịch** từ các tiền đề đã được chấp nhận. Nó **không đòi huấn luyện mô hình dự đoán**. Nếu thông tin `LocatedIn(k1,ha_noi)` sai trong thực tế, kết luận có thể đúng về mặt suy diễn từ tiền đề nhưng không đúng với thế giới thực; độ tin cậy của **tri thức đầu vào** vẫn rất quan trọng.

### 5.3. Thế biến và hợp nhất

Với mẫu:

~~~text
Placed(c, o)
~~~

và sự kiện:

~~~text
Placed(lan, d01)
~~~

ta khớp được bằng phép thế \(\{c\mapsto lan,\ o\mapsto d01\}\). Khi áp dụng thêm:

~~~text
StoredAt(d01, k1)
LocatedIn(k1, ha_noi)
~~~

ta có thêm \(\{k\mapsto k1,\ t\mapsto ha\_noi\}\), từ đó suy ra `HasOrderIn(lan,ha_noi)`.

Trong các hệ thống logic, **hợp nhất (unification)** là thao tác tìm phép thế làm các biểu thức tương thích. Trường hợp trên chỉ cần khớp biến với hằng; các biểu thức có hàm lồng nhau hoặc biến ở nhiều vị trí đòi thuật toán hợp nhất tổng quát hơn.

### 5.4. Suy diễn tiến và suy diễn lùi

~~~mermaid
flowchart TD
    F["Sự kiện Placed, StoredAt, LocatedIn"] --> R["Quy tắc suy ra HasOrderIn"]
    R --> C["Kết luận HasOrderIn(lan, ha_noi)"]
    Q["Truy vấn HasOrderIn(lan, ha_noi)?"] --> B["Kiểm tra quy tắc để tìm tiền đề"]
    B --> V["Đối chiếu các sự kiện đã biết"]
~~~

- **Suy diễn tiến (forward chaining):** xuất phát từ các sự kiện hiện có, áp dụng luật phù hợp để tạo kết luận mới.
- **Suy diễn lùi (backward chaining):** bắt đầu từ truy vấn muốn chứng minh, tìm quy tắc có thể sinh kết luận đó, rồi lần lượt kiểm tra các tiền đề.

Quy tắc trên có dạng gần với **mệnh đề Horn xác định** (*definite Horn clause*): vế trái là các điều kiện kết hợp bằng “và”, vế phải là một kết luận. Dạng quy tắc này rất thuận tiện cho các hệ suy luận dựa trên luật. Không phải **mọi** công thức FOL đều chuyển trực tiếp thành quy tắc Horn mà không mất ý nghĩa.

## 6. Điều gì được suy ra và điều gì vẫn chưa biết?

Một kho tri thức \(KB\) chứa các sự kiện và quy tắc. Ký hiệu:

\[
KB \models Q
\]

nghĩa là **mọi mô hình** làm \(KB\) đúng cũng đều làm \(Q\) đúng: \(Q\) là **hệ quả logic** của \(KB\) (*semantic entailment*). Ký hiệu \(KB\vdash Q\) thường chỉ việc có một phép chứng minh \(Q\) từ \(KB\) trong một hệ quy tắc suy diễn.

Trong ví dụ, từ ba sự kiện về Lan và quy tắc ở mục 5, ta có thể kết luận:

\[
KB\models\operatorname{HasOrderIn}(lan,ha\_noi).
\]

Nhưng chỉ từ việc **không thấy** sự kiện `Placed(lan,d02)`, không được kết luận:

\[
KB\models\neg\operatorname{Placed}(lan,d02).
\]

### 6.1. Giả định thế giới mở và thế giới đóng

| Cách hiểu | Khi không có sự kiện `Placed(lan,d02)` | Dùng khi nào |
| --- | --- | --- |
| **Thế giới mở (Open World Assumption)** | **Chưa biết** Lan có đặt D02 hay không | Kho tri thức có thể chưa đầy đủ; suy luận FOL chung |
| **Thế giới đóng (Closed World Assumption)** | Có thể xử lý như **sai** theo quy ước truy vấn dữ liệu đã được xem là đầy đủ | Một số cơ sở dữ liệu hoặc hệ thống luật với phạm vi quản lý xác định |

**Thế giới đóng là một giả định bổ sung**, không phải quy tắc tự động có sẵn của logic vị từ cổ điển. Khi xây dựng hệ thống AI, phải ghi rõ nguồn dữ liệu có đủ để dùng cách hiểu “không ghi nhận = không tồn tại” hay không.

Điều này đặc biệt quan trọng với câu phủ định: “Không có khách nào chưa đặt đơn” và “Chưa tìm thấy khách chưa đặt đơn” **không đồng nghĩa** nếu kho dữ liệu có thể thiếu.

### 6.2. Quy tắc không tạo ra một đối tượng cụ thể từ hư không

Công thức:

\[
\forall c\left(
\operatorname{Customer}(c)\rightarrow
\exists o(\operatorname{Order}(o)\land\operatorname{Placed}(c,o))
\right)
\]

khẳng định rằng **mỗi khách phải có ít nhất một đơn**, nhưng không nói đơn có mã gì. Từ quy tắc này và `Customer(lan)`, ta biết **phải tồn tại** một đối tượng làm chứng cho \(o\), chứ không được tự khẳng định đó là `d01` nếu chưa có sự kiện liên hệ.

Trong suy luận tự động, việc xử lý đối tượng tồn tại có những kỹ thuật riêng (ví dụ *Skolemization* trong một số phương pháp chứng minh). Không được lẫn việc **có tồn tại một đối tượng theo logic** với việc **đã xác nhận danh tính một đối tượng trong dữ liệu**.

### 6.3. Nhất quán, chính xác và đầy đủ

- **Nhất quán:** tri thức không chứa các khẳng định trái ngược nhau theo cùng một cách diễn giải, chẳng hạn vừa `Placed(lan,d01)` vừa \(\neg\operatorname{Placed}(lan,d01)\).
- **Chính xác:** các sự kiện và quy tắc phù hợp với thực tế/quy định đã kiểm chứng.
- **Đầy đủ cho tác vụ:** tri thức có đủ phạm vi để trả lời câu hỏi được giao.

Trong logic cổ điển, cơ sở tri thức **mâu thuẫn** gây vấn đề nghiêm trọng cho hệ quả logic; cần xác định nguồn và xử lý xung đột, thay vì tiếp tục áp dụng luật một cách mù quáng. Trong hệ thống thực tế, còn có thể cần thời điểm hiệu lực, độ tin cậy và nguồn gốc của từng sự kiện.

## 7. Thực hành Python: đối chiếu lượng từ trên mô hình hữu hạn

Ta có thể mô phỏng **một mô hình hữu hạn được khai báo đầy đủ** bằng tập hợp Python. Đây là cách học trực quan về lượng từ và quan hệ, **không phải bộ chứng minh logic vị từ tổng quát**. Chạy mã bằng Python 3; không cần thư viện ngoài.

### 7.1. Khai báo miền và quan hệ

~~~python
# Các kiểu thực thể trong một mô hình hữu hạn giả định.
customers = {"lan", "minh"}
orders = {"d01", "d02"}
warehouses = {"k1", "k2"}
cities = {"ha_noi", "da_nang"}

# Quan hệ hai ngôi: mỗi phần tử tuple là một sự kiện đúng.
placed = {("lan", "d01"), ("minh", "d02")}
stored_at = {("d01", "k1"), ("d02", "k2")}
located_in = {("k1", "ha_noi"), ("k2", "da_nang")}

# Kiểm tra quy ước đối số của các quan hệ.
assert all(c in customers and o in orders for c, o in placed)
assert all(o in orders and k in warehouses for o, k in stored_at)
assert all(k in warehouses and t in cities for k, t in located_in)
~~~

Mỗi tuple đóng vai trò **một bộ thực thể thỏa vị từ tương ứng**. Ví dụ `("lan","d01") in placed` trả `True`. Trong cách kiểm tra này, Python xem tập hợp là dữ liệu **liệt kê đầy đủ các bộ đúng** trong mô hình nhỏ; cách nhìn đó khác với một kho tri thức thế giới mở mà ta chỉ có một số sự kiện đã biết.

### 7.2. Chuyển \(\forall\) và \(\exists\) thành all và any

Với danh sách hữu hạn, có thể đối chiếu:

| FOL (giới hạn trên tập đã biết) | Cách nghĩ trong Python |
| --- | --- |
| \(\forall c\in Customers:\ P(c)\) | `all(P(c) for c in customers)` |
| \(\exists o\in Orders:\ Q(o)\) | `any(Q(o) for o in orders)` |
| \(\forall c\exists o:\ R(c,o)\) | `all(any(R(c,o) for o in orders) for c in customers)` |
| \(\exists o\forall c:\ R(c,o)\) | `any(all(R(c,o) for c in customers) for o in orders)` |

~~~python
# A: Mỗi khách có ít nhất một đơn (các đơn có thể khác nhau).
each_customer_has_order = all(
    any((c, o) in placed for o in orders)
    for c in customers
)

# B: Có một đơn duy nhất được mọi khách cùng đặt.
same_order_for_all = any(
    all((c, o) in placed for c in customers)
    for o in orders
)

# Có ít nhất một đơn được lưu ở kho K2.
exists_order_at_k2 = any(
    (o, "k2") in stored_at for o in orders
)

print("Mỗi khách có ít nhất một đơn:", each_customer_has_order)
print("Có cùng một đơn cho mọi khách:", same_order_for_all)
print("Có đơn ở kho K2:", exists_order_at_k2)

assert each_customer_has_order is True
assert same_order_for_all is False
assert exists_order_at_k2 is True
~~~

Kết quả lần lượt là **True, False, True**. Cần để ý rằng `all([])` trả `True` và `any([])` trả `False` theo quy ước toán học cho phép hội/tuyển rỗng. Nếu một tập như `customers` rỗng vì lỗi thu thập dữ liệu, kết quả “mọi khách đều…” có thể **đúng một cách rỗng** (*vacuous truth*); nên kiểm tra quy mô dữ liệu trước khi diễn giải nghiệp vụ.

### 7.3. Sinh quan hệ mới bằng quy tắc suy luận

~~~python
# Suy ra HasOrderIn(c,t) từ ba quan hệ nguồn.
has_order_in = {
    (c, t)
    for c, o in placed
    for stored_order, k in stored_at
    for warehouse, t in located_in
    if o == stored_order and k == warehouse
}

print("Quan hệ suy ra:", sorted(has_order_in))
# [('lan', 'ha_noi'), ('minh', 'da_nang')]

assert has_order_in == {
    ("lan", "ha_noi"),
    ("minh", "da_nang"),
}
~~~

Vòng lặp trên diễn đạt một phép **kết nối các quan hệ theo biến chung**; với dữ liệu lớn, các phép `join` trong cơ sở dữ liệu thường phù hợp hơn việc duyệt tích Descartes bằng Python. Mục đích của ví dụ là thấy được vì sao luật phải nối đúng các khóa `o` và `k` trước khi tạo kết luận.

**Giới hạn quan trọng:** chương trình chỉ kiểm tra/sinh kết quả trên các tập hữu hạn ta đã khai báo. Nó không chứng minh một công thức đúng trong **mọi cách diễn giải** của FOL, không phát hiện đầy đủ mọi hệ quả của luật tùy ý, cũng không xác minh sự kiện có đúng trong thế giới thực hay không.

## 8. Các lỗi thường gặp và cách sửa

| Lỗi | Ví dụ sai hoặc suy diễn sai | Cách hiểu/sửa |
| --- | --- | --- |
| Nhầm \(\forall\) với \(\exists\) | “Có khách đặt đơn” viết thành “mọi khách đặt đơn” | Chọn lượng từ theo đúng “có ít nhất một” hay “mọi” |
| Nhầm \(\land\) với \(\rightarrow\) | \(\forall c(Customer(c)\land HasOrder(c))\) để nói “mọi khách…” | Dùng \(\forall c(Customer(c)\rightarrow HasOrder(c))\) |
| Đổi thứ tự lượng từ khác loại | \(\exists o\forall c\) thay cho \(\forall c\exists o\) | Kiểm tra “một đối tượng chung” hay “mỗi đối tượng một cái” |
| Đảo vị trí đối số | `Placed(d01,lan)` | Nêu rõ vai trò đối số: `Placed(customer,order)` |
| Coi \(\exists\) là “duy nhất” | Từ “tồn tại đơn” kết luận “chỉ một đơn” | Thêm điều kiện mọi đối tượng thỏa đều bằng đối tượng đã chọn |
| Bỏ qua phạm vi biến | Lượng từ chỉ bao một phần, còn biến tự do ngoài ngoặc | Dùng ngoặc và kiểm tra biến nào đã bị ràng buộc |
| Suy ngược kéo theo | Từ \(P\rightarrow Q\) và \(Q\) suy ra \(P\) | Đó không phải quy tắc suy luận hợp lệ; cần thêm tiền đề |
| Coi thiếu sự kiện là phủ định | Không thấy `Placed(lan,d02)` nên khẳng định \(\neg Placed(lan,d02)\) | Phải biết có áp dụng thế giới đóng hay không |
| Đồng nhất tên của hai loại thực thể | Dùng cùng một hằng làm khách và đơn mà không có quy ước | Định nghĩa miền, định danh và ràng buộc kiểu rõ ràng |
| Gọi đánh giá mô hình hữu hạn là chứng minh tổng quát | Một ví dụ Python trả `True` nên khẳng định định lý đúng mọi mô hình | Phân biệt **đúng trong mô hình cụ thể** với **đúng về logic trong mọi mô hình** |

Một **phát biểu nghiệp vụ rõ nghĩa** giúp tránh lỗi logic tốt hơn việc cố bắt đầu bằng ký hiệu. Hãy viết câu tự nhiên trước, chỉ ra đối tượng và mối quan hệ, rồi đặt lượng từ, ngoặc và luật suy diễn.

## 9. Bài tập tự luyện

Sử dụng bộ sự kiện giả định ở mục 1. Ở các câu yêu cầu giá trị đúng/sai, hãy hiểu đây là **mô hình hữu hạn đúng bằng các thực thể và bộ quan hệ đã liệt kê**; ở câu hỏi về hệ quả từ kho tri thức mở, hãy áp dụng ngữ nghĩa logic FOL thông thường.

### Bài 1 — Dịch ngôn ngữ tự nhiên

Hãy viết công thức FOL, dùng các vị từ đã định nghĩa:

a. Có ít nhất một khách hàng đặt đơn D02.

b. Mọi đơn hàng đều được lưu tại ít nhất một kho.

c. Không có đơn nào được lưu tại kho K1.

d. Lan chỉ đặt một đơn hàng (đúng một).

### Bài 2 — Thứ tự lượng từ

Hai công thức:

\[
A:\ \forall c(\operatorname{Customer}(c)\rightarrow
\exists o(\operatorname{Order}(o)\land\operatorname{Placed}(c,o)))
\]

\[
B:\ \exists o(\operatorname{Order}(o)\land
\forall c(\operatorname{Customer}(c)\rightarrow\operatorname{Placed}(c,o)))
\]

a. Công thức nào đúng trong mô hình hữu hạn ở mục 1?

b. Nếu thêm `Placed(minh,d01)`, B có đúng không? Vì sao?

c. Nếu thêm một khách `hoa` nhưng không thêm đơn nào, A có còn đúng trong mô hình hữu hạn không?

### Bài 3 — Phạm vi và phủ định

a. Trong \(\forall c(Customer(c)\rightarrow Placed(c,o))\), biến nào tự do?

b. Viết lại phủ định của:

\[
\forall c\,[Customer(c)\rightarrow
\exists o\,(Order(o)\land Placed(c,o))].
\]

c. Nêu sự khác biệt giữa “Không phải khách nào cũng có đơn” và “Không khách nào có đơn”.

### Bài 4 — Suy ra quan hệ mới

Cho quy tắc:

\[
\forall c,o,k,t\,[
(Placed(c,o)\land StoredAt(o,k)\land LocatedIn(k,t))
\rightarrow HasOrderIn(c,t)].
\]

a. Từ ba quan hệ của Minh trong mục 1, kết luận gì?

b. Nếu xóa sự kiện `LocatedIn(k2,da_nang)` khỏi kho tri thức **mở**, có thể suy ra `¬HasOrderIn(minh,da_nang)` không?

c. Nếu có thêm `StoredAt(d01,k2)`, có thể suy ra quan hệ nào mới cho Lan? (Giữ các sự kiện khác.)

### Bài 5 — Tìm lỗi trong mô hình

Một hệ thống ghi `Placed(d02,minh)` nhưng quy định vị từ `Placed(customer,order)`. Đồng thời, hệ thống suy luận từ `NeedsReview(d01)` và luật `PriorityOrder(o) → NeedsReview(o)` rằng `PriorityOrder(d01)`.

Hãy chỉ ra **hai lỗi độc lập**, giải thích chúng thuộc loại lỗi nào và cách sửa.

### Gợi ý tự đối chiếu

**Bài 1.** a. \(\exists c(Customer(c)\land Placed(c,d02))\). b. \(\forall o(Order(o)\rightarrow\exists k(Warehouse(k)\land StoredAt(o,k)))\). c. \(\neg\exists o(Order(o)\land StoredAt(o,k1))\) — **sai trong mô hình ví dụ** vì D01 ở K1. d. \(\exists o(Order(o)\land Placed(lan,o)\land\forall q((Order(q)\land Placed(lan,q))\rightarrow q=o))\).

**Bài 2.** a. **A đúng, B sai**. b. **B đúng** trong mô hình mới vì D01 khi đó được cả Lan và Minh đặt. c. **A sai** trong mô hình mới vì Hoa không có đơn nào.

**Bài 3.** a. \(o\) tự do; \(c\) bị \(\forall c\) ràng buộc. b. \(\exists c(Customer(c)\land\neg\exists o(Order(o)\land Placed(c,o)))\). c. Câu đầu chỉ cần **ít nhất một khách không có đơn**; câu sau nói **mọi khách đều không có đơn**.

**Bài 4.** a. `HasOrderIn(minh,da_nang)`. b. **Không**; thiếu một sự kiện chưa cho phép suy ra phủ định trong thế giới mở. c. Suy ra thêm `HasOrderIn(lan,da_nang)` do D01 được lưu ở K2 và K2 ở Đà Nẵng; điều đó không tự xóa `HasOrderIn(lan,ha_noi)` nếu vẫn giữ sự kiện D01 ở K1.

**Bài 5.** Lỗi thứ nhất là **đảo thứ tự đối số**, phải dùng `Placed(minh,d02)` nếu Minh đặt D02. Lỗi thứ hai là **khẳng định tiền đề từ kết luận**: từ `PriorityOrder→NeedsReview` cùng `NeedsReview` không được suy ra `PriorityOrder`. Chỉ suy ra `NeedsReview(d01)` từ `PriorityOrder(d01)` và luật, hoặc thêm một quy tắc đảo chiều nếu nghiệp vụ thực sự bảo đảm và đã được xác nhận.

## Tổng kết

Logic vị từ giúp chuyển câu tự nhiên thành tri thức có thể kiểm tra bằng cách nêu rõ **miền xét, thực thể, vị từ, quan hệ, biến và lượng từ**. Phát biểu với \(\forall\) có nghĩa “mọi”, với \(\exists\) có nghĩa “có ít nhất một”; **phạm vi và thứ tự lượng từ quyết định ý nghĩa**. Các sự kiện kết hợp với luật có thể dẫn tới kết luận mới, như suy ra thành phố của kho đang lưu đơn do một khách đặt. Tuy nhiên, **không có thông tin** khác với **có thông tin phủ định**, và việc một công thức đúng trong mô hình hữu hạn không đủ để chứng minh nó đúng trong mọi mô hình. Trong **AI_MACHINE_LEARNING**, mô hình hóa tri thức rõ ràng là nền tảng để xây dựng hệ suy luận đáng tin cậy, kết hợp đúng với tìm kiếm hoặc dữ liệu học máy khi bài toán cần đến chúng.
