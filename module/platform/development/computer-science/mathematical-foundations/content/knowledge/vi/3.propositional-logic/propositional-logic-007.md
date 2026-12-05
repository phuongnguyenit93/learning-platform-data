# Các luật tương đương logic và luật De Morgan

Trong module **Computer Science Mathematical Foundations**, logic mệnh đề cung cấp ngôn ngữ để mô tả điều kiện, kiểm tra tính đúng đắn và biến đổi các biểu thức Boolean. Các luật tương đương logic cho phép thay một biểu thức bằng biểu thức khác có cùng giá trị chân lý trong mọi trường hợp. Trong số đó, hai luật De Morgan đặc biệt hữu ích khi phủ định một điều kiện gồm nhiều phần.

## 1. Tương đương logic là gì?

Một **mệnh đề** là câu khẳng định có giá trị chân lý đúng hoặc sai. Ta thường dùng `P`, `Q`, `R` để đặt tên cho các mệnh đề. Các phép toán logic cơ bản gồm:

- `¬P`: phủ định `P`, đọc là “không P”.
- `P ∧ Q`: hội, đọc là “P và Q”; đúng khi cả hai mệnh đề đều đúng.
- `P ∨ Q`: tuyển, đọc là “P hoặc Q” theo nghĩa bao hàm; đúng khi ít nhất một trong hai mệnh đề đúng.
- `P ⇒ Q`: kéo theo, đọc là “nếu P thì Q”; chỉ sai khi `P` đúng và `Q` sai.
- `P ⇔ Q`: tương đương hai chiều, đọc là “P khi và chỉ khi Q”; đúng khi hai mệnh đề có cùng giá trị chân lý.

Hai biểu thức logic `A` và `B` **tương đương logic** nếu chúng có cùng giá trị chân lý với mọi cách gán giá trị cho các mệnh đề thành phần. Ký hiệu:

```text
A ≡ B
```

Ta cũng có thể diễn đạt bằng một mệnh đề luôn đúng:

```text
A ≡ B  khi và chỉ khi  (A ⇔ B) là hằng đúng
```

Ví dụ, `P ∧ Q` tương đương `Q ∧ P`, vì đổi thứ tự hai vế của phép hội không làm thay đổi kết quả. Tương đương logic cho phép ta đơn giản hóa biểu thức mà vẫn giữ nguyên ý nghĩa.

Ba loại biểu thức thường gặp:

- **Hằng đúng (tautology):** luôn đúng, bất kể giá trị các mệnh đề thành phần. Ví dụ `P ∨ ¬P`.
- **Mâu thuẫn (contradiction):** luôn sai. Ví dụ `P ∧ ¬P`.
- **Khả biến (contingency):** có lúc đúng, có lúc sai. Ví dụ `P ∧ Q`.

## 2. Các luật tương đương logic cơ bản

Trong bảng dưới đây, `T` là đúng (true) và `F` là sai (false). Các luật đúng với mọi mệnh đề `P`, `Q`, `R`.

| Tên luật | Phép hội `∧` | Phép tuyển `∨` |
|---|---|---|
| Đồng nhất | `P ∧ T ≡ P` | `P ∨ F ≡ P` |
| Thống trị | `P ∧ F ≡ F` | `P ∨ T ≡ T` |
| Lũy đẳng | `P ∧ P ≡ P` | `P ∨ P ≡ P` |
| Bù | `P ∧ ¬P ≡ F` | `P ∨ ¬P ≡ T` |
| Giao hoán | `P ∧ Q ≡ Q ∧ P` | `P ∨ Q ≡ Q ∨ P` |
| Kết hợp | `(P ∧ Q) ∧ R ≡ P ∧ (Q ∧ R)` | `(P ∨ Q) ∨ R ≡ P ∨ (Q ∨ R)` |

### 2.1. Luật phủ định kép

Phủ định một mệnh đề hai lần sẽ trở về mệnh đề ban đầu:

```text
¬(¬P) ≡ P
```

Ví dụ, “không phải là không hợp lệ” tương đương với “hợp lệ”, nếu hai trạng thái đúng/sai được xác định theo cùng một tiêu chí.

### 2.2. Luật phân phối

Phép hội phân phối đối với phép tuyển và phép tuyển phân phối đối với phép hội:

```text
P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R)
P ∨ (Q ∧ R) ≡ (P ∨ Q) ∧ (P ∨ R)
```

Đây là phiên bản logic của quy tắc phân phối trong đại số. Luật cho phép khai triển hoặc gom nhóm biểu thức.

