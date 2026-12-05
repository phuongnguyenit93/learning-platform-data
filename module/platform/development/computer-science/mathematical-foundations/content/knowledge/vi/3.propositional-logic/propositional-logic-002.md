# Phủ định, hội, tuyển và tuyển loại trừ

Trong **Computer Science Mathematical Foundations**, logic mệnh đề cung cấp ngôn ngữ để diễn đạt điều kiện, kiểm tra giả định và lập luận về tính đúng đắn của thuật toán. Một mệnh đề có thể được kết hợp với mệnh đề khác bằng các phép phủ định, hội, tuyển và tuyển loại trừ. Hiểu chính xác ý nghĩa của từng phép giúp ta đọc công thức logic, thiết kế biểu thức điều kiện trong chương trình và tránh nhầm lẫn giữa “ít nhất một” với “đúng một”.

Bài học này sử dụng logic mệnh đề cổ điển hai giá trị: mỗi mệnh đề có đúng một trong hai giá trị chân lý là **đúng** (True, ký hiệu \(T\)) hoặc **sai** (False, ký hiệu \(F\)). Các phép kết nối được xác định bằng bảng chân trị, vì vậy giá trị của một mệnh đề phức hợp chỉ phụ thuộc vào giá trị của các mệnh đề thành phần.

## 1. Mệnh đề và giá trị chân lý

**Mệnh đề** là một câu khẳng định có thể xác định là đúng hoặc sai. Ví dụ:

- “Số 8 là số chẵn” là mệnh đề đúng.
- “Số 9 là số chẵn” là mệnh đề sai.
- “Hệ thống đã xác thực người dùng” có thể được xem là một mệnh đề khi trạng thái xác thực đã được xác định.

Câu hỏi, mệnh lệnh hoặc biểu thức chưa xác định biến thường chưa phải là mệnh đề. Chẳng hạn, “Hãy nhập mật khẩu” là mệnh lệnh; còn “\(x>5\)” phụ thuộc vào giá trị của \(x\). Khi đã cố định miền và giá trị của \(x\), biểu thức này trở thành một mệnh đề có giá trị chân lý xác định.

Ta dùng các chữ cái \(p\), \(q\), \(r\) để đại diện cho các mệnh đề đơn. Một **mệnh đề phức hợp** được tạo bằng cách áp dụng phép kết nối logic lên một hoặc nhiều mệnh đề. Ví dụ, nếu:

- \(p\): Người dùng đã đăng nhập.
- \(q\): Người dùng có quyền quản trị.

thì \(p\land q\) diễn đạt rằng người dùng vừa đăng nhập vừa có quyền quản trị.

## 2. Phủ định (negation)

**Phủ định** đảo giá trị chân lý của một mệnh đề. Phủ định của \(p\) được ký hiệu là \(\neg p\) và đọc là “không phải \(p\)” hoặc “\(p\) không đúng”.

| \(p\) | \(\neg p\) |
|---|---|
| \(T\) | \(F\) |
| \(F\) | \(T\) |

Ví dụ, nếu \(p\) là “tệp tồn tại”, thì \(\neg p\) là “tệp không tồn tại”. Nếu \(p\) đúng, phủ định của nó sai; nếu \(p\) sai, phủ định của nó đúng.

Phủ định kép đưa ta trở lại mệnh đề ban đầu:

\[
\neg(\neg p)\equiv p.
\]

Ký hiệu \(\equiv\) biểu thị tương đương logic: hai biểu thức có cùng giá trị chân lý trong mọi cách gán giá trị cho các biến mệnh đề. Vì vậy, \(\neg\neg p\) có thể thay bằng \(p\) trong một phép biến đổi logic hợp lệ.

Trong lập trình, phép phủ định thường được viết bằng `not` (Python), `!` (Java, JavaScript, C và nhiều ngôn ngữ khác). Ví dụ:

```python
file_exists = True
file_missing = not file_exists
print(file_missing)  # False
```

Phủ định một điều kiện phức hợp cần chú ý đến phạm vi của dấu phủ định. Hai biểu thức \(\neg(p\land q)\) và \((\neg p)\land q\) không tương đương: biểu thức thứ nhất nói rằng không đồng thời có cả \(p\) và \(q\), còn biểu thức thứ hai yêu cầu \(p\) sai và \(q\) đúng.

