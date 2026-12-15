# Phụ thuộc nối và giới thiệu dạng chuẩn thứ năm (5NF)

Giả sử một doanh nghiệp quản lý **nhà cung cấp**, **linh kiện** và **dự án**. Một nhà cung cấp có thể cung ứng một số linh kiện, được phép tham gia một số dự án; mỗi dự án lại cần một số linh kiện. Doanh nghiệp muốn tìm những bộ ba **(nhà cung cấp, linh kiện, dự án)** đáp ứng đồng thời ba điều kiện này.

Ta có thể lưu trực tiếp từng bộ ba trong một bảng, hoặc lưu ba quan hệ đôi rồi **nối (JOIN)** để tạo bộ ba hợp lệ. Hai cách ấy có luôn tương đương không? **Không.** Chúng chỉ tương đương nếu một **quy tắc nghiệp vụ** xác nhận rằng mọi bộ ba có đủ ba quan hệ đôi đều hợp lệ, và không tồn tại ràng buộc riêng nào phụ thuộc vào cả ba yếu tố.

Đây là trực giác của **phụ thuộc nối (join dependency, JD)**, khái niệm trung tâm khi tìm hiểu **dạng chuẩn thứ năm (Fifth Normal Form, 5NF)**, còn gọi là **Project-Join Normal Form (PJNF)**.

Trong chương **Chuẩn hóa dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**, bài học kết nối JD/5NF với thiết kế quan hệ, khóa, phụ thuộc hàm, ràng buộc toàn vẹn, SQL và cách lựa chọn lược đồ cho hệ tác nghiệp. Mục tiêu là **biết khi nào tách một quan hệ thành nhiều phép chiếu rồi nối lại là đúng về ngữ nghĩa**, thay vì áp dụng “càng nhiều bảng càng chuẩn” một cách máy móc.

## 1. Kiến thức nền: quan hệ, phép chiếu và phép nối

Trong mô hình quan hệ, một **quan hệ** là một tập các bộ giá trị (tuples) trên những thuộc tính đã xác định. Ví dụ quan hệ:

```text
Eligible(S, P, J)

S = Supplier (nhà cung cấp)
P = Part     (linh kiện)
J = Project  (dự án)
```

Mỗi bộ `(S, P, J)` có thể được hiểu là “nhà cung cấp S được phép cung ứng linh kiện P cho dự án J”, **nếu đó là ngữ nghĩa đã được nghiệp vụ thống nhất**.

Hai phép toán cốt lõi:

- **Phép chiếu (projection)** `π_{S,P}(Eligible)`: lấy những cặp giá trị `(S,P)` xuất hiện trong quan hệ, về mặt tập hợp loại bỏ bộ trùng nhau.
- **Phép nối tự nhiên (natural join)** `R1 ⋈ R2`: ghép các bộ có giá trị bằng nhau trên các thuộc tính cùng tên, tạo các bộ trên hợp thuộc tính.

Ví dụ:

```text
π_{S,P}(Eligible)   = các cặp (nhà cung cấp, linh kiện)
π_{S,J}(Eligible)   = các cặp (nhà cung cấp, dự án)
π_{P,J}(Eligible)   = các cặp (linh kiện, dự án)
```

Trong SQL, phép chiếu theo **ngữ nghĩa tập hợp** có thể viết bằng `SELECT DISTINCT`:

```sql
SELECT DISTINCT supplier_id, part_id
FROM eligible_assignments;
```

Ở đây `eligible_assignments` là tên bảng hoặc khung nhìn giả định sẽ được minh họa rõ trong các phần sau. Cần nhớ rằng **SQL mặc định có thể giữ các hàng trùng (bag/multiset)** khi `SELECT` không có `DISTINCT`, còn lập luận chuẩn hóa quan hệ thường dựa trên ngữ nghĩa tập hợp.

**Điểm phân biệt:** phép chiếu **loại bỏ thông tin về sự kết hợp đầy đủ giữa các thuộc tính đã bị tách**; phép nối chỉ có thể khôi phục thông tin nếu có ràng buộc đủ mạnh để biết những tổ hợp nào thực sự hợp lệ.

## 2. Định nghĩa phụ thuộc nối

Cho lược đồ quan hệ `R(U)` với tập thuộc tính `U`. Giả sử các tập thuộc tính `R1, R2, ..., Rn` đều là tập con của `U` và hợp của chúng bằng `U`.

Quan hệ thỏa **phụ thuộc nối** ký hiệu:

```text
*{R1, R2, ..., Rn}
```

nếu với **mọi trạng thái hợp lệ** `r` của quan hệ, luôn có:

```text
r = π_R1(r) ⋈ π_R2(r) ⋈ ... ⋈ π_Rn(r)
```

Tức là: **chiếu quan hệ lên những nhóm thuộc tính được chỉ định rồi nối tự nhiên trở lại thì nhận đúng quan hệ ban đầu** — không thiếu bộ hợp lệ và không sinh bộ giả.

Với ví dụ ba thuộc tính:

```text
JD: *{SP, SJ, PJ}

Eligible(S,P,J)
  = π_SP(Eligible)
    ⋈ π_SJ(Eligible)
    ⋈ π_PJ(Eligible)
```

### 2.1. Cần phân biệt điều kiện cần và đủ

Nếu một bộ ba `(S,P,J)` có trong `Eligible`, **chắc chắn** ba cặp `(S,P)`, `(S,J)` và `(P,J)` xuất hiện trong ba phép chiếu của nó.

Nhưng chiều ngược lại **không tự đúng**: ba cặp cùng tồn tại có thể đến từ **ba bộ ba khác nhau**; khi nối, chúng tạo một bộ ba chưa chắc có trong quan hệ ban đầu.

JD `*{SP,SJ,PJ}` khẳng định **chiều ngược cũng đúng** theo quy tắc nghiệp vụ:

> Một bộ ba được phép khi và chỉ khi tất cả ba cặp tương ứng đều được phép.

Nếu còn một lý do khác để từ chối riêng bộ ba, dù cả ba cặp đều hợp lệ, thì JD này **không đúng** cho quan hệ đó.

### 2.2. Phụ thuộc nối tầm thường và không tầm thường

Một JD là **tầm thường (trivial)** nếu trong các thành phần của nó đã có **toàn bộ tập thuộc tính `U`** của quan hệ. Ví dụ:

```text
*{SPJ, SP}
```

Việc nối `Eligible(S,P,J)` với chính phép chiếu `SP` của nó không đặt ra một ràng buộc nghiệp vụ mới.

JD `*{SP,SJ,PJ}` trên lược đồ `SPJ` là **không tầm thường**: không thành phần nào chứa đầy đủ cả ba thuộc tính. Nó có thể là một ràng buộc thực sự cần được chứng minh từ miền nghiệp vụ.