### 2.3. Luật hấp thụ

```text
P ∨ (P ∧ Q) ≡ P
P ∧ (P ∨ Q) ≡ P
```

Nếu `P` đã đúng thì `P ∨ (P ∧ Q)` đúng bất kể `Q`; nếu `P` sai thì cả hai vế đều sai. Vì vậy phần biểu thức thêm `Q` không làm thay đổi kết quả. Luật hấp thụ thường giúp loại bỏ điều kiện dư thừa.

### 2.4. Biểu diễn phép kéo theo và tương đương hai chiều

Phép kéo theo có thể viết bằng phép phủ định và phép tuyển:

```text
P ⇒ Q ≡ ¬P ∨ Q
```

Vì nếu `P` sai thì `¬P ∨ Q` đúng; nếu `P` đúng thì biểu thức còn lại phụ thuộc vào `Q`, đúng chính xác khi `Q` đúng.

Phép tương đương hai chiều có thể viết thành hai phép kéo theo hoặc hai trường hợp cùng giá trị chân lý:

```text
P ⇔ Q ≡ (P ⇒ Q) ∧ (Q ⇒ P)
P ⇔ Q ≡ (P ∧ Q) ∨ (¬P ∧ ¬Q)
```

Phản đảo của một mệnh đề kéo theo tương đương với chính mệnh đề đó:

```text
P ⇒ Q ≡ ¬Q ⇒ ¬P
```

Không được nhầm mệnh đề phản đảo với mệnh đề đảo `Q ⇒ P`; mệnh đề đảo không luôn tương đương với mệnh đề ban đầu.

## 3. Hai luật De Morgan

Luật De Morgan mô tả cách đưa phép phủ định vào bên trong một biểu thức hội hoặc tuyển. Khi phủ định một nhóm điều kiện, ta đổi `AND` thành `OR` hoặc `OR` thành `AND`, đồng thời phủ định từng điều kiện thành phần.

**Luật De Morgan thứ nhất:** phủ định của phép hội là phép tuyển các phủ định:

```text
¬(P ∧ Q) ≡ ¬P ∨ ¬Q
```

Nghĩa là “không phải cả P và Q cùng đúng” tương đương với “P sai hoặc Q sai”. Chỉ cần ít nhất một trong hai điều kiện không đạt thì toàn bộ phép hội không đạt.

**Luật De Morgan thứ hai:** phủ định của phép tuyển là phép hội các phủ định:

```text
¬(P ∨ Q) ≡ ¬P ∧ ¬Q
```

Nghĩa là “không có P hoặc Q đúng” tương đương với “P sai và Q sai”. Để phủ định một phép tuyển, tất cả lựa chọn đều phải sai.

### 3.1. Kiểm chứng bằng bảng chân trị

| `P` | `Q` | `¬(P ∧ Q)` | `¬P ∨ ¬Q` | `¬(P ∨ Q)` | `¬P ∧ ¬Q` |
|---|---|---|---|---|---|
| T | T | F | F | F | F |
| T | F | T | T | F | F |
| F | T | T | T | F | F |
| F | F | T | T | T | T |

Hai cột `¬(P ∧ Q)` và `¬P ∨ ¬Q` giống nhau ở mọi hàng, nên hai biểu thức tương đương. Tương tự, hai cột `¬(P ∨ Q)` và `¬P ∧ ¬Q` giống nhau ở mọi hàng, xác nhận luật De Morgan thứ hai.

### 3.2. Mở rộng cho nhiều điều kiện

Với một danh sách hữu hạn các mệnh đề, luật De Morgan mở rộng như sau:

```text
¬(P1 ∧ P2 ∧ ... ∧ Pn) ≡ ¬P1 ∨ ¬P2 ∨ ... ∨ ¬Pn
¬(P1 ∨ P2 ∨ ... ∨ Pn) ≡ ¬P1 ∧ ¬P2 ∧ ... ∧ ¬Pn
```

Ví dụ, “không phải tất cả ba kiểm tra đều đạt” có nghĩa là “ít nhất một kiểm tra không đạt”. Ngược lại, “không có kiểm tra nào đạt” có nghĩa là “cả ba kiểm tra đều không đạt”.

## 4. Cách áp dụng luật De Morgan

Khi biến đổi một biểu thức có phủ định ở ngoài ngoặc, thực hiện lần lượt:

1. Xác định phép toán nằm ngay bên trong phạm vi phủ định: hội (`∧`) hay tuyển (`∨`).
2. Đổi phép toán đó sang phép còn lại: `∧` thành `∨`, hoặc `∨` thành `∧`.
3. Phủ định từng mệnh đề thành phần.
4. Giữ đúng phạm vi ngoặc và tiếp tục áp dụng nếu biểu thức còn phủ định của một nhóm con.

Ví dụ:

```text
¬(P ∨ (Q ∧ R))
≡ ¬P ∧ ¬(Q ∧ R)       (De Morgan)
≡ ¬P ∧ (¬Q ∨ ¬R)      (De Morgan)
```

Kết quả cho thấy biểu thức ban đầu chỉ sai khi `P` đúng hoặc khi cả `Q` và `R` cùng đúng. Phần biến đổi đã đẩy phủ định đến từng mệnh đề cơ sở.

### Ví dụ gom và rút gọn biểu thức

Xét biểu thức:

```text
(P ∧ Q) ∨ (P ∧ ¬Q)
≡ P ∧ (Q ∨ ¬Q)       (phân phối)
≡ P ∧ T              (luật bù)
≡ P                  (luật đồng nhất)
```

Vì vậy, dù biểu thức ban đầu có vẻ phụ thuộc vào `Q`, giá trị cuối cùng chỉ phụ thuộc vào `P`.

## 5. Ứng dụng trong điều kiện chương trình

Trong chương trình, biểu thức Boolean thường kết hợp nhiều điều kiện. Luật De Morgan giúp viết điều kiện phủ định chính xác và có thể làm mã dễ đọc hơn.

Giả sử một yêu cầu chỉ được chấp nhận khi người dùng đã đăng nhập và tài khoản còn hoạt động:

```java
boolean canAccess = isLoggedIn && isActive;
```

Phủ định điều kiện truy cập là:

```java
boolean cannotAccess = !isLoggedIn || !isActive;
```

Đây chính là:

```text
¬(isLoggedIn ∧ isActive)
≡ ¬isLoggedIn ∨ ¬isActive
```

Ví dụ khác, một thao tác bị chặn nếu người dùng không phải quản trị viên hoặc phiên đã hết hạn. Điều kiện cho phép thao tác là phủ định của điều kiện chặn:

```java
boolean blocked = !isAdmin || sessionExpired;
boolean allowed = isAdmin && !sessionExpired;
```

Biểu thức `allowed` được suy ra từ `¬(!isAdmin ∨ sessionExpired)` bằng luật De Morgan và phủ định kép.

### Phân biệt “ít nhất một” và “tất cả”

- “Ít nhất một điều kiện đúng” tương ứng với phép tuyển `P ∨ Q ∨ R`.
- “Tất cả điều kiện đều đúng” tương ứng với phép hội `P ∧ Q ∧ R`.
- “Không có điều kiện nào đúng” tương ứng với `¬P ∧ ¬Q ∧ ¬R`.
- “Không phải tất cả điều kiện đều đúng” tương ứng với `¬P ∨ ¬Q ∨ ¬R`.

Phân biệt hai câu cuối rất quan trọng: “không có điều kiện nào đúng” mạnh hơn “không phải tất cả điều kiện đều đúng”. Với `P` đúng, `Q` sai, câu thứ hai đúng nhưng câu thứ nhất sai.

## 6. Biến đổi biểu thức và chuẩn hóa

Các luật tương đương có thể kết hợp để đưa biểu thức về dạng chuẩn. Hai dạng thường dùng là:

- **Dạng chuẩn tuyển (DNF):** phép tuyển của các nhóm phép hội, ví dụ `(P ∧ Q) ∨ (¬P ∧ R)`.
- **Dạng chuẩn hội (CNF):** phép hội của các nhóm phép tuyển, ví dụ `(P ∨ Q) ∧ (¬P ∨ R)`.

Luật phân phối hỗ trợ chuyển giữa các dạng; luật De Morgan hỗ trợ đẩy phủ định vào bên trong. Việc chuẩn hóa hữu ích khi so sánh biểu thức, xây dựng bộ giải SAT, tối ưu mạch logic hoặc tạo điều kiện kiểm tra tự động.

Ví dụ chuyển biểu thức sang CNF:

```text
¬(P ∧ (Q ∨ R))
≡ ¬P ∨ ¬(Q ∨ R)       (De Morgan)
≡ ¬P ∨ (¬Q ∧ ¬R)      (De Morgan)
≡ (¬P ∨ ¬Q) ∧ (¬P ∨ ¬R)  (phân phối)
```