## 3. Hội (conjunction)

**Hội** của hai mệnh đề \(p\) và \(q\) được ký hiệu là \(p\land q\), đọc là “\(p\) và \(q\)”. Hội chỉ đúng khi cả hai mệnh đề thành phần đều đúng.

| \(p\) | \(q\) | \(p\land q\) |
|---|---|---|
| \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(F\) |
| \(F\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(F\) |

Ví dụ, hệ thống chỉ cho phép truy cập trang quản trị khi người dùng đã đăng nhập và có quyền quản trị. Với \(p\) là “đã đăng nhập” và \(q\) là “có quyền quản trị”, điều kiện là \(p\land q\). Chỉ trường hợp cả hai điều kiện đúng mới cho kết quả đúng.

Trong Python, phép hội được viết là `and`:

```python
logged_in = True
is_admin = False

can_open_admin_page = logged_in and is_admin
print(can_open_admin_page)  # False
```

Hội có các tính chất quan trọng:

- **Giao hoán:** \(p\land q\equiv q\land p\). Đổi thứ tự hai mệnh đề không đổi giá trị chân lý.
- **Kết hợp:** \((p\land q)\land r\equiv p\land(q\land r)\). Cách đặt ngoặc không làm đổi kết quả khi chỉ có phép hội.
- **Lũy đẳng:** \(p\land p\equiv p\).
- **Phần tử đơn vị:** \(p\land T\equiv p\).
- **Phần tử triệt tiêu:** \(p\land F\equiv F\).

Các tính chất này hữu ích khi rút gọn điều kiện. Ví dụ, \(loggedIn\land True\) có thể rút gọn thành \(loggedIn\).

## 4. Tuyển bao hàm (inclusive disjunction)

**Tuyển** được ký hiệu là \(p\lor q\) và đọc là “\(p\) hoặc \(q\)”. Trong logic mệnh đề, phép tuyển thông thường là **tuyển bao hàm**: biểu thức đúng nếu ít nhất một trong hai mệnh đề đúng, kể cả khi cả hai cùng đúng.

| \(p\) | \(q\) | \(p\lor q\) |
|---|---|---|
| \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(T\) |
| \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(F\) |

Ví dụ, một ứng dụng gửi thông báo nếu người dùng bật thông báo email hoặc bật thông báo SMS. Nếu người dùng bật cả hai kênh, điều kiện vẫn đúng và ứng dụng có thể gửi qua cả hai kênh. Đây là tuyển bao hàm.

Trong Python, phép tuyển được viết là `or`:

```python
email_enabled = True
sms_enabled = True

should_send_notification = email_enabled or sms_enabled
print(should_send_notification)  # True
```

Một số tính chất của tuyển:

- **Giao hoán:** \(p\lor q\equiv q\lor p\).
- **Kết hợp:** \((p\lor q)\lor r\equiv p\lor(q\lor r)\).
- **Lũy đẳng:** \(p\lor p\equiv p\).
- **Phần tử đơn vị:** \(p\lor F\equiv p\).
- **Phần tử triệt tiêu:** \(p\lor T\equiv T\).

Phép tuyển thường xuất hiện khi mô tả điều kiện chấp nhận nhiều trường hợp. Ví dụ, một yêu cầu được xử lý nếu thuộc nhóm ưu tiên hoặc có thời hạn đã đến. Cả hai điều kiện cùng đúng vẫn thỏa mãn biểu thức tuyển.

## 5. Tuyển loại trừ (exclusive disjunction)

**Tuyển loại trừ**, còn gọi là XOR (exclusive OR), được ký hiệu là \(p\oplus q\). Nó đúng khi **chính xác một** trong hai mệnh đề đúng. Nếu cả hai cùng đúng hoặc cùng sai, kết quả là sai.

| \(p\) | \(q\) | \(p\oplus q\) |
|---|---|---|
| \(T\) | \(T\) | \(F\) |
| \(T\) | \(F\) | \(T\) |
| \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(F\) |

Ví dụ, biểu mẫu yêu cầu người dùng chọn đúng một trong hai phương thức nhận kết quả: gửi qua email hoặc gửi qua SMS. Nếu chọn cả hai hoặc không chọn phương thức nào, điều kiện “chọn đúng một” không được thỏa mãn. Với \(p\) là “chọn email” và \(q\) là “chọn SMS”, điều kiện này được biểu diễn bằng \(p\oplus q\).

Ta có thể định nghĩa XOR bằng các phép đã học:

\[
p\oplus q\equiv (p\lor q)\land\neg(p\land q).
\]

Vế \(p\lor q\) yêu cầu ít nhất một mệnh đề đúng; vế \(\neg(p\land q)\) loại bỏ trường hợp cả hai cùng đúng. Kết hợp hai điều kiện cho ta đúng trường hợp một mệnh đề đúng và mệnh đề còn lại sai.

Một dạng tương đương khác là:

\[
p\oplus q\equiv (p\land\neg q)\lor(\neg p\land q).
\]

Biểu thức này liệt kê trực tiếp hai trường hợp được chấp nhận: \(p\) đúng và \(q\) sai, hoặc \(p\) sai và \(q\) đúng.

Trong Python, có thể kiểm tra hai giá trị Boolean khác nhau bằng `!=`:

```python
choose_email = True
choose_sms = False

choose_exactly_one = choose_email != choose_sms
print(choose_exactly_one)  # True
```

Python cũng cho phép dùng toán tử `^` với hai giá trị Boolean để biểu diễn XOR, nhưng ý nghĩa của `^` khác nhau giữa các ngôn ngữ và thường liên quan đến phép XOR trên bit. Khi viết mã, cần kiểm tra quy tắc của ngôn ngữ đang sử dụng và ưu tiên biểu thức rõ nghĩa.

XOR có tính giao hoán và kết hợp:

\[
p\oplus q\equiv q\oplus p,
\]

\[
(p\oplus q)\oplus r\equiv p\oplus(q\oplus r).
\]

Ngoài ra, \(p\oplus F\equiv p\), \(p\oplus T\equiv\neg p\) và \(p\oplus p\equiv F\). Với nhiều mệnh đề, phép XOR lặp cho kết quả đúng khi số mệnh đề đúng là số lẻ; điều này khác với cách hiểu “chính xác một” nếu có từ ba mệnh đề trở lên.

## 6. So sánh bốn phép kết nối bằng một bảng chân trị

Bảng dưới đây đặt phủ định, hội, tuyển bao hàm và tuyển loại trừ cạnh nhau để dễ đối chiếu:

| \(p\) | \(q\) | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\oplus q\) |
|---|---|---|---|---|---|
| \(T\) | \(T\) | \(F\) | \(T\) | \(T\) | \(F\) |
| \(T\) | \(F\) | \(F\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(T\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(T\) | \(F\) | \(F\) | \(F\) |

Điểm phân biệt quan trọng nhất nằm ở dòng đầu tiên và dòng cuối cùng:

- Khi cả \(p\) và \(q\) đều đúng, cả hội và tuyển bao hàm đều đúng, nhưng XOR sai.
- Khi cả hai đều sai, hội, tuyển bao hàm và XOR đều sai; phủ định \(p\) lại đúng.

## 7. Thứ tự ưu tiên và cách đọc biểu thức

Khi một biểu thức có nhiều phép kết nối, cần biết phạm vi của từng phép. Quy ước thường dùng trong logic mệnh đề là phủ định có ưu tiên cao hơn hội, và hội có ưu tiên cao hơn tuyển:

\[
\neg p\land q\lor r
\]

được hiểu là:

\[
((\neg p)\land q)\lor r.
\]

Tuy nhiên, khi biểu thức dài hoặc trộn nhiều phép, nên dùng ngoặc để diễn đạt ý định một cách tường minh. Đặc biệt, không nên tự đoán thứ tự ưu tiên của \(\oplus\) trong một tài liệu hay ngôn ngữ lập trình nếu quy ước chưa được nêu. Hãy viết ngoặc, chẳng hạn \((p\oplus q)\land r\).

Ví dụ, xét:

\[
\neg(p\lor q)\quad\text{và}\quad (\neg p)\lor q.
\]

Hai biểu thức có phạm vi phủ định khác nhau. Biểu thức thứ nhất phủ định toàn bộ mệnh đề tuyển; biểu thức thứ hai chỉ phủ định \(p\) rồi tuyển với \(q\). Không thể bỏ hoặc chuyển ngoặc tùy ý.

## 8. Các luật tương đương logic quan trọng

Các luật tương đương cho phép biến đổi biểu thức mà không làm thay đổi giá trị chân lý. Chúng được dùng để rút gọn điều kiện, chứng minh hai công thức tương đương và biến đổi biểu thức về dạng phù hợp với một thuật toán.

| Luật | Tương đương |
|---|---|
| Phủ định kép | \(\neg\neg p\equiv p\) |
| Giao hoán của hội | \(p\land q\equiv q\land p\) |
| Giao hoán của tuyển | \(p\lor q\equiv q\lor p\) |
| Kết hợp của hội | \((p\land q)\land r\equiv p\land(q\land r)\) |
| Kết hợp của tuyển | \((p\lor q)\lor r\equiv p\lor(q\lor r)\) |
| Phân phối của hội đối với tuyển | \(p\land(q\lor r)\equiv(p\land q)\lor(p\land r)\) |
| Phân phối của tuyển đối với hội | \(p\lor(q\land r)\equiv(p\lor q)\land(p\lor r)\) |
| De Morgan thứ nhất | \(\neg(p\land q)\equiv\neg p\lor\neg q\) |
| De Morgan thứ hai | \(\neg(p\lor q)\equiv\neg p\land\neg q\) |
| Luật bù của hội | \(p\land\neg p\equiv F\) |
| Luật bù của tuyển | \(p\lor\neg p\equiv T\) |
| Lũy đẳng của hội | \(p\land p\equiv p\) |
| Lũy đẳng của tuyển | \(p\lor p\equiv p\) |

### Luật De Morgan

Hai luật De Morgan đặc biệt hữu ích khi phủ định một điều kiện có nhiều thành phần:

\[
\neg(p\land q)\equiv (\neg p)\lor(\neg q),
\]

\[
\neg(p\lor q)\equiv (\neg p)\land(\neg q).
\]

Nói cách khác:

- “Không phải cả \(p\) lẫn \(q\) đều đúng” tương đương “\(p\) sai hoặc \(q\) sai”.
- “Không có \(p\) hoặc \(q\) nào đúng” tương đương “\(p\) sai và \(q\) sai”.

Ví dụ, điều kiện “không phải cả hai điều kiện đã đăng nhập và có quyền đều đúng” là \(\neg(p\land q)\). Theo De Morgan, có thể viết thành \((\neg p)\lor(\neg q)\): người dùng chưa đăng nhập hoặc không có quyền, hoặc cả hai.

### Kiểm tra một luật bằng bảng chân trị

Để xác minh \(\neg(p\land q)\equiv\neg p\lor\neg q\), tính hai vế cho tất cả tổ hợp giá trị của \(p\) và \(q\):

| \(p\) | \(q\) | \(p\land q\) | \(\neg(p\land q)\) | \(\neg p\) | \(\neg q\) | \(\neg p\lor\neg q\) |
|---|---|---|---|---|---|---|
| \(T\) | \(T\) | \(T\) | \(F\) | \(F\) | \(F\) | \(F\) |
| \(T\) | \(F\) | \(F\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(T\) | \(F\) | \(T\) | \(T\) | \(F\) | \(T\) |
| \(F\) | \(F\) | \(F\) | \(T\) | \(T\) | \(T\) | \(T\) |

Hai cột kết quả cuối cùng giống nhau ở mọi dòng, nên hai biểu thức tương đương logic. Phương pháp này có thể áp dụng cho mọi công thức hữu hạn: liệt kê tất cả cách gán giá trị chân lý cho các biến, sau đó so sánh cột kết quả.

## 9. Ứng dụng trong điều kiện chương trình

Các phép kết nối logic là nền tảng của biểu thức điều kiện trong chương trình. Xét một chức năng cho phép tải tài liệu khi người dùng đã đăng nhập và tài liệu được công khai hoặc người dùng là chủ sở hữu.

Đặt:

- \(p\): Người dùng đã đăng nhập.
- \(q\): Tài liệu được công khai.
- \(r\): Người dùng là chủ sở hữu tài liệu.

Điều kiện cho phép tải là:

\[
p\land(q\lor r).
\]

Ta cần đăng nhập, đồng thời tài liệu phải công khai hoặc người dùng phải là chủ sở hữu. Bảng chân trị dưới đây cho thấy điều kiện chỉ đúng khi \(p\) đúng và ít nhất một trong \(q\), \(r\) đúng:

| \(p\) | \(q\) | \(r\) | \(q\lor r\) | \(p\land(q\lor r)\) |
|---|---|---|---|---|
| \(T\) | \(T\) | \(T\) | \(T\) | \(T\) |
| \(T\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(F\) | \(F\) | \(F\) |
| \(F\) | \(T\) | \(T\) | \(T\) | \(F\) |
| \(F\) | \(T\) | \(F\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(T\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(F\) | \(F\) | \(F\) |

Trong Python, điều kiện tương ứng có thể viết:

```python
def can_download(is_logged_in, is_public, is_owner):
    return is_logged_in and (is_public or is_owner)
```

Nếu muốn diễn đạt “người dùng chưa đăng nhập hoặc không có quyền”, có thể dùng:

```python
def access_denied(is_logged_in, has_permission):
    return (not is_logged_in) or (not has_permission)
```

Biểu thức thứ hai là phủ định của \(is\_logged\_in\land has\_permission\) theo luật De Morgan. Khi viết điều kiện lồng nhau, ngoặc giúp người đọc nhận ra chính xác nhóm điều kiện đang được kết hợp.

### Logic hình thức và cách chương trình đánh giá biểu thức

Bảng chân trị mô tả ý nghĩa logic của biểu thức, còn ngôn ngữ lập trình quy định cách biểu thức được thực thi. Nhiều ngôn ngữ dùng đánh giá ngắn mạch (short-circuit): với phép `and`, nếu vế trái sai thì vế phải có thể không được đánh giá; với phép `or`, nếu vế trái đúng thì vế phải có thể không được đánh giá. Kết quả Boolean vẫn tuân theo bảng chân trị, nhưng việc đánh giá có thể ảnh hưởng đến hiệu ứng phụ như ghi log, thay đổi trạng thái hoặc truy cập dữ liệu.

Vì vậy, nên giữ biểu thức điều kiện dễ đọc và tránh đặt thao tác có hiệu ứng phụ vào một vế chỉ được đánh giá có điều kiện. Phép XOR trong logic mệnh đề cũng chỉ xác định quan hệ giá trị chân lý; cách một ngôn ngữ thực thi toán tử tương ứng cần được tra theo quy tắc của ngôn ngữ đó.

## 10. Quy trình lập bảng chân trị

Khi cần xác định giá trị của một biểu thức phức hợp hoặc kiểm tra hai biểu thức có tương đương không, có thể thực hiện theo các bước:

1. **Liệt kê biến mệnh đề.** Ghi tất cả mệnh đề đơn xuất hiện trong biểu thức, không bỏ sót biến.
2. **Tạo các tổ hợp giá trị.** Với \(n\) biến mệnh đề, có \(2^n\) cách gán giá trị chân lý. Mỗi dòng của bảng ứng với một cách gán.
3. **Tính các biểu thức con.** Bắt đầu từ các phép có phạm vi nhỏ nhất, như phủ định một biến hoặc hội/tuyển nằm trong ngoặc.
4. **Tính cột kết quả cuối.** Áp dụng đúng bảng chân trị của từng phép kết nối.
5. **So sánh nếu cần kiểm tra tương đương.** Hai biểu thức tương đương khi cột kết quả giống nhau ở mọi dòng.

Ví dụ, với hai biến \(p\) và \(q\), có \(2^2=4\) dòng. Với ba biến \(p\), \(q\), \(r\), có \(2^3=8\) dòng. Số dòng tăng theo hàm mũ của số biến; vì vậy bảng chân trị rất hữu ích cho công thức nhỏ, nhưng không phải lúc nào cũng là cách hiệu quả nhất để kiểm tra biểu thức có nhiều biến.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Xem \(p\lor q\) là phải có đúng một mệnh đề đúng | Tuyển logic thông thường là tuyển bao hàm; trường hợp cả hai đúng vẫn cho kết quả đúng. |
| Dùng tuyển khi yêu cầu “chính xác một” | Dùng \(p\oplus q\) hoặc \((p\lor q)\land\neg(p\land q)\). |
| Nghĩ \(\neg(p\land q)\) giống \((\neg p)\land q\) | De Morgan cho biết \(\neg(p\land q)\equiv(\neg p)\lor(\neg q)\). |
| Bỏ ngoặc trong biểu thức dài | Ngoặc làm rõ phạm vi phép phủ định và thứ tự kết hợp, giảm nguy cơ hiểu sai. |
| Cho rằng một vài dòng bảng chân trị đủ chứng minh tương đương | Phải kiểm tra mọi cách gán giá trị của các biến liên quan. |
| Đồng nhất toán tử trong mã với ký hiệu logic ở mọi ngôn ngữ | Cú pháp và quy tắc đánh giá khác nhau giữa ngôn ngữ; cần kiểm tra tài liệu của ngôn ngữ đang dùng. |

## 12. Tự kiểm tra

**Câu 1.** Nếu \(p\) sai, giá trị của \(\neg p\) là gì?

**Gợi ý:** Đúng. Phủ định đảo giá trị chân lý, nên phủ định của một mệnh đề sai là đúng.

**Câu 2.** Với \(p=T\) và \(q=F\), hãy tính \(p\land q\), \(p\lor q\) và \(p\oplus q\).

**Gợi ý:** Hội sai vì không phải cả hai đều đúng; tuyển bao hàm đúng vì có ít nhất một mệnh đề đúng; tuyển loại trừ đúng vì chính xác một mệnh đề đúng.

**Câu 3.** Một biểu mẫu bắt buộc người dùng chọn email hoặc SMS, và chấp nhận cả trường hợp chọn cả hai. Nên dùng phép hội, tuyển hay tuyển loại trừ?

**Gợi ý:** Dùng tuyển bao hàm \(p\lor q\), vì chỉ cần ít nhất một kênh được chọn và trường hợp cả hai được chọn vẫn hợp lệ.

**Câu 4.** Viết lại \(\neg(p\lor q)\) bằng phép phủ định và hội.

**Gợi ý:** Theo luật De Morgan, \(\neg(p\lor q)\equiv(\neg p)\land(\neg q)\). Cả hai mệnh đề thành phần đều phải sai.

**Câu 5.** Biểu thức \((p\lor q)\land\neg(p\land q)\) tương đương với phép nào?

**Gợi ý:** Đây là tuyển loại trừ \(p\oplus q\): ít nhất một mệnh đề đúng và không đồng thời cả hai đúng.

## 13. Kết nối với các chủ đề tiếp theo

Phủ định, hội, tuyển và tuyển loại trừ là các phép cơ bản để xây dựng công thức logic phức hợp. Bảng chân trị cung cấp phương pháp kiểm tra trực tiếp ý nghĩa của công thức; luật tương đương, đặc biệt là luật De Morgan, cho phép biến đổi và rút gọn điều kiện. Những kỹ năng này được dùng khi phân tích điều kiện rẽ nhánh, xác định các trường hợp biên, diễn đạt tiền điều kiện/hậu điều kiện và chứng minh một thuật toán chỉ thực hiện thao tác khi các ràng buộc cần thiết được thỏa mãn.

Khi gặp một biểu thức điều kiện, hãy xác định từng mệnh đề đơn, viết rõ phép kết nối, đặt ngoặc theo ý định, rồi kiểm tra các trường hợp đúng/sai quan trọng. Cách làm này giúp biến câu mô tả bằng ngôn ngữ tự nhiên thành một công thức có ngữ nghĩa chính xác và có thể kiểm chứng.