### 2.3. JD là quy tắc trên mọi trạng thái hợp lệ

Một ảnh chụp dữ liệu tình cờ thỏa công thức phép nối **không đủ** chứng minh phụ thuộc nối luôn đúng. Phải hỏi:

**“Có tồn tại một trạng thái hợp lệ nào mà ba cặp cùng được phép, nhưng tổ hợp bộ ba không được phép không?”**

Nếu có, JD `*{SP,SJ,PJ}` bị bác bỏ. Đây cũng chính là cách kiểm tra một giả định phụ thuộc hàm: phải xét **mọi trường hợp nghiệp vụ cho phép**, không chỉ dữ liệu hiện có.

## 3. Tình huống nghiệp vụ khiến phụ thuộc nối hợp lệ

Giả sử doanh nghiệp có **ba sự thật độc lập theo cặp**:

1. `SupplierPart(S,P)`: nhà cung cấp `S` có năng lực và được phép bán linh kiện `P`.
2. `SupplierProject(S,J)`: nhà cung cấp `S` được duyệt tham gia dự án `J`.
3. `ProjectPart(P,J)`: dự án `J` sử dụng và cho phép đặt linh kiện `P`.

**Quy tắc nghiệp vụ được xác nhận rõ:**

> S được phép cung ứng P cho J **khi và chỉ khi** cả `SupplierPart(S,P)`, `SupplierProject(S,J)` và `ProjectPart(P,J)` đều tồn tại; không có lệnh cấm, hạn mức, hợp đồng hoặc điều kiện riêng cho đúng bộ ba (S,P,J).

Với quy tắc này, quan hệ các **bộ ba đủ điều kiện** có thể **suy ra** từ ba quan hệ đôi. Không cần lưu thêm từng bộ ba như một sự thật độc lập.

**Cảnh báo về ngữ nghĩa:** “đủ điều kiện cung ứng” hoàn toàn khác “đã thực sự giao hàng”. Việc nhà cung cấp được phép bán một linh kiện và tham gia dự án **không chứng minh đã có giao dịch**, giao bao nhiêu, giao lúc nào hay giá bao nhiêu. Một giao hàng thực tế có thể cần thực thể giao dịch với ID và thuộc tính lịch sử riêng.

### 3.1. Bảng bộ ba hợp lệ

Trong ví dụ đơn giản, có hai nhà cung cấp `S1`, `S2`; hai linh kiện `P1`, `P2`; hai dự án `J1`, `J2`.

Quan hệ `Eligible(S,P,J)` chứa:

| S | P | J | Giải thích |
| --- | --- | --- | --- |
| S1 | P1 | J1 | S1 được phép cung ứng P1 cho J1. |
| S1 | P1 | J2 | S1 được phép cung ứng P1 cho J2. |
| S1 | P2 | J1 | S1 được phép cung ứng P2 cho J1. |
| S2 | P1 | J1 | S2 được phép cung ứng P1 cho J1. |

**Không có** bộ `(S1,P2,J2)` vì `P2` chưa được dự án `J2` chấp nhận. Các bộ còn lại vắng mặt do không đủ một hoặc nhiều cặp tương ứng.

### 3.2. Chiếu thành ba quan hệ đôi

**`SupplierPart(S,P)`:**

| S | P |
| --- | --- |
| S1 | P1 |
| S1 | P2 |
| S2 | P1 |

**`SupplierProject(S,J)`:**

| S | J |
| --- | --- |
| S1 | J1 |
| S1 | J2 |
| S2 | J1 |

**`ProjectPart(P,J)`:**

| P | J |
| --- | --- |
| P1 | J1 |
| P1 | J2 |
| P2 | J1 |

Ba bảng này mô tả **ba loại quan hệ thực sự có trong nghiệp vụ**. Với quy tắc “đủ cả ba cặp là đủ điều kiện”, chúng là nguồn dữ liệu đơn giản và rõ nghĩa.

## 4. Ghép ba phép chiếu: thấy rõ JD hoạt động ra sao

Trước hết nối `SupplierPart` với `SupplierProject` theo `S`:

```text
SupplierPart(S,P) ⋈ SupplierProject(S,J)
```

Kết quả trung gian:

| S | P | J | Có hợp lệ cuối cùng? |
| --- | --- | --- | --- |
| S1 | P1 | J1 | Có |
| S1 | P1 | J2 | Có |
| S1 | P2 | J1 | Có |
| S1 | **P2** | **J2** | **Không**, vì thiếu cặp (P2,J2). |
| S2 | P1 | J1 | Có |

Hai bảng đầu **chưa đủ để khôi phục đúng**: chúng tạo ra bộ trung gian `(S1,P2,J2)`. Khi nối tiếp với `ProjectPart(P,J)`, bộ đó bị loại vì `(P2,J2)` không có trong bảng thứ ba.

Kết quả cuối:

```text
SupplierPart(S,P)
   ⋈ SupplierProject(S,J)
   ⋈ ProjectPart(P,J)

= {
  (S1,P1,J1),
  (S1,P1,J2),
  (S1,P2,J1),
  (S2,P1,J1)
}
```

Kết quả **trùng chính xác** với bốn bộ của `Eligible`.

```mermaid
flowchart TD
    A["SupplierPart(S,P): 3 cặp"] --> D["JOIN theo S: 5 bộ ba tạm"]
    B["SupplierProject(S,J): 3 cặp"] --> D
    D --> E["JOIN theo (P,J)"]
    C["ProjectPart(P,J): 3 cặp"] --> E
    E --> F["4 bộ ba đủ điều kiện"]
    E --> G["Loại (S1,P2,J2) vì thiếu (P2,J2)"]
```

Trong **trạng thái dữ liệu này**, phép nối ba phép chiếu không tạo bộ giả. Dưới **quy tắc nghiệp vụ ở phần 3**, tính chất ấy đúng với mọi trạng thái hợp lệ, nên ta có JD `*{SP,SJ,PJ}`.

### 4.1. Vì sao không thể chỉ giữ hai quan hệ đôi?

Nếu chỉ giữ `SupplierPart(S,P)` và `SupplierProject(S,J)`, ta không có thông tin `ProjectPart(P,J)` để loại `(S1,P2,J2)`. Một phép nối hai bảng chưa đủ diễn đạt “dự án ấy thực sự chấp nhận linh kiện ấy”.

Tương tự, chỉ nối các cặp `SP` với `PJ` hoặc `SJ` với `PJ` có thể tạo những bộ ba thiếu xác nhận của cặp còn lại. Một JD cần **đúng các thành phần của nó**, không được tự ý bỏ một phép chiếu chỉ vì số bảng ít hơn.