Ở mỗi bước, biểu thức mới tương đương logic với biểu thức trước. Vì thế kết quả cuối cùng giữ nguyên hành vi đúng/sai của biểu thức ban đầu.

## 7. Cách chứng minh một đẳng thức logic

Có hai cách phổ biến để chứng minh hai biểu thức tương đương.

**Cách 1: Lập bảng chân trị.** Liệt kê tất cả cách gán giá trị cho các mệnh đề thành phần, tính giá trị hai biểu thức ở từng hàng rồi so sánh. Nếu hai cột kết quả giống nhau ở mọi hàng, hai biểu thức tương đương. Với `n` mệnh đề độc lập, bảng có `2^n` hàng; cách này rõ ràng nhưng tốn công khi `n` lớn.

**Cách 2: Biến đổi bằng các luật đã biết.** Thay một phần biểu thức bằng biểu thức tương đương theo từng luật, ghi rõ luật áp dụng. Nếu biến đổi được một vế thành vế còn lại thì đẳng thức được chứng minh. Cần bảo đảm mỗi bước giữ nguyên tương đương và không bỏ qua giả thiết.

Ví dụ chứng minh:

```text
¬(P ⇒ Q)
≡ ¬(¬P ∨ Q)          (định nghĩa kéo theo)
≡ ¬¬P ∧ ¬Q           (De Morgan)
≡ P ∧ ¬Q             (phủ định kép)
```

Kết quả cho thấy phủ định của “nếu P thì Q” chính là trường hợp “P đúng và Q sai” — trường hợp duy nhất làm phép kéo theo sai.

## 8. Những lỗi thường gặp

1. **Chỉ đổi phép toán mà quên phủ định từng thành phần.** `¬(P ∧ Q)` phải thành `¬P ∨ ¬Q`, không phải `P ∨ Q`.
2. **Đổi sai phép toán.** Phủ định của hội chuyển thành tuyển; phủ định của tuyển chuyển thành hội.
3. **Phủ định sai phạm vi.** Trong `¬(P ∨ (Q ∧ R))`, dấu phủ định áp dụng cho toàn bộ nhóm trong ngoặc đầu tiên.
4. **Nhầm “không phải tất cả” với “không có cái nào”.** Hai cách nói lần lượt là `¬(P ∧ Q)` và `¬P ∧ ¬Q`; chúng không tương đương.
5. **Coi `OR` luôn là loại trừ.** Trong logic mệnh đề chuẩn, `∨` là phép tuyển bao hàm; cả `P` và `Q` cùng đúng thì `P ∨ Q` vẫn đúng.
6. **Biến đổi dựa trên hình thức mã mà không xét ngữ nghĩa.** Các luật ở đây áp dụng cho giá trị Boolean thuần. Nếu biểu thức gọi hàm có tác dụng phụ, thay đổi thứ tự hoặc số lần đánh giá có thể làm thay đổi hành vi chương trình.

Trong SQL, giá trị `NULL` có thể dẫn đến logic ba giá trị (TRUE, FALSE, UNKNOWN). Khi đó, không nên mặc nhiên áp dụng bảng chân trị Boolean hai giá trị mà không xét ngữ nghĩa của hệ quản trị cơ sở dữ liệu.

## 9. Tự kiểm tra

1. Phủ định của `P ∧ Q` là gì? Đáp án: `¬P ∨ ¬Q`.
2. Phủ định của `P ∨ Q` là gì? Đáp án: `¬P ∧ ¬Q`.
3. Biểu thức `¬(P ⇒ Q)` tương đương với biểu thức nào? Đáp án: `P ∧ ¬Q`.
4. “Không phải cả ba kiểm tra đều đạt” có nghĩa là gì? Ít nhất một trong ba kiểm tra không đạt.
5. Vì sao có thể thay `P ∨ (P ∧ Q)` bằng `P`? Vì đây là luật hấp thụ và hai biểu thức có cùng giá trị chân lý trong mọi trường hợp.
6. Muốn chứng minh hai biểu thức tương đương bằng bảng chân trị, cần điều gì? Hai cột kết quả phải giống nhau ở tất cả cách gán giá trị.

Khi xử lý một điều kiện phức tạp, hãy xác định phạm vi phủ định trước, áp dụng De Morgan từng lớp rồi rút gọn bằng các luật tương đương. Cách làm có kiểm soát này giúp tránh lỗi đảo `AND`/`OR`, đồng thời tạo cơ sở để chứng minh biểu thức Boolean trong chương trình giữ nguyên ý nghĩa.