## 5. Phản ví dụ: khi phép nối sinh bộ ba giả

Hãy thay đổi **ý nghĩa nghiệp vụ**. Giả sử đây không phải “các tổ hợp được phép”, mà là **các phân công thực tế đã được phê duyệt riêng cho từng bộ ba**. Dữ liệu chỉ có ba hàng:

| S | P | J |
| --- | --- | --- |
| S1 | P1 | J2 |
| S1 | P2 | J1 |
| S2 | P1 | J1 |

Riêng bộ `(S1,P1,J1)` **không được duyệt**, dù S1 có khả năng cung ứng P1, S1 có tham gia J1 và J1 có dùng P1.

Nếu chiếu ba hàng thành các cặp:

```text
SP = {(S1,P1), (S1,P2), (S2,P1)}
SJ = {(S1,J1), (S1,J2), (S2,J1)}
PJ = {(P1,J1), (P1,J2), (P2,J1)}
```

ta nhận **đúng ba bảng cặp giống hệt phần 3**, vì mỗi cặp của bộ `(S1,P1,J1)` đã xuất hiện ở một bộ ba khác.

Nối lại ba bảng ấy sẽ tạo **bốn** hàng, bao gồm bộ:

```text
(S1, P1, J1) — bộ không được duyệt trong dữ liệu ban đầu
```

Đó là **bộ giả do phép nối (spurious tuple)** so với tập phân công thực tế. Quan hệ ba hàng này **không thỏa** JD `*{SP,SJ,PJ}`.

### 5.1. Ý nghĩa của phản ví dụ

Hai tập bộ ba khác nhau — bộ bốn hàng ở phần 3 và bộ ba hàng ở phần 5 — có **cùng ba phép chiếu hai thuộc tính**. Vì vậy, nếu nghiệp vụ cho phép cả hai trạng thái thì **không thể khôi phục đúng bộ ba gốc chỉ bằng ba quan hệ đôi**.

Ta cần biết liệu **sự có mặt hoặc vắng mặt của chính bộ ba** có phải một sự thật nghiệp vụ độc lập hay không. Nếu có, việc lưu quan hệ ba ngôi là hợp lý, và việc phân rã chỉ thành ba quan hệ đôi làm mất thông tin.

### 5.2. Quy tắc “ba cặp đủ” phải được xác nhận

Các câu hỏi dùng để bác bỏ JD:

- Có trường hợp S được phép bán P, S được phép tham gia J và J cần P, **nhưng S vẫn bị cấm bán P cho J** vì điều khoản hợp đồng không?
- Có thể duyệt hoặc hủy một **phân công bộ ba cụ thể** mà vẫn giữ nguyên cả ba cặp không?
- Cùng một S–P–J có nhiều lần giao, mỗi lần có ngày và số lượng khác nhau không?
- Có hạn mức, giá, thời gian hiệu lực hay quy tắc phê duyệt phụ thuộc vào **đồng thời ba yếu tố** không?

Nếu trả lời **có** cho những tình huống làm xuất hiện một ràng buộc độc lập ở mức bộ ba, không được tự khẳng định quan hệ ba ngôi thỏa `*{SP,SJ,PJ}`.

**Kết luận trung gian:** **Dữ liệu mẫu chỉ giúp minh họa hoặc tìm phản ví dụ; nghiệp vụ mới quyết định JD.**

## 6. Phụ thuộc hàm, phụ thuộc đa trị và phụ thuộc nối khác gì nhau?

### 6.1. Phụ thuộc hàm (FD)

```text
X → Y
```

Nghĩa là hai hàng cùng X phải cùng Y. Ví dụ, trong bảng danh mục sản phẩm hiện tại:

```text
product_id → product_name
```

FD nói về **giá trị được xác định duy nhất**, không trực tiếp nói một quan hệ có thể tách rồi nối lại không.

### 6.2. Phụ thuộc đa trị (MVD)

```text
X ↠ Y
```

Trực giác: với một X cố định, tập giá trị Y **độc lập** với các thuộc tính còn lại của quan hệ. Trên lược đồ `R(X,Y,Z)`, một MVD phù hợp có thể cho phép:

```text
R(X,Y,Z) = π_XY(R) ⋈ π_XZ(R)
```

Ví dụ một nhân viên có nhiều kỹ năng và nhiều ngôn ngữ, **mọi kỹ năng đều kết hợp độc lập với mọi ngôn ngữ**:

| employee | skill | language |
| --- | --- | --- |
| E1 | SQL | vi |
| E1 | SQL | en |
| E1 | Python | vi |
| E1 | Python | en |

Nếu không có ràng buộc riêng giữa kỹ năng và ngôn ngữ, có thể lưu `EmployeeSkill(employee,skill)` và `EmployeeLanguage(employee,language)` rồi nối lại. Đây là kiểu vấn đề đặc trưng mà **4NF** hướng tới.

**Cẩn trọng:** nếu một nhân viên chỉ dùng **một số** kỹ năng bằng một số ngôn ngữ, bảng ba thuộc tính có thể chứa chính các tổ hợp có ý nghĩa; không được tự coi mọi kết hợp là hợp lệ.

### 6.3. Phụ thuộc nối (JD)

JD tổng quát hóa ý tưởng phân rã không mất mát thành **hai hoặc nhiều phép chiếu**. Một dạng MVD trên ba nhóm thuộc tính có thể được diễn đạt bằng JD **hai thành phần**; JD `*{SP,SJ,PJ}` đòi hỏi **ba** phép chiếu đôi.

| Loại ràng buộc | Ví dụ | Điểm cần nhớ |
| --- | --- | --- |
| FD | `product_id → product_name` | Một X có tối đa một Y hợp lệ. |
| MVD | `employee ↠ skill` | Tập Y độc lập với các thuộc tính khác theo quy tắc nghiệp vụ; liên quan 4NF. |
| JD | `*{SP,SJ,PJ}` | Toàn bộ quan hệ được tái tạo từ JOIN các phép chiếu; liên quan 5NF. |

### 6.4. Vì sao trường hợp S–P–J mang tinh thần 5NF?

Trong bốn bộ ở phần 3:

- `S1` có cả `P1` và `P2`, lại có `J1` và `J2`, **nhưng không có** `(S1,P2,J2)`. Vậy không thể coi P và J **hoàn toàn độc lập khi cố định S**.
- `P1` có cả `S1` và `S2`, lại có `J1` và `J2`, **nhưng không có** `(S2,P1,J2)`. Vậy S và J không độc lập khi cố định P.
- `J1` có cả `S1` và `S2`, lại có `P1` và `P2`, **nhưng không có** `(S2,P2,J1)`. Vậy S và P không độc lập khi cố định J.

Vì thế, các phép phân rã **hai phần thông thường** không diễn đạt được đúng quan hệ, nhưng **ba phép chiếu `SP`, `SJ`, `PJ` có thể** làm được theo JD. Đó là kiểu phụ thuộc nối tinh tế mà phân tích chỉ dựa vào FD và MVD có thể bỏ sót.

## 7. Dạng chuẩn thứ năm (5NF) được định nghĩa thế nào?

Một lược đồ quan hệ ở **5NF / PJNF** khi **mọi phụ thuộc nối không tầm thường đúng trên lược đồ đều là hệ quả của các khóa ứng viên** của lược đồ ấy.

Diễn đạt thực hành:

> Không còn một quy tắc phụ thuộc nối không tầm thường, độc lập với việc xác định khóa, buộc chúng ta phải phân rã quan hệ thêm để tránh dư thừa do những tổ hợp quan hệ không cần lưu lặp.

Định nghĩa này **không nói rằng mọi bảng ba cột đều phải tách thành ba bảng**, cũng **không nói chỉ cần có khóa chính là tự động đạt 5NF**.

### 7.1. Khóa ứng viên của quan hệ S–P–J

Trong quan hệ `Eligible(S,P,J)` ở phần 3, giả định **không có phụ thuộc hàm không tầm thường** giữa các thuộc tính:

- `S` không xác định `P` hoặc `J`.
- `P` không xác định `S` hoặc `J`.
- `J` không xác định `S` hoặc `P`.
- `(S,P)` không xác định `J` vì `(S1,P1)` xuất hiện với cả J1 và J2.
- `(S,J)` không xác định `P` vì `(S1,J1)` xuất hiện với cả P1 và P2.
- `(P,J)` không xác định `S` vì `(P1,J1)` xuất hiện với cả S1 và S2.

Vì vậy, **cả bộ ba `(S,P,J)`** mới là khóa ứng viên của bảng ba thuộc tính theo các giả định này.

Nếu khai báo:

```sql
PRIMARY KEY (supplier_id, part_id, project_id)
```

DBMS ngăn lưu trùng **cùng một bộ ba**, nhưng vẫn cho phép trạng thái ba hàng ở phần 5. Nói cách khác, **khóa bộ ba không suy ra được JD `*{SP,SJ,PJ}`**; JD là một quy tắc bổ sung của nghiệp vụ.

### 7.2. Vì sao bảng bộ ba có thể chưa đạt 5NF?

Nếu nghiệp vụ xác nhận JD `*{SP,SJ,PJ}` cho **mọi trạng thái hợp lệ**, trong khi JD ấy **không được suy ra chỉ từ khóa ứng viên `SPJ`**, thì bảng bộ ba mang một **phụ thuộc nối không tầm thường chưa được khóa giải thích**. Theo định nghĩa, lược đồ ấy **chưa đạt 5NF**.

Ta có thể phân rã thành:

```text
SupplierPart(S,P)
SupplierProject(S,J)
ProjectPart(P,J)
```

Ba bảng hai thuộc tính ghi nhận đúng ba sự thật nghiệp vụ cơ sở; quan hệ bộ ba đủ điều kiện được **tính bằng JOIN**. Trong ví dụ này, ba bảng đơn giản ấy không còn phụ thuộc nối ba phía như bảng ban đầu.

### 7.3. Vì sao mẫu dữ liệu không đủ kết luận “đạt 5NF”?

Muốn khẳng định một lược đồ đạt 5NF phải xét **các JD đúng theo nghiệp vụ**, không chỉ kiểm tra dữ liệu tại một thời điểm. Một bảng có thể trông không lặp dữ liệu, không có FD không khóa và đã đạt 4NF, nhưng vẫn có một JD ba thành phần do quy tắc kinh doanh.

Ngược lại, một bảng bộ ba **hoàn toàn có thể ở 5NF** nếu quan hệ bộ ba là một sự thật độc lập, không có JD không tầm thường nào ngoài các hệ quả của khóa. **5NF không bắt buộc tách những sự thật nghiệp vụ thực sự cần lưu ở mức bộ ba.**

## 8. Tính nối không mất mát và bảo toàn phụ thuộc

Khi phân rã một quan hệ, hai tiêu chí đáng quan tâm:

### 8.1. Nối không mất mát (lossless-join decomposition)

Với `R` và các quan hệ chiếu `R1, R2, ...`, phân rã **không mất mát** nếu nối chúng lại cho **đúng** các hàng của `R` trong **mọi trạng thái hợp lệ**:

```text
R = R1 ⋈ R2 ⋈ ... ⋈ Rn
```

Đây chính là nội dung JD tương ứng. Nếu JOIN sinh thêm bộ không tồn tại trong dữ liệu gốc thì phân rã là **có mất mát thông tin** — dù nghe ngược tai, “mất mát” ở đây có thể biểu hiện bằng **thêm bộ giả**, vì ta đã mất thông tin rằng một tổ hợp **không được phép**.

### 8.2. Bảo toàn phụ thuộc (dependency preservation)

Phân rã **bảo toàn phụ thuộc** khi những ràng buộc cần duy trì có thể được suy ra/kiểm tra từ các ràng buộc trên những bảng sau phân rã mà không cần tái dựng toàn bộ bảng gốc để kiểm tra từng lần.

Trong ví dụ, ba sự thật nhị phân được lưu thành ba bảng, mỗi bảng có khóa ghép bảo vệ cặp giá trị duy nhất. Quy tắc “một bộ ba đủ điều kiện **khi và chỉ khi** ba cặp tồn tại” được thể hiện bởi **định nghĩa của khung nhìn JOIN**, thay vì cố duy trì bản ghi bộ ba lưu dư.

Tuy nhiên, **một phép phân rã lossless không tự bảo đảm mọi ràng buộc nghiệp vụ khác cũng dễ kiểm tra**. Nếu còn các quy tắc phức tạp theo ba chiều, có thể cần giải pháp ràng buộc bổ sung hoặc phải giữ mô hình bộ ba.

### 8.3. Đừng đồng nhất phép JOIN SQL với một bằng chứng toán học

Trong lý thuyết quan hệ, phép chiếu và phép nối được xét theo tập hợp. Trong SQL thực tế:

- `SELECT` có thể giữ trùng hàng, nên dùng `DISTINCT` khi muốn mô phỏng phép chiếu theo tập.
- `NULL` làm so sánh trong điều kiện nối có logic ba giá trị; các chứng minh JD thường được trình bày trên mô hình có giá trị xác định. Với ID dùng làm khóa và FK, ưu tiên `NOT NULL` khi quan hệ bắt buộc.
- DBMS có thể áp dụng collation, kiểu dữ liệu và điều kiện nối khác nhau; phải dùng **đúng khóa ghép**.
- Một kết quả JOIN đúng ở dữ liệu mẫu **không chứng minh** ràng buộc JD đúng cho mọi dữ liệu hợp lệ.

## 9. Triển khai mô hình đã phân rã bằng SQL

Giả sử quy tắc nghiệp vụ **đủ ba cặp là đủ điều kiện** đã được xác nhận. Ta có thể thiết kế ba bảng danh mục và ba bảng quan hệ đôi. Ví dụ SQL dưới đây minh họa cú pháp thông dụng, gần với PostgreSQL.

### 9.1. Bảng danh mục

```sql
CREATE TABLE suppliers (
    supplier_id VARCHAR(10) PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL
);

CREATE TABLE parts (
    part_id VARCHAR(10) PRIMARY KEY,
    part_name VARCHAR(100) NOT NULL
);

CREATE TABLE projects (
    project_id VARCHAR(10) PRIMARY KEY,
    project_name VARCHAR(100) NOT NULL
);
```

### 9.2. Ba bảng diễn đạt ba quan hệ đôi

```sql
CREATE TABLE supplier_parts (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (supplier_id, part_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id)
);

CREATE TABLE supplier_projects (
    supplier_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (supplier_id, project_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

CREATE TABLE project_parts (
    project_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    PRIMARY KEY (project_id, part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id)
);
```

Mỗi `PRIMARY KEY` ghép bảo đảm không có hai hàng trùng **cùng một cặp**. Mỗi `FOREIGN KEY` bảo đảm phần tử tham chiếu tồn tại trong bảng danh mục. **Không có bảng nào lưu sẵn bộ ba `(supplier_id, part_id, project_id)`**.

### 9.3. Nạp đúng dữ liệu mẫu

```sql
INSERT INTO suppliers (supplier_id, supplier_name)
VALUES ('S1', 'Nhà cung cấp 1'), ('S2', 'Nhà cung cấp 2');

INSERT INTO parts (part_id, part_name)
VALUES ('P1', 'Linh kiện 1'), ('P2', 'Linh kiện 2');

INSERT INTO projects (project_id, project_name)
VALUES ('J1', 'Dự án 1'), ('J2', 'Dự án 2');

INSERT INTO supplier_parts (supplier_id, part_id)
VALUES ('S1', 'P1'), ('S1', 'P2'), ('S2', 'P1');

INSERT INTO supplier_projects (supplier_id, project_id)
VALUES ('S1', 'J1'), ('S1', 'J2'), ('S2', 'J1');

INSERT INTO project_parts (project_id, part_id)
VALUES ('J1', 'P1'), ('J2', 'P1'), ('J1', 'P2');
```

### 9.4. Dựng khung nhìn các bộ ba đủ điều kiện

```sql
CREATE VIEW eligible_assignments AS
SELECT
    sp.supplier_id,
    sp.part_id,
    sj.project_id
FROM supplier_parts AS sp
JOIN supplier_projects AS sj
    ON sj.supplier_id = sp.supplier_id
JOIN project_parts AS pj
    ON pj.part_id = sp.part_id
   AND pj.project_id = sj.project_id;
```

Truy vấn:

```sql
SELECT supplier_id, part_id, project_id
FROM eligible_assignments
ORDER BY supplier_id, part_id, project_id;
```

Kết quả:

| supplier_id | part_id | project_id |
| --- | --- | --- |
| S1 | P1 | J1 |
| S1 | P1 | J2 |
| S1 | P2 | J1 |
| S2 | P1 | J1 |

**Bộ `(S1,P2,J2)` không xuất hiện** vì thiếu cặp `(J2,P2)` trong `project_parts`. Các khóa ghép làm mỗi cặp xuất hiện tối đa một lần, nên khung nhìn ở ví dụ này không sinh bản sao của cùng bộ ba do trùng bản ghi cặp.

### 9.5. Thêm một cặp làm thay đổi kết quả suy ra

Nếu dự án J2 bắt đầu chấp nhận linh kiện P2:

```sql
INSERT INTO project_parts (project_id, part_id)
VALUES ('J2', 'P2');
```

thì khung nhìn tự xuất hiện bộ mới:

```text
(S1, P2, J2)
```

Đó là **đúng** nếu nghiệp vụ đã quy định chỉ cần ba cặp thỏa là bộ ba đủ điều kiện. Nếu sự xuất hiện tự động này là **sai theo nghiệp vụ**, đó là dấu hiệu ta **không được** biểu diễn toàn bộ quyền cung ứng chỉ bằng ba bảng cặp.

## 10. Khi nào phải giữ bảng bộ ba?

Không phải cứ ba thuộc tính là có thể hoặc nên tách thành ba bảng đôi.

### 10.1. Phân công hoặc giao dịch là một sự thật ba chiều

Ví dụ hệ thống ghi **những phân công đã được duyệt đích danh**, không phải tất cả tổ hợp đủ điều kiện:

```sql
CREATE TABLE approved_assignments (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    approved_at TIMESTAMP NOT NULL,
    PRIMARY KEY (supplier_id, part_id, project_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

Một bộ ba có thể đủ điều kiện từ các cặp nhưng **chưa được phê duyệt**. Khi đó `approved_assignments` lưu sự kiện hoặc trạng thái phê duyệt ở cấp bộ ba, độc lập với ba bảng cặp.

Nếu mỗi bộ ba có thể được duyệt nhiều lần trong lịch sử, khóa chính bộ ba chưa đủ để định danh các **lần duyệt**; phải bổ sung `approval_id`, phiên bản hoặc thời điểm/cấu trúc lịch sử phù hợp.

### 10.2. Giao hàng thực tế cần ID sự kiện

```sql
CREATE TABLE deliveries (
    delivery_id BIGINT PRIMARY KEY,
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    delivered_at TIMESTAMP NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

Một nhà cung cấp có thể giao cùng linh kiện cho cùng dự án **nhiều lần**. `delivery_id` định danh từng lần; `quantity` và `delivered_at` thuộc sự kiện giao hàng. Không thể lấy các sự kiện này chỉ từ ba quan hệ khả năng/cho phép.

Các khóa ngoại trong ví dụ trên kiểm tra mã thành phần tồn tại, **không tự động kiểm tra** bộ ba có đủ điều kiện trong khung nhìn `eligible_assignments`. Nếu nghiệp vụ yêu cầu trước khi giao hàng phải đủ cả ba cặp, ứng dụng hoặc một cơ chế DBMS phù hợp phải áp dụng điều kiện này **nhất quán dưới đồng thời**.

### 10.3. Ngoại lệ ba chiều

Có thể có quy tắc “S1 cung cấp P1, S1 tham gia J1, J1 dùng P1, nhưng **S1 bị cấm giao P1 cho J1** do xung đột hợp đồng”. Đây là ràng buộc **đúng ở mức bộ ba**. Nó không được biểu diễn bằng cách xóa một cặp nếu cặp ấy còn hợp lệ trong các tình huống khác.

Khi đó, có thể cần bảng **ngoại lệ cấm theo bộ ba**, bảng phê duyệt cụ thể, hoặc một quan hệ ba chiều lưu quyền thực tế. Nếu dùng mô hình quy tắc cặp cộng danh sách cấm, phải định nghĩa cách kết hợp hai loại dữ liệu; việc này đã khác JD thuần `*{SP,SJ,PJ}`.

## 11. Cách đánh giá có cần chuẩn hóa lên 5NF

Đây là quy trình gợi ý cho nhà thiết kế dữ liệu:

1. **Xác định quan hệ đang chứa sự thật gì:** khả năng cung ứng, quyền tham gia, phân công đã duyệt hay giao dịch đã xảy ra? Những khái niệm ấy không đồng nghĩa.
2. **Ghi rõ các thuộc tính và khóa ứng viên:** ví dụ `R(S,P,J)` với khóa bộ ba theo quy tắc hiện tại.
3. **Xác định phụ thuộc hàm (FD):** một mã có xác định các thuộc tính khác không; có khóa ghép hoặc phạm vi tenant/thời gian không?
4. **Kiểm tra phụ thuộc đa trị (MVD) và các vấn đề 4NF:** có tập giá trị đa trị nào độc lập với tập khác theo một thuộc tính chung không?
5. **Tìm các phép chiếu có nghĩa nghiệp vụ:** `SP`, `SJ`, `PJ` có phải ba quan hệ độc lập và có vòng đời riêng không?
6. **Đề xuất JD:** hỏi liệu mọi bộ ba có đủ những cặp tương ứng đều phải tồn tại hay không.
7. **Tìm phản ví dụ:** có thể duyệt/hủy riêng bộ ba mà không đổi các cặp không? Trường hợp ba hàng ở phần 5 có hợp lệ không?
8. **Nếu JD đúng, kiểm tra có phải hệ quả của khóa không:** có phụ thuộc nối không tầm thường nào thêm thông tin so với các khóa? Nếu có, cân nhắc phân rã.
9. **Kiểm tra lossless và các ràng buộc sau phân rã:** làm sao ngăn dữ liệu mồ côi; những phép JOIN nào khôi phục đúng quan hệ?
10. **Xem xét chi phí vận hành:** tần suất truy vấn tổ hợp, số lượng dữ liệu, chỉ mục, giao dịch, mức đồng thời và cách phân tích/báo cáo.

Đối với bài toán có ba hay nhiều vai trò, **đánh giá ngữ nghĩa trước khi viết DDL** quan trọng hơn việc cố áp một dạng chuẩn theo số cột.

### 11.1. Lưu sơ đồ quyết định

```mermaid
flowchart TD
    A["Quan hệ R(S,P,J)"] --> B{"Các bộ ba là sự thật riêng?"}
    B -->|Có| C["Giữ mô hình bộ ba; xác định khóa và lịch sử"]
    B -->|Không| D{"Mỗi bộ ba hợp lệ iff cả 3 cặp có mặt?"}
    D -->|Không| C
    D -->|Có| E["JD *{SP,SJ,PJ} được nghiệp vụ xác nhận"]
    E --> F{"JD không tầm thường, không do khóa suy ra?"}
    F -->|Có| G["Cân nhắc tách thành SP, SJ, PJ"]
    F -->|Không| H["Không cần tách chỉ vì JD này"]
    G --> I["Kiểm tra lossless, ràng buộc và chi phí JOIN"]
    C --> I
```

Sơ đồ này là **công cụ phân tích**, không phải một thuật toán tự động chứng minh mọi JD. Với quan hệ lớn hơn, việc xác định toàn bộ các phụ thuộc nối có thể khó và cần kiến thức sâu về miền nghiệp vụ.

## 12. Tính toàn vẹn, truy cập đồng thời và hiệu năng

### 12.1. Ba bảng cặp thay đổi độc lập

Trong mô hình đã phân rã, mỗi bảng có một vòng đời riêng:

- Nhà cung cấp bổ sung năng lực P2: chèn vào `supplier_parts`.
- Nhà cung cấp được phép tham gia J2: chèn vào `supplier_projects`.
- Dự án J2 chấp nhận P2: chèn vào `project_parts`.

Mỗi thay đổi có thể khiến **nhiều** bộ ba bắt đầu hoặc ngừng đủ điều kiện trong khung nhìn. Đây không phải lỗi của phép nối: nó là hệ quả của **quy tắc nghiệp vụ tổng hợp từ ba điều kiện đôi**.

Nếu cần cập nhật đồng thời nhiều quan hệ để công bố một đợt phê duyệt nhất quán, hãy cân nhắc **giao dịch** và mức cô lập phù hợp. Khung nhìn SQL thông thường tính kết quả từ trạng thái dữ liệu mà câu truy vấn quan sát được theo cơ chế nhất quán của DBMS.

### 12.2. Khóa ngoại và chỉ mục

Ba bảng cặp dùng `PRIMARY KEY` ghép, nhưng thứ tự cột của chỉ mục có thể không tối ưu cho mọi hướng truy vấn. Ví dụ:

```sql
SELECT project_id
FROM supplier_projects
WHERE supplier_id = 'S1'
ORDER BY project_id;
```

có thể hưởng lợi từ khóa/chỉ mục bắt đầu bằng `supplier_id`, tùy bộ tối ưu. Ngược lại, truy vấn “liệt kê mọi supplier được duyệt cho J1” có thể cần đánh giá một chỉ mục có `project_id` ở đầu.

**Không tự tạo chỉ mục cho mọi hoán vị cột.** Cần cân đối kích thước bảng, độ chọn lọc, mẫu truy vấn, chi phí ghi, kế hoạch thực thi và đặc điểm DBMS.

### 12.3. Ba phép nối có chi phí

Thiết kế 5NF có thể làm một số báo cáo cần nối thêm bảng. Đối với những tổ hợp được đọc thường xuyên, hệ thống có thể cân nhắc:

- Tối ưu truy vấn và chỉ mục.
- Dùng **view** để tập trung biểu thức JOIN.
- Dùng **materialized view** hoặc bảng kết quả dẫn xuất để tăng tốc nếu DBMS/hệ thống hỗ trợ và có cơ chế làm mới đáng tin cậy.
- Tạo lớp phục vụ dữ liệu đọc (read model) trong kiến trúc phù hợp, nhưng giữ ràng buộc nguồn và quy tắc đồng bộ rõ ràng.

**Materialized view/bảng dẫn xuất không thay đổi sự thật nghiệp vụ gốc.** Nó là bản sao tối ưu hóa, không phải lý do bỏ qua quy tắc JD hoặc để các phiên bản dữ liệu bất nhất.

### 12.4. 5NF và hệ thống phân tích dữ liệu

Các hệ tác nghiệp ưu tiên kiểm soát dữ liệu đúng và cập nhật rõ nguồn sự thật. Hệ thống phân tích có thể cố ý dùng bảng rộng hoặc mô hình chiều để phục vụ truy vấn nhanh.

Việc dữ liệu phân tích được **phi chuẩn hóa** không tự làm sai dữ liệu nếu pipeline bảo đảm cách tạo bản ghi, khóa nguồn, thời điểm làm mới và xử lý biến đổi; nhưng phải hiểu chi phí đồng bộ và nguy cơ báo cáo đếm nhầm khi JOIN các quan hệ đa trị.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Cứ có ba cột trong khóa thì phải tách thành ba bảng đôi.” | Chỉ tách khi JD tương ứng **đúng theo nghiệp vụ** và có lý do phân rã. |
| “Có thể khôi phục từ các cặp trong dữ liệu hôm nay tức là JD luôn đúng.” | JD là ràng buộc trên **mọi trạng thái hợp lệ**, không phải quan sát tình cờ. |
| “Khóa chính bộ ba tự bảo đảm JD.” | `PRIMARY KEY(S,P,J)` chỉ ngăn trùng bộ ba, không buộc bộ ba xuất hiện khi ba cặp có mặt. |
| “Ba cặp đều đúng thì chắc chắn đã giao hàng.” | Đủ điều kiện ≠ đã có sự kiện giao hàng. |
| “Nối hai phép chiếu bất kỳ luôn là lossless.” | Có thể tạo bộ giả; ví dụ `SP ⋈ SJ` sinh `(S1,P2,J2)`. |
| “5NF là một dạng ràng buộc FD.” | JD tổng quát hơn các phân tích chỉ dựa trên FD; liên hệ nhưng không đồng nhất với FD. |
| “4NF đạt rồi thì chắc chắn đạt 5NF.” | Vẫn có thể tồn tại JD nhiều thành phần không do khóa suy ra. |
| “JOIN tạo thêm hàng thì lúc nào SQL cũng sai.” | JOIN có thể đúng với quy tắc tạo các tổ hợp đủ điều kiện; sai nếu ta muốn danh sách phân công/sự kiện thực tế. |
| “Tách bảng càng nhiều càng tốt.” | Phân rã sai ngữ nghĩa làm mất thông tin, phân rã quá mức tăng độ phức tạp và chi phí JOIN. |
| “Thêm `DISTINCT` sẽ sửa một phân rã không lossless.” | `DISTINCT` chỉ loại trùng bộ giống hệt; không loại được **bộ giả khác giá trị**. |
| “FK bảo đảm mọi bộ ba đủ điều kiện.” | FK cơ bản kiểm tra mã tham chiếu tồn tại; điều kiện đủ ba cặp là một ràng buộc nghiệp vụ khác. |
| “5NF loại bỏ mọi sự lặp dữ liệu và mọi chi phí bảo trì.” | Nó giải quyết những phụ thuộc nối phù hợp; hệ thống còn lịch sử, hiệu năng, phân quyền, giao dịch và các ràng buộc khác. |

## 14. Bài tập vận dụng có lời giải

### Bài 1 — Phát biểu phụ thuộc nối

Cho `R(S,P,J)`. Quy tắc nghiệp vụ xác nhận “một bộ ba được phép khi và chỉ khi tồn tại cả `SP`, `SJ` và `PJ`”. Hãy viết JD.

**Đáp án:**

```text
*{SP, SJ, PJ}

R = π_SP(R) ⋈ π_SJ(R) ⋈ π_PJ(R)
```

Đây là JD **không tầm thường** vì không thành phần nào chứa đủ cả `S,P,J`.

### Bài 2 — Nối hai bảng có đủ chưa?

Với dữ liệu mẫu phần 3, khi nối `SP ⋈ SJ`, bộ nào xuất hiện nhưng không có trong `Eligible`? Vì sao?

**Đáp án:** `(S1,P2,J2)` xuất hiện vì `(S1,P2)` và `(S1,J2)` đều có. Nhưng `(P2,J2)` không có trong `PJ`, nên bộ này phải bị loại ở bước nối thứ ba.

### Bài 3 — Đếm bộ sau ba phép nối

Ba bảng cặp của ví dụ phần 3 cho bao nhiêu bộ ba đủ điều kiện?

**Đáp án:** **Bốn bộ**: `(S1,P1,J1)`, `(S1,P1,J2)`, `(S1,P2,J1)`, `(S2,P1,J1)`.

### Bài 4 — Hai quan hệ có cùng phép chiếu

Quan hệ A chứa bốn bộ ở phần 3. Quan hệ B chỉ chứa ba bộ `(S1,P1,J2)`, `(S1,P2,J1)`, `(S2,P1,J1)`. Chúng có cùng ba phép chiếu `SP`, `SJ`, `PJ` không?

**Đáp án:** **Có**. Mỗi cặp của bộ bị bỏ `(S1,P1,J1)` đều đã xuất hiện trong một bộ còn lại. Vì thế các phép chiếu không phân biệt được A và B; nếu B là trạng thái hợp lệ, JD `*{SP,SJ,PJ}` **không thể** là quy tắc bắt buộc.

### Bài 5 — 4NF và 5NF

Vì sao một quan hệ có thể đạt 4NF nhưng chưa đạt 5NF?

**Đáp án:** 4NF xử lý các phụ thuộc đa trị không tầm thường mà vế trái không là siêu khóa. 5NF còn xét JD tổng quát hơn, như `*{SP,SJ,PJ}` cần ba phép chiếu để tái tạo quan hệ; JD ấy có thể đúng theo nghiệp vụ mà không có MVD hai-phần phù hợp để phân rã từ trước.

### Bài 6 — Khóa chính không đủ

Bảng `Eligible(S,P,J)` có `PRIMARY KEY(S,P,J)`. Có thể khẳng định bảng thỏa JD `*{SP,SJ,PJ}` không?

**Đáp án:** **Không.** Khóa chỉ cấm trùng bộ ba. Quan hệ B ở bài 4 vẫn có các bộ ba khác nhau, thỏa khóa chính, nhưng khi chiếu/nối lại sẽ sinh thêm `(S1,P1,J1)`.

### Bài 7 — Phân biệt “đủ điều kiện” và “đã thực hiện”

Nhà cung cấp S1 có thể bán P1; được duyệt vào J1; J1 cần P1. Có thể suy ra S1 **đã giao 10 đơn vị P1** cho J1 không?

**Đáp án:** Không. Ba cặp chỉ chứng minh bộ ba **đủ điều kiện** theo giả định. Sự kiện giao hàng cần dữ liệu riêng về lần giao, thời điểm, số lượng và định danh giao dịch.

### Bài 8 — Ngoại lệ làm JD sai

S1 bị cấm bán P1 cho J1 do điều khoản riêng, nhưng các cặp `(S1,P1)`, `(S1,J1)`, `(P1,J1)` đều hợp lệ trong những tình huống khác. Có nên chỉ lưu `SP`, `SJ`, `PJ` không?

**Đáp án:** Không nếu muốn các bảng cặp **là toàn bộ** nguồn sự thật cho quyền bộ ba. JOIN sẽ tự tạo tổ hợp bị cấm. Cần lưu ngoại lệ/quyền ở mức ba chiều hoặc mô hình quy tắc bổ sung.

### Bài 9 — Viết truy vấn nối các cặp

Giả sử đã có `supplier_parts(supplier_id,part_id)`, `supplier_projects(supplier_id,project_id)`, `project_parts(project_id,part_id)`. Viết SQL lấy tất cả bộ ba đủ điều kiện.

**Đáp án:**

```sql
SELECT sp.supplier_id, sp.part_id, sj.project_id
FROM supplier_parts AS sp
JOIN supplier_projects AS sj
    ON sj.supplier_id = sp.supplier_id
JOIN project_parts AS pj
    ON pj.part_id = sp.part_id
   AND pj.project_id = sj.project_id
ORDER BY sp.supplier_id, sp.part_id, sj.project_id;
```

Khóa ghép trên các cặp giúp hạn chế nhân bản dữ liệu; kiểm tra thêm dữ liệu nguồn và phạm vi khóa khi triển khai thực tế.

### Bài 10 — Điều gì xảy ra khi thêm một cặp?

Với dữ liệu phần 3, thêm `(J2,P2)` vào `ProjectPart`. Bộ ba nào mới xuất hiện qua JOIN?

**Đáp án:** `(S1,P2,J2)`. Vì S1 đã có cặp với P2 và J2, phần còn thiếu chính là J2 chấp nhận P2. Kết quả suy ra phải thay đổi tự động **nếu** ba điều kiện đôi là đủ.

### Bài 11 — Thực thể giao hàng nhiều lần

Một nhà cung cấp giao cùng một linh kiện cho cùng một dự án vào hai ngày khác nhau. Có nên dùng `PRIMARY KEY(S,P,J)` trên bảng lịch sử giao hàng không?

**Đáp án:** Không nếu cần giữ nhiều lần giao cùng bộ ba. Dùng `delivery_id` hoặc một định danh sự kiện phù hợp, kèm thời gian, số lượng và các FK; không nhầm JD của **tập đủ điều kiện** với danh sách **sự kiện đã xảy ra**.

### Bài 12 — Bảng đôi và NULL

Tại sao các bảng `supplier_parts`, `supplier_projects`, `project_parts` trong ví dụ khai báo `NOT NULL` trên các thành phần khóa?

**Đáp án:** Một quan hệ cặp chỉ có nghĩa khi cả hai thực thể được xác định; `PRIMARY KEY` cũng yêu cầu các thành phần của khóa không `NULL` trong DBMS quan hệ thông thường. Khóa ngoại bảo đảm mã có thật; tránh nhập một cặp thiếu vế gây khó diễn giải phép nối.

### Bài 13 — Phát hiện câu khẳng định quá mạnh

Một người nói: “Tôi đã JOIN các phép chiếu và kết quả hôm nay giống bảng gốc, nên đã chứng minh đạt 5NF”. Có ít nhất hai sai sót nào?

**Đáp án:** (1) Một bộ dữ liệu hiện tại không chứng minh JD đúng trong mọi trạng thái hợp lệ; cần xác nhận từ nghiệp vụ và tìm phản ví dụ. (2) Đạt 5NF cần đánh giá **mọi JD không tầm thường** trên lược đồ và xem chúng có được suy từ khóa ứng viên hay không; một phép JOIN đúng chưa đủ kết luận toàn bộ dạng chuẩn.

### Bài 14 — Chọn thiết kế theo ngữ nghĩa

Một nền tảng tổ chức sự kiện có `Speaker`, `Topic`, `Session`. Quy tắc: diễn giả biết chủ đề, diễn giả được đăng ký phiên, và phiên có chủ đề; tuy nhiên ban tổ chức **phải duyệt riêng từng tổ hợp diễn giả–chủ đề–phiên**.

Nên giữ ba bảng đôi làm toàn bộ nguồn sự thật cho các tổ hợp đã duyệt không?

**Gợi ý đáp án:** Không. Ba bảng đôi mô tả các điều kiện cần nhưng **chưa đủ**: việc duyệt riêng ở cấp bộ ba là sự thật độc lập. Có thể dùng bảng `ApprovedPresentation(speaker_id,topic_id,session_id,...)` với khóa/ràng buộc phù hợp; giữ các bảng đôi nếu chúng có ý nghĩa riêng và kiểm tra các điều kiện trước khi duyệt.

## Ghi nhớ

**Phụ thuộc nối** `*{R1, R2, ..., Rn}` cam kết rằng một quan hệ được khôi phục **chính xác** bằng phép JOIN các phép chiếu tương ứng trong **mọi trạng thái hợp lệ**. Với `Eligible(S,P,J)`, JD `*{SP,SJ,PJ}` chỉ đúng khi ba quan hệ đôi là **điều kiện cần và đủ** để tạo bộ ba hợp lệ.

**5NF/PJNF** yêu cầu mọi JD không tầm thường đúng trên lược đồ đều được suy ra từ các khóa ứng viên. Nếu một JD ba phía bổ sung ràng buộc vượt ngoài khóa, có thể cân nhắc phân rã thành các quan hệ đôi và tính bộ ba bằng JOIN. Nhưng nếu một phân công, phê duyệt hay sự kiện là **sự thật độc lập ở cấp bộ ba**, tách thành ba phép chiếu có thể **sinh bộ giả và đánh mất ý nghĩa dữ liệu**.

**Nguyên tắc quan trọng nhất:** đừng chuẩn hóa chỉ theo hình dạng bảng. Hãy xác minh **quy tắc nghiệp vụ, các phụ thuộc nối, khả năng ghép không mất mát, khóa/ràng buộc và chi phí sử dụng** trước khi quyết định tách hoặc giữ một quan hệ.
