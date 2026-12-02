# Mệnh đề, giá trị chân lý và các phép toán logic

Một chương trình có thể xử lý hàng triệu bản ghi, nhưng quyết định “cho phép hay từ chối” đôi khi chỉ xuất phát từ một biểu thức trả về **đúng** hoặc **sai**. Ví dụ, hệ thống chỉ cho phép tải tài liệu nếu người dùng đã đăng nhập, có quyền truy cập và tài liệu chưa bị khóa. Cách diễn đạt những điều kiện này một cách chính xác thuộc về **logic mệnh đề** — một nền tảng của khoa học máy tính.

Trong chương **Logic và suy luận** của **COMPUTER_SCIENCE_FUNDAMENTALS**, ta sẽ học cách mô hình hóa phát biểu bằng các mệnh đề, xác định giá trị chân lý, kết hợp chúng bằng các phép toán logic và kiểm chứng phép suy luận. Kiến thức này hỗ trợ tư duy tính toán, thiết kế thuật toán, điều kiện trong chương trình, cấu trúc dữ liệu, mạch số và cả cách hệ điều hành, mạng, cơ sở dữ liệu xử lý những quyết định dựa trên trạng thái.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Nhận biết một **mệnh đề** và phân biệt với câu hỏi, mệnh lệnh, câu chưa xác định biến và câu diễn đạt thiếu ngữ cảnh.
2. Giải thích hai giá trị chân lý **đúng (True)** và **sai (False)** trong logic mệnh đề cổ điển.
3. Lập bảng chân lý cho **phủ định (NOT), hội (AND), tuyển (OR), tuyển loại trừ (XOR), kéo theo (IMPLIES)** và **tương đương hai chiều (IFF)**.
4. Tính giá trị của biểu thức logic ghép, dùng dấu ngoặc và các phép biến đổi tương đương để tránh hiểu sai.
5. Phân biệt **hằng đúng**, **mâu thuẫn**, **có thể thỏa mãn** và **tương đương logic**.
6. Kiểm tra suy luận hợp lệ bằng quy tắc và phản ví dụ.
7. Chuyển quy tắc nghiệp vụ thành điều kiện trong chương trình, nhận diện lỗi thường gặp khi dùng Boolean, SQL và dữ liệu chưa biết.

## 2. Mệnh đề là gì?

### 2.1. Định nghĩa

**Mệnh đề (proposition)** là một phát biểu có thể được xác định là **đúng hoặc sai** trong một cách diễn giải đã xác định. Trong **logic mệnh đề cổ điển**, mỗi mệnh đề nhận đúng một trong hai giá trị chân lý và không nhận cả hai đồng thời.

Ví dụ:

- “2 + 3 = 5” là mệnh đề **đúng**.
- “7 là số chẵn” là mệnh đề **sai**.
- “Có một số nguyên tố lớn hơn 10” là mệnh đề **đúng**.
- “Máy chủ A đang hoạt động vào lúc 09:00 ngày 1/1/2026 theo giờ UTC” là mệnh đề: có thể đối chiếu trạng thái tại thời điểm đã nêu.

Một mệnh đề **không nhất thiết đã biết giá trị chân lý** đối với người quan sát. Chẳng hạn, nếu chưa đọc log máy chủ, ta có thể chưa biết phát biểu về trạng thái máy chủ là đúng hay sai. Việc **chưa có thông tin** về giá trị không làm phát biểu mất tính chất mệnh đề khi ngữ cảnh và cách xác định giá trị đã rõ.

### 2.2. Những câu chưa phải mệnh đề xác định

| Câu | Có phải mệnh đề xác định chưa? | Vì sao? |
| --- | --- | --- |
| “4 > 2” | **Có** | Có giá trị đúng rõ ràng |
| “11 là số chẵn” | **Có** | Có giá trị sai rõ ràng |
| “Bạn đã đăng nhập chưa?” | **Không** | Là câu hỏi |
| “Hãy khởi động máy chủ!” | **Không** | Là mệnh lệnh |
| “x > 10” | **Chưa** | Là vị từ/câu mở; chưa biết x |
| “Ngày mai sẽ mưa” | **Cần ngữ cảnh** | Cần nơi chốn và ngày phát biểu để xác định nội dung |
| “Phần mềm này tốt” | **Chưa đủ đặc tả** | “Tốt” cần tiêu chí hoặc cách diễn giải cụ thể |

Nếu thay **x = 12**, câu mở **x > 10** trở thành mệnh đề đúng; nếu thay **x = 7**, trở thành mệnh đề sai. Cách khác là dùng lượng từ như “với mọi x” hoặc “tồn tại x”, nhưng đó thuộc phạm vi **logic vị từ** sẽ được phân biệt ở phần sau.

Phát biểu có chứa thời gian không phải tự động là “không phải mệnh đề”: khi đối tượng, thời điểm và cách kiểm chứng được xác định, nó có thể có giá trị chân lý.

### 2.3. Ký hiệu mệnh đề

Ta thường dùng các chữ cái **p, q, r** để biểu diễn những phát biểu:

- **p:** “Người dùng đã đăng nhập.”
- **q:** “Người dùng có quyền chỉnh sửa.”
- **r:** “Tài liệu đang bị khóa.”

Khi đó, thay vì lặp lại những câu dài, ta viết các biểu thức như:

\[
p\land q\land\neg r
\]

Biểu thức này đọc là: **đã đăng nhập VÀ có quyền chỉnh sửa VÀ tài liệu KHÔNG bị khóa**.

Điều quan trọng là giữ **một ý nghĩa nhất quán cho mỗi ký hiệu** trong toàn bộ bài toán. Nếu lúc đầu p có nghĩa “đã đăng nhập” nhưng giữa bài lại dùng p cho “có quyền”, mọi suy luận phía sau có thể sai dù thao tác ký hiệu đúng.

## 3. Giá trị chân lý và bảng chân lý

### 3.1. Hai giá trị cơ bản

Ký hiệu thông dụng:

| Giá trị | Tiếng Anh | Ký hiệu phổ biến | Biểu diễn thường gặp trong chương trình |
| --- | --- | --- | --- |
| Đúng | True | **T**, **1** | **True** hoặc **true** |
| Sai | False | **F**, **0** | **False** hoặc **false** |

Trong logic mệnh đề, **1 và 0 là ký hiệu cho giá trị chân lý**. Trong ngôn ngữ lập trình, phép chuyển đổi giữa số và kiểu Boolean tùy theo ngôn ngữ; không nên giả định chúng là cùng một kiểu dữ liệu.

### 3.2. Bảng chân lý là gì?

**Bảng chân lý (truth table)** liệt kê mọi cách gán giá trị cho các mệnh đề đầu vào và kết quả của biểu thức ở từng cách gán đó.

Với một biến p có **2** trường hợp. Với hai biến p, q có **4** trường hợp. Tổng quát, với **n** biến mệnh đề độc lập, có:

\[
2^n
\]

cách gán giá trị chân lý.

Ví dụ: 3 biến p, q, r tạo **8** hàng; 10 biến tạo **1.024** hàng; 20 biến tạo **1.048.576** hàng. Chính vì số hàng tăng theo hàm mũ mà lập bảng đầy đủ nhanh chóng trở nên tốn kém khi số biến lớn.

Bảng chân lý phù hợp để học cách suy luận và kiểm tra biểu thức nhỏ; với công thức lớn, có thể cần biến đổi đại số hoặc công cụ giải bài toán thỏa mãn logic.

## 4. Phép phủ định NOT — \(\neg p\)

**Phủ định** đổi giá trị đúng thành sai và sai thành đúng:

| p | \(\neg p\) |
| --- | --- |
| T | F |
| F | T |

Nếu p là “Tài khoản đã được xác thực”, thì \(\neg p\) là “Tài khoản chưa được xác thực”.

Trong Python, phủ định Boolean được viết bằng **not**:

~~~python
da_xac_thuc = False
print(not da_xac_thuc)  # True
~~~

Chú ý sự khác biệt giữa **phủ định một mệnh đề** và **phát biểu một mệnh đề khác**. Ví dụ, “Người dùng không phải quản trị viên” là phủ định của “Người dùng là quản trị viên”; còn “Người dùng là khách” không nhất thiết tương đương với phủ định đó, vì có thể tồn tại vai trò nhân viên, biên tập viên hoặc chủ sở hữu.

Đôi khi phát biểu “không cao” không tương đương với “thấp” vì còn mức “trung bình”. Vì vậy phải xác định miền giá trị trước khi thay một phủ định bằng cách gọi tên một trạng thái khác.

## 5. Phép hội AND — \(p\land q\)

**AND** đúng khi **cả hai** mệnh đề đầu vào đều đúng.

| p | q | \(p\land q\) |
| --- | --- | --- |
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | F |

Ví dụ:

- **p:** Người dùng đã đăng nhập.
- **q:** Người dùng đã đồng ý điều khoản.
- **p ∧ q:** Chỉ tiếp tục khi cả hai điều kiện được đáp ứng.

Trong Python:

~~~python
da_dang_nhap = True
da_dong_y = False

co_the_tiep_tuc = da_dang_nhap and da_dong_y
print(co_the_tiep_tuc)  # False
~~~

Nếu yêu cầu quy định ba điều kiện bắt buộc, ta nối cả ba bằng AND. Chỉ cần **một** điều kiện sai, cả biểu thức AND sai.

Ở mức điện tử số, **cổng AND** nhận các tín hiệu bit đầu vào và tạo đầu ra 1 chỉ khi các bit cần thiết đều bằng 1. Đây là một cầu nối trực tiếp giữa phép toán logic và phần cứng.

## 6. Phép tuyển OR — \(p\lor q\)

**OR** trong logic mệnh đề cổ điển là **OR bao hàm** (*inclusive OR*): kết quả đúng khi **ít nhất một** mệnh đề đúng, kể cả khi **cả hai** cùng đúng.

| p | q | \(p\lor q\) |
| --- | --- | --- |
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

Ví dụ, người dùng được phép xem báo cáo nếu là **chủ sở hữu hoặc quản trị viên**. Một người có cả hai vai trò vẫn có quyền.

~~~python
la_chu_so_huu = True
la_quan_tri_vien = True

co_quyen_xem = la_chu_so_huu or la_quan_tri_vien
print(co_quyen_xem)  # True
~~~

### 6.1. Tại sao phải hỏi “hoặc” bao hàm hay loại trừ?

Trong tiếng Việt, “Bạn có thể chọn A hoặc B” đôi khi mang ý **chỉ chọn một**. Nhưng ký hiệu \(\lor\) cho phép **cả hai**. Khi đặc tả viết “chọn một trong hai”, cần xác định có chấp nhận hai lựa chọn cùng lúc hay không.

Cách diễn đạt rõ:

- “**Ít nhất một** trong A và B” tương ứng OR bao hàm.
- “**Đúng một** trong A và B” tương ứng XOR.
- “**Không quá một** trong A và B” tương ứng phủ định của AND: \(\neg(p\land q)\).

Ba quy tắc này dẫn đến ba tập kết quả khác nhau.

## 7. Phép tuyển loại trừ XOR — \(p\oplus q\)

**XOR** (*exclusive OR*) đúng khi **đúng một** trong hai mệnh đề đúng, và sai khi chúng giống nhau.

| p | q | \(p\oplus q\) |
| --- | --- | --- |
| T | T | F |
| T | F | T |
| F | T | T |
| F | F | F |

Ví dụ: một cấu hình bắt buộc chọn **chính xác một** trong hai chế độ: “thủ công” hoặc “tự động”.

Có thể viết XOR bằng những phép cơ bản:

\[
p\oplus q\equiv (p\lor q)\land\neg(p\land q).
\]

Một cách tương đương khác:

\[
p\oplus q\equiv(p\land\neg q)\lor(\neg p\land q).
\]

Trong Python, với **hai giá trị Boolean**, toán tử **!=** kiểm tra chúng khác nhau; toán tử **^** cũng thực hiện XOR trên Boolean:

~~~python
che_do_thu_cong = True
che_do_tu_dong = False

dung_mot_che_do = che_do_thu_cong != che_do_tu_dong
print(dung_mot_che_do)  # True

print(che_do_thu_cong ^ che_do_tu_dong)  # True
~~~

Dấu **^** cũng được sử dụng cho phép XOR **theo bit** trên số nguyên. Vì vậy nên phân biệt toán tử theo kiểu dữ liệu và ngữ nghĩa ngôn ngữ lập trình. Cần ba lựa chọn trở lên và yêu cầu “đúng một” thì không thể chỉ ghép XOR bừa: phép XOR liên tiếp cho biết **số lượng điều kiện đúng là lẻ**, không bảo đảm **đúng một**.

## 8. Phép kéo theo — \(p\rightarrow q\)

Phép kéo theo được đọc là **“nếu p thì q”**.

Bảng chân lý:

| p | q | \(p\rightarrow q\) |
| --- | --- | --- |
| T | T | T |
| T | F | **F** |
| F | T | T |
| F | F | T |

Phép kéo theo chỉ **sai** khi p đúng nhưng q sai.

### 8.1. Ví dụ: điều kiện cấp quyền

Đặt:

- p: “Người dùng được phép chỉnh sửa.”
- q: “Người dùng đã xác thực.”

Quy tắc **p → q** có nghĩa: **nếu đã được phép chỉnh sửa thì phải được xác thực**.

- Có quyền và đã xác thực: không vi phạm quy tắc.
- Có quyền nhưng chưa xác thực: **vi phạm quy tắc**.
- Không có quyền và đã xác thực: không vi phạm.
- Không có quyền và chưa xác thực: không vi phạm.

Quy tắc **không nói rằng** mọi người đã xác thực đều phải có quyền chỉnh sửa. Đó sẽ là chiều ngược lại, \(q\rightarrow p\), và thường không đúng trong hệ thống phân quyền.

### 8.2. Tại sao tiền đề sai thì kéo theo đúng?

Ví dụ “Nếu số là bội của 4 thì số là số chẵn”. Phát biểu là đúng dù ta xét số **3**: số 3 không phải bội của 4 nên không thể là phản ví dụ cho quy tắc này.

Đây gọi là **đúng rỗng** (*vacuous truth*) của phép kéo theo trong logic cổ điển. Nó khác với cảm giác hội thoại rằng “nếu... thì...” phải mô tả một mối quan hệ nhân quả hoặc một lời hứa được thực hiện.

Điều này cũng giúp phân biệt:

- **p → q**: quy tắc hình thức giữa hai giá trị chân lý.
- **“p gây ra q”**: phát biểu nhân quả, cần bằng chứng về can thiệp và cơ chế; không suy ra chỉ từ bảng chân lý.

### 8.3. Điều kiện đủ và điều kiện cần

Trong \(p\rightarrow q\):

- **p là điều kiện đủ cho q** trong phạm vi quy tắc đã nêu: mỗi khi p đúng thì q phải đúng.
- **q là điều kiện cần cho p**: nếu q sai thì p không thể đúng mà vẫn thỏa quy tắc.

Ví dụ “Được vào phòng máy thì phải có thẻ hợp lệ”:

- “Được vào phòng máy” **đủ để suy ra** “có thẻ hợp lệ”.
- “Có thẻ hợp lệ” **là cần thiết** nhưng chưa chắc **đủ** để được vào; người dùng có thể vẫn thiếu quyền.

Hai cách nói dễ nhầm:

- “**Nếu A thì B**” là \(A\rightarrow B\).
- “**A chỉ khi B**” cũng là \(A\rightarrow B\).
- “**A nếu B**” là \(B\rightarrow A\), nếu “nếu” được dùng đúng nghĩa điều kiện.
- “**A khi và chỉ khi B**” là \(A\leftrightarrow B\).

Trong mô tả nghiệp vụ, nên chuyển về điều kiện rõ ràng và xác minh ý định của người yêu cầu, vì ngôn ngữ tự nhiên có thể mơ hồ.

### 8.4. Biểu thức tương đương

Một phép kéo theo có thể viết chỉ bằng NOT và OR:

\[
p\rightarrow q\equiv\neg p\lor q.
\]

Bảng kiểm tra:

| p | q | \(p\rightarrow q\) | \(\neg p\lor q\) |
| --- | --- | --- | --- |
| T | T | T | T |
| T | F | F | F |
| F | T | T | T |
| F | F | T | T |

Bảng có các cột kết quả hoàn toàn giống nhau, nên hai biểu thức **tương đương logic**.

Đây là **phép kéo theo vật chất** (*material implication*) của logic cổ điển. Nó không mô tả mọi sắc thái của câu điều kiện trong giao tiếp đời thường.

## 9. Phép tương đương hai chiều — \(p\leftrightarrow q\)

**Biconditional**, hay **IFF** (*if and only if*), đúng khi hai mệnh đề **cùng giá trị chân lý**.

| p | q | \(p\leftrightarrow q\) |
| --- | --- | --- |
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | T |

Định nghĩa:

\[
p\leftrightarrow q\equiv(p\rightarrow q)\land(q\rightarrow p).
\]

Đồng thời:

\[
p\leftrightarrow q\equiv(p\land q)\lor(\neg p\land\neg q).
\]

Ví dụ: “Một số nguyên n được xem là **chẵn khi và chỉ khi** n chia hết cho 2.” Ở đây hai chiều đều đúng theo định nghĩa số chẵn.

Trong đặc tả hệ thống, phát biểu “Trạng thái **ACTIVE** khi và chỉ khi hợp đồng còn hiệu lực” là một cam kết mạnh: không chỉ hợp đồng còn hiệu lực thì ACTIVE, mà bất cứ khi nào ACTIVE cũng phải có hợp đồng còn hiệu lực. Nếu dữ liệu có trạng thái “tạm khóa”, “chờ đồng bộ” hoặc “đang xác minh”, cam kết này có thể quá mạnh.

## 10. Bảng chân lý tổng hợp

Đây là bảng đối chiếu các phép toán hai đầu vào đã học:

| p | q | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\oplus q\) | \(p\rightarrow q\) | \(p\leftrightarrow q\) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T | T | F | T | T | F | T | T |
| T | F | F | F | T | T | F | F |
| F | T | T | F | T | T | T | F |
| F | F | T | F | F | F | T | T |

Để ghi nhớ:

- **NOT**: đảo đúng/sai.
- **AND**: tất cả điều kiện đều đúng.
- **OR**: có ít nhất một điều kiện đúng.
- **XOR**: đúng một điều kiện đúng (với hai đầu vào).
- **IMPLIES**: chỉ sai khi tiền đề đúng, kết luận sai.
- **IFF**: hai phía cùng đúng hoặc cùng sai.

### 10.1. Cách tính một biểu thức ghép

Xét biểu thức:

\[
F=(p\land q)\lor\neg r.
\]

Với \(p=T,\ q=F,\ r=F\):

1. \(p\land q=T\land F=F\).
2. \(\neg r=\neg F=T\).
3. \(F=F\lor T=T\).

Một ví dụ khác:

\[
G=(p\lor q)\land(\neg p\lor r).
\]

Với \(p=T,\ q=F,\ r=F\):

1. \(p\lor q=T\).
2. \(\neg p=F\), nên \(\neg p\lor r=F\).
3. \(G=T\land F=F\).

Việc tính từng biểu thức con giúp tránh sai sót khi công thức dài.

### 10.2. Thứ tự ưu tiên

Trong tài liệu logic cơ bản, một quy ước phổ biến là NOT trước AND, rồi OR, kéo theo và cuối cùng tương đương hai chiều. Tuy nhiên, **quy ước và thứ tự toán tử có thể khác nhau giữa tài liệu và ngôn ngữ lập trình**; XOR cũng không có thứ tự ưu tiên thống nhất giữa các hệ ký hiệu.

**Hãy dùng dấu ngoặc để biểu đạt đúng ý**, ví dụ:

\[
p\lor(q\land r)\quad\text{khác với}\quad(p\lor q)\land r.
\]

Tại \(p=T,\ q=F,\ r=F\), biểu thức thứ nhất đúng nhưng biểu thức thứ hai sai.

Trong Python, riêng các toán tử logic Boolean thường dùng có thứ tự **not → and → or**. Các phép so sánh, toán tử bit và cú pháp khác có quy tắc riêng, nên dấu ngoặc vẫn giúp mã dễ đọc và giảm lỗi.

## 11. Tương đương logic và các luật biến đổi

Hai công thức **tương đương logic** khi **cho cùng giá trị chân lý với mọi phép gán** các biến liên quan.

Ký hiệu:

\[
A\equiv B.
\]

Điều này **mạnh hơn** việc chúng cùng đúng trong một tình huống cụ thể. Nếu tìm được **một phép gán** khiến A và B khác nhau, ta đã chứng minh chúng **không tương đương**.

### 11.1. Những luật quan trọng

| Tên luật | Công thức |
| --- | --- |
| Phủ định kép | \(\neg(\neg p)\equiv p\) |
| Giao hoán AND | \(p\land q\equiv q\land p\) |
| Giao hoán OR | \(p\lor q\equiv q\lor p\) |
| Kết hợp AND | \((p\land q)\land r\equiv p\land(q\land r)\) |
| Kết hợp OR | \((p\lor q)\lor r\equiv p\lor(q\lor r)\) |
| Phân phối AND | \(p\land(q\lor r)\equiv(p\land q)\lor(p\land r)\) |
| Phân phối OR | \(p\lor(q\land r)\equiv(p\lor q)\land(p\lor r)\) |
| Lũy đẳng AND | \(p\land p\equiv p\) |
| Lũy đẳng OR | \(p\lor p\equiv p\) |
| Hấp thụ AND | \(p\land(p\lor q)\equiv p\) |
| Hấp thụ OR | \(p\lor(p\land q)\equiv p\) |
| Đơn vị AND | \(p\land T\equiv p\) |
| Đơn vị OR | \(p\lor F\equiv p\) |
| Phần tử triệt tiêu AND | \(p\land F\equiv F\) |
| Phần tử triệt tiêu OR | \(p\lor T\equiv T\) |
| Loại trừ mâu thuẫn | \(p\land\neg p\equiv F\) |
| Bài trung | \(p\lor\neg p\equiv T\) |

Các luật này thuộc logic Boolean **hai giá trị**. Không nên áp dụng máy móc cho dữ liệu **NULL** trong SQL hoặc một ngôn ngữ có quy tắc đánh giá khác, nếu chưa kiểm tra ngữ nghĩa.

### 11.2. Hai luật De Morgan

Một cặp luật đặc biệt hữu ích khi phủ định điều kiện phức hợp:

\[
\neg(p\land q)\equiv\neg p\lor\neg q.
\]

\[
\neg(p\lor q)\equiv\neg p\land\neg q.
\]

Diễn giải:

- “**Không phải cả A và B đều đúng**” tương đương “**A sai hoặc B sai**”.
- “**Không có A hoặc B nào đúng**” tương đương “**A sai và B sai**”.

Ví dụ: yêu cầu **không cho phép** khi người dùng *chưa đăng nhập* hoặc *không có quyền*:

\[
\neg(\text{đã đăng nhập}\land\text{có quyền})
\equiv
\neg\text{đã đăng nhập}\lor\neg\text{có quyền}.
\]

Nếu viết sai thành “chưa đăng nhập **và** không có quyền”, ta sẽ bỏ sót trường hợp người dùng đã đăng nhập nhưng không có quyền.

### 11.3. Chứng minh một luật bằng bảng chân lý

Kiểm tra \(\neg(p\land q)\equiv\neg p\lor\neg q\):

| p | q | \(p\land q\) | \(\neg(p\land q)\) | \(\neg p\lor\neg q\) |
| --- | --- | --- | --- | --- |
| T | T | T | F | F |
| T | F | F | T | T |
| F | T | F | T | T |
| F | F | F | T | T |

Vì hai cột cuối giống nhau ở **tất cả các hàng**, luật được chứng minh trong phạm vi hai biến Boolean.

### 11.4. Biến đổi từng bước

Cho:

\[
H=\neg(p\land(q\lor r)).
\]

Áp dụng De Morgan bên ngoài:

\[
H\equiv\neg p\lor\neg(q\lor r).
\]

Áp dụng De Morgan bên trong:

\[
H\equiv\neg p\lor(\neg q\land\neg r).
\]

Biểu thức cuối có thể hữu ích khi viết điều kiện từ chối: hoặc điều kiện p không đạt, hoặc cả hai lựa chọn q và r đều không đạt.

Khi biến đổi biểu thức trong **chương trình thực**, cần cân nhắc thêm tác dụng phụ của hàm, ngoại lệ và thứ tự đánh giá; tính tương đương về **giá trị Boolean thuần** chưa chắc đồng nghĩa hai đoạn mã có cùng hành vi nếu các toán hạng gọi hàm có tác dụng phụ.

## 12. Hằng đúng, mâu thuẫn và khả năng thỏa mãn

Không phải mọi công thức đều đúng hoặc sai trong mọi phép gán. Ta phân loại chúng như sau:

| Loại | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Hằng đúng (tautology)** | Đúng với mọi phép gán | \(p\lor\neg p\) |
| **Mâu thuẫn (contradiction)** | Sai với mọi phép gán | \(p\land\neg p\) |
| **Có thể thỏa mãn (satisfiable)** | Đúng ở **ít nhất một** phép gán | \(p\land q\) |
| **Ngẫu hợp (contingency)** | Có phép gán làm đúng và phép gán làm sai | \(p\rightarrow q\) |

Cần phân biệt:

- Mọi hằng đúng đều **có thể thỏa mãn**, vì nó đúng với ít nhất một phép gán.
- Một công thức mâu thuẫn **không thể thỏa mãn**.
- “Có thể thỏa mãn” **không đồng nghĩa** “luôn đúng”.
- Một công thức ngẫu hợp là công thức **vừa có trường hợp đúng vừa có trường hợp sai**.

Ví dụ quy tắc:

\[
\text{cho phép} = p\land\neg p
\]

là mâu thuẫn: không người dùng nào có thể đáp ứng nếu p luôn mang cùng nghĩa và cùng trạng thái trong một lần đánh giá. Trong đặc tả phần mềm, đây là dấu hiệu thiết kế có yêu cầu xung đột.

### 12.1. Bài toán SAT

**SAT (Boolean satisfiability)** hỏi: *Có cách gán True/False nào khiến một công thức logic đúng không?*

Ví dụ:

\[
(p\lor q)\land(\neg p\lor r).
\]

Chọn \(p=T,\ q=F,\ r=T\) thì cả hai vế AND đều đúng; công thức **có thể thỏa mãn**.

Một bộ giải SAT có thể kiểm tra sự tồn tại nghiệm cho những tập ràng buộc lớn. Ứng dụng gồm kiểm chứng phần cứng, kiểm tra cấu hình, lập lịch, phân tích lỗi và kiểm tra các quy tắc có mâu thuẫn. Với ít biến, ta có thể duyệt **\(2^n\)** phép gán; với nhiều biến, các thuật toán và phép biểu diễn chuyên biệt thường hiệu quả hơn cách duyệt thô, dù bài toán SAT tổng quát có độ khó lý thuyết cao.

### 12.2. Dạng chuẩn CNF và DNF

Hai dạng công thức phổ biến:

- **CNF — dạng chuẩn hội:** AND của các mệnh đề tuyển (các nhóm OR), ví dụ \((p\lor q)\land(\neg p\lor r)\).
- **DNF — dạng chuẩn tuyển:** OR của các mệnh đề hội (các nhóm AND), ví dụ \((p\land q)\lor(\neg p\land r)\).

Hai ví dụ vừa nêu **không được khẳng định là tương đương**; chúng chỉ minh họa cấu trúc. Khi chuyển công thức sang CNF hoặc DNF, phải dùng các phép biến đổi hợp lệ để giữ đúng ngữ nghĩa.

## 13. Từ mệnh đề tới phép suy luận

Biết tính đúng/sai của công thức là một bước. **Suy luận** còn hỏi: từ các mệnh đề cho trước, ta có được phép kết luận một mệnh đề khác không?

### 13.1. Tính hợp lệ của suy luận

Một suy luận **hợp lệ (valid)** khi **không tồn tại** cách gán giá trị làm **mọi tiền đề đều đúng** nhưng **kết luận sai**.

Tính hợp lệ liên quan đến **cấu trúc suy luận**, không phải việc các tiền đề có thật trong đời sống hay không.

Một suy luận **vững chắc (sound)** cần cả:

1. Hình thức suy luận hợp lệ.
2. Các tiền đề thực tế đúng trong cách diễn giải đang xét.

### 13.2. Modus ponens — khẳng định tiền đề

~~~text
p → q
p
──────
q
~~~

Ví dụ:

- Nếu một tài khoản đã bị khóa thì tài khoản không được đăng nhập.
- Tài khoản A đã bị khóa.
- Vậy tài khoản A không được đăng nhập.

Đây là một cấu trúc hợp lệ. Việc áp dụng vào một tài khoản thật vẫn đòi hỏi tiền đề “đã bị khóa” được xác minh.

### 13.3. Modus tollens — phủ định kết luận

~~~text
p → q
¬q
──────
¬p
~~~

Ví dụ:

- Nếu một kết nối được chấp nhận thì nó đã qua kiểm tra xác thực.
- Kết nối này **chưa** qua kiểm tra xác thực.
- Vậy kết nối này **không** được chấp nhận (nếu hệ thống thực thi quy tắc đã nêu).

Đây cũng là suy luận hợp lệ.

### 13.4. Phản ví dụ cho suy luận sai

Lỗi thường gặp: **khẳng định hệ quả**.

~~~text
p → q
q
──────
p      (KHÔNG hợp lệ)
~~~

Ví dụ:

- Nếu một số chia hết cho 4 thì nó chẵn.
- Số 6 chẵn.
- Vậy số 6 chia hết cho 4.

Kết luận sai. Phản ví dụ có \(p=F\), \(q=T\), làm **hai tiền đề đều đúng** nhưng kết luận p sai.

Lỗi khác: **phủ định tiền đề**.

~~~text
p → q
¬p
──────
¬q     (KHÔNG hợp lệ)
~~~

Ví dụ “Không chia hết cho 4, vậy số đó không chẵn” bị bác bỏ bởi số 6.

### 13.5. Phản đảo, đảo và phủ định tương ứng

Với \(p\rightarrow q\):

| Tên gọi | Công thức | Có tương đương với \(p\rightarrow q\)? |
| --- | --- | --- |
| **Mệnh đề gốc** | \(p\rightarrow q\) | Có, chính nó |
| **Đảo (converse)** | \(q\rightarrow p\) | **Không nhất thiết** |
| **Phản đảo (contrapositive)** | \(\neg q\rightarrow\neg p\) | **Có** |
| **Phủ định đảo (inverse)** | \(\neg p\rightarrow\neg q\) | **Không nhất thiết** |

Mệnh đề đảo và phủ định đảo **tương đương với nhau**, nhưng không nhất thiết tương đương với mệnh đề gốc.

Ví dụ “Nếu chia hết cho 4 thì chẵn” tương đương “Nếu không chẵn thì không chia hết cho 4”. Nó **không** tương đương “Nếu chẵn thì chia hết cho 4”.

Đây là lý do viết đúng chiều điều kiện trong yêu cầu nghiệp vụ rất quan trọng.

## 14. Tạo và kiểm tra bảng chân lý bằng Python

Ta có thể dùng chương trình để liệt kê tất cả các phép gán cho một biểu thức nhỏ. Python cung cấp **itertools.product** để tạo các tổ hợp Boolean.

~~~python
from itertools import product

print("p     q     NOT p   AND    OR     XOR    IMPLIES  IFF")
for p, q in product((True, False), repeat=2):
    not_p = not p
    and_pq = p and q
    or_pq = p or q
    xor_pq = p != q
    implies = (not p) or q
    iff = p == q
    print(
        f"{str(p):5} {str(q):5} {str(not_p):7} "
        f"{str(and_pq):6} {str(or_pq):6} "
        f"{str(xor_pq):6} {str(implies):8} {iff}"
    )
~~~

Giải thích:

1. **product((True, False), repeat=2)** sinh đúng **4** cặp.
2. Biến **implies** biểu diễn \(p\rightarrow q\) qua \(\neg p\lor q\).
3. Biến **iff** dùng phép so sánh hai Boolean có bằng nhau không.
4. Kết quả được in theo từng hàng để so sánh với bảng chân lý.

Thử kiểm tra hai luật De Morgan:

~~~python
from itertools import product

for p, q in product((False, True), repeat=2):
    assert (not (p and q)) == ((not p) or (not q))
    assert (not (p or q)) == ((not p) and (not q))

print("Hai luat De Morgan dung voi moi phep gan Boolean.")
~~~

Phương pháp duyệt toàn bộ cần khoảng **O(2^n)** phép gán với n biến. Nếu đánh giá một công thức có **m** phép toán logic ở mỗi phép gán, chi phí trực tiếp có thể vào khoảng **O(m × 2^n)**. Đây là một ví dụ cụ thể về cách **độ phức tạp thuật toán** xuất hiện từ một công cụ kiểm chứng logic.

Mã trên phù hợp với biểu thức Boolean thuần. Nó không đủ để chứng minh một chương trình có mạng, dữ liệu thay đổi, tác dụng phụ và xử lý đồng thời là đúng trong mọi trường hợp.

## 15. Ứng dụng 1: điều kiện và phân quyền trong chương trình

Giả sử một dịch vụ cho phép chỉnh sửa tài liệu khi người dùng:

1. Đã xác thực.
2. Là **chủ tài liệu hoặc quản trị viên**.
3. Không bị đình chỉ.

Đặt:

- p: đã xác thực;
- q: là chủ tài liệu;
- r: là quản trị viên;
- s: bị đình chỉ.

Quy tắc cho phép:

\[
A=p\land(q\lor r)\land\neg s.
\]

### 15.1. Hiện thực trực tiếp

~~~python
def co_quyen_sua(da_xac_thuc, la_chu, la_admin, bi_dinh_chi):
    return (
        da_xac_thuc
        and (la_chu or la_admin)
        and not bi_dinh_chi
    )

print(co_quyen_sua(True, True, False, False))   # True
print(co_quyen_sua(True, False, True, True))    # False
print(co_quyen_sua(False, True, False, False))  # False
~~~

Đoạn mã trên **giả định cả bốn tham số là Boolean đáng tin cậy**. Trong dịch vụ thực tế, phải kiểm tra quyền từ nguồn đáng tin cậy ở phía máy chủ; một cờ **is_admin=True** do trình duyệt gửi lên không đủ để cấp quyền.

### 15.2. Phủ định để viết điều kiện từ chối

Từ công thức trên:

\[
\neg A=\neg[p\land(q\lor r)\land\neg s].
\]

Áp dụng De Morgan:

\[
\neg A\equiv\neg p\lor\neg(q\lor r)\lor s.
\]

Tiếp tục:

\[
\neg A\equiv\neg p\lor(\neg q\land\neg r)\lor s.
\]

Nghĩa là **từ chối** nếu:

- Chưa xác thực; **hoặc**
- Vừa không phải chủ vừa không phải quản trị viên; **hoặc**
- Đang bị đình chỉ.

Điều kiện cho phép và từ chối là hai cách biểu diễn tương đương **nếu cùng đọc một trạng thái nhất quán và các giá trị đều là Boolean**.

### 15.3. Những lỗi cú pháp mang hậu quả logic

Trong Python:

~~~python
vai_tro = "viewer"

# Sai: chuỗi "admin" là một giá trị truthy.
if vai_tro == "owner" or "admin":
    print("Nhanh sai: nhanh nay luon duoc chay")

# Đúng:
if vai_tro == "owner" or vai_tro == "admin":
    print("Co vai tro duoc phep")

# Cũng đúng, rõ ràng khi so sánh nhiều giá trị:
if vai_tro in ("owner", "admin"):
    print("Co vai tro duoc phep")
~~~

Lỗi đầu tiên là một ví dụ quan trọng: trình thông dịch đánh giá **hai toán hạng của OR**, không hiểu “owner hoặc admin” theo ý con người. Chuỗi không rỗng là **truthy**, vì vậy nhánh được chạy.

Một lỗi tương tự:

~~~python
x = 3

if x == 1 or 2:  # Sai nếu muốn kiểm tra x bằng 1 hoặc 2.
    print("Nhanh nay van duoc chay khi x = 3")

if x == 1 or x == 2:  # Đúng.
    print("x bang 1 hoac 2")
~~~

Đây là lý do nên biểu diễn quy tắc thành công thức trước khi dịch sang mã, rồi viết test cho từng trường hợp.

### 15.4. Short-circuit và tác dụng phụ

Trong nhiều ngôn ngữ lập trình, **AND** và **OR** được đánh giá theo cơ chế **short-circuit**:

- Với **A AND B**, nếu A đã sai thì có thể bỏ qua B.
- Với **A OR B**, nếu A đã đúng thì có thể bỏ qua B.

Trong Python:

~~~python
du_lieu = None

# Điều kiện thứ hai không được đánh giá khi du_lieu is None.
if du_lieu is not None and len(du_lieu) > 0:
    print("Co du lieu")
~~~

Khi biến đổi biểu thức logic của chương trình, cần để ý **thứ tự đánh giá, ngoại lệ và tác dụng phụ**. Ví dụ hoán đổi hai điều kiện mà một điều kiện gọi API, ghi log hoặc cập nhật trạng thái có thể khiến chương trình khác hành vi, dù biểu thức Boolean thuần tương đương.

Ngoài ra, toán tử **and** và **or** của Python có thể trả về **toán hạng gốc** chứ không nhất thiết là kiểu bool. Khi đặc tả yêu cầu Boolean chính xác, nên xác thực kiểu và ngữ nghĩa thay vì dựa trên các giá trị truthy/falsy tùy tiện.

## 16. Ứng dụng 2: biểu diễn logic bằng mạch số

Logic Boolean là nền tảng của **cổng logic** trong phần cứng:

| Phép toán | Cổng tương ứng | Ý nghĩa |
| --- | --- | --- |
| \(\neg p\) | NOT | Đảo tín hiệu |
| \(p\land q\) | AND | Tín hiệu ra 1 khi cả hai vào là 1 |
| \(p\lor q\) | OR | Tín hiệu ra 1 khi ít nhất một vào là 1 |
| \(p\oplus q\) | XOR | Tín hiệu ra 1 khi hai đầu vào khác nhau |
| \(\neg(p\land q)\) | NAND | Phủ định AND |
| \(\neg(p\lor q)\) | NOR | Phủ định OR |

Mạch **bộ cộng nửa (half adder)** nhận hai bit \(a,b\) và tính:

\[
\text{sum}=a\oplus b,\qquad
\text{carry}=a\land b.
\]

Bảng:

| a | b | sum | carry |
| --- | --- | --- | --- |
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Khi cộng hai bit bằng 1, tổng ở vị trí hiện tại là 0 và có nhớ sang cột kế tiếp là 1. Từ những khối nhỏ như vậy, phần cứng có thể xây dựng những mạch số học lớn hơn.

~~~mermaid
flowchart LR
    A["Bit a"] --> X["XOR"]
    B["Bit b"] --> X
    A --> Y["AND"]
    B --> Y
    X --> S["sum"]
    Y --> C["carry"]
~~~

Tương đương logic giúp **đơn giản hóa mạch** để giảm số cổng hoặc thay đổi cấu trúc, nhưng chi phí thực tế còn chịu ảnh hưởng của độ trễ tín hiệu, công nghệ sản xuất và các ràng buộc phần cứng. Công thức có ít ký hiệu hơn không nhất thiết luôn cho mạch vật lý nhanh hơn.

## 17. Ứng dụng 3: logic trong cơ sở dữ liệu và dữ liệu thiếu

### 17.1. Boolean cổ điển khác với giá trị UNKNOWN trong SQL

Trong SQL, khi so sánh liên quan đến **NULL**, kết quả thường là **UNKNOWN** — tức một trạng thái logic thứ ba trong điều kiện truy vấn, không phải False.

Ví dụ:

~~~sql
SELECT *
FROM students
WHERE graduated = TRUE;
~~~

Nếu trường **graduated** là NULL, điều kiện **graduated = TRUE** cho kết quả UNKNOWN. Mệnh đề **WHERE** chỉ giữ những dòng có điều kiện đánh giá là **TRUE**, vì vậy dòng NULL không xuất hiện.

Trong SQL tiêu chuẩn, so sánh **NULL = NULL** cũng cho UNKNOWN; muốn kiểm tra giá trị NULL, dùng **IS NULL** hoặc **IS NOT NULL**.

~~~sql
SELECT *
FROM students
WHERE graduated IS NULL;
~~~

Điểm cần nhớ: “**chưa biết đã tốt nghiệp hay chưa**” khác với “**chưa tốt nghiệp**”. Nếu gán thiếu dữ liệu thành False, báo cáo và quy tắc nghiệp vụ có thể bị sai.

### 17.2. Logic ba giá trị: vài trường hợp tiêu biểu

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Ngoài ra, **NOT UNKNOWN** vẫn là **UNKNOWN**.

Một số đẳng thức quen thuộc của logic Boolean hai giá trị không còn đúng theo nghĩa mọi trường hợp khi có UNKNOWN; chẳng hạn:

\[
p\lor\neg p
\]

cho **UNKNOWN** nếu p là UNKNOWN, chứ không phải TRUE. Vì vậy không thể mặc định mọi phép biến đổi được học trong bảng chân lý hai giá trị sẽ giữ cùng ngữ nghĩa khi đưa trực tiếp vào truy vấn SQL có NULL.

### 17.3. Kiểm tra trạng thái trước khi quyết định

Nếu người dùng chỉ được phép xem tài liệu khi **đã xác thực AND có quyền**, một giá trị quyền **chưa xác định** không nên tự động biến thành “được phép”. Thiết kế an toàn thường yêu cầu trạng thái đủ tin cậy mới cấp quyền; cách hiển thị lỗi, yêu cầu xác minh hoặc thử lại phải được đặc tả rõ.

Sự khác biệt giữa **False**, **UNKNOWN**, **lỗi kết nối** và **không nhận được phản hồi** còn xuất hiện ở mạng, hệ thống phân tán và dịch vụ xét quyền. Chuyển tất cả thành một biến Boolean thường đánh mất thông tin cần thiết để xử lý chính xác.

## 18. Ứng dụng 4: logic trong thuật toán và hệ thống

### 18.1. Đặc tả và bất biến

Một quy tắc có thể phát biểu:

> “Nếu thao tác chuyển tiền đã được xác nhận, thì số dư của hai tài khoản phải thỏa quy tắc cập nhật đã duyệt.”

Có thể dùng \(p\rightarrow q\) làm một phần điều kiện kiểm tra: **p** là “đã xác nhận giao dịch”, **q** là “các cập nhật liên quan thỏa bất biến”.

Tuy nhiên, viết công thức **không tự thực thi** yêu cầu. Các thao tác ghi cơ sở dữ liệu còn cần cơ chế giao dịch thích hợp và xử lý lỗi khi hai tiến trình truy cập đồng thời.

### 18.2. Logic của truy vấn tìm kiếm

Giả sử bộ lọc tài liệu yêu cầu:

- Tài liệu thuộc lĩnh vực khoa học máy tính (**p**).
- Đồng thời, tài liệu miễn phí (**q**) **hoặc** người dùng có gói trả phí (**r**).

Biểu thức đúng:

\[
p\land(q\lor r).
\]

Nếu viết thành:

\[
(p\land q)\lor r,
\]

hệ thống sẽ có thể trả cả tài liệu **không thuộc khoa học máy tính** cho người dùng trả phí. Một thay đổi vị trí dấu ngoặc làm thay đổi tập kết quả, dù chương trình vẫn chạy.

### 18.3. Trạng thái hệ điều hành và mạng

Các chương trình ra quyết định dựa trên nhiều trạng thái: tệp đã mở chưa, tiến trình có quyền truy cập không, kết nối còn hoạt động không, yêu cầu đã được xác nhận chưa. Phép Boolean giúp biểu diễn **quy tắc quyết định**; nhưng cần định nghĩa rõ:

- Trạng thái được đo tại thời điểm nào?
- Thông tin có còn đúng vào lúc thực hiện hành động không?
- Hai tiến trình có thể cùng thay đổi trạng thái không?
- Khi không biết trạng thái do timeout, nên trả lỗi, thử lại hay tiếp tục?

Ví dụ, kiểm tra “tệp tồn tại” rồi mới mở tệp có thể gặp trường hợp tệp bị xóa ở khoảng giữa. Đây là vấn đề **thời điểm kiểm tra so với thời điểm sử dụng** (time-of-check to time-of-use). Một biểu thức Boolean đúng lúc kiểm tra không bảo đảm trạng thái vẫn đúng khi thao tác tiếp theo diễn ra.

### 18.4. Logic và độ phức tạp

Một biểu thức có số lượng điều kiện cố định thường đánh giá được với thời gian và bộ nhớ hằng số theo kích thước dữ liệu đầu vào, **nếu** mỗi điều kiện con có chi phí hằng số.

Nhưng nếu một điều kiện con truy vấn toàn bộ cơ sở dữ liệu, gọi API mạng hoặc duyệt danh sách n phần tử, không thể coi toàn bộ biểu thức có chi phí O(1). Độ phức tạp của chương trình phụ thuộc **chi phí thực tế của các điều kiện con**, cách đánh giá và cấu trúc dữ liệu được sử dụng.

## 19. Phân biệt logic mệnh đề với logic vị từ

Logic mệnh đề coi p, q là các mệnh đề **nguyên tử**, không phân tích các thành phần bên trong chúng. Nhưng nhiều yêu cầu trong khoa học máy tính nói về **mọi** đối tượng hoặc **tồn tại** đối tượng.

Ví dụ:

- “Mọi học viên đã xác thực đều có mã định danh.”
- “Tồn tại một máy chủ đang xử lý yêu cầu.”

Ta thường dùng **logic vị từ** để diễn tả:

\[
\forall x,\ \text{Authenticated}(x)\rightarrow\text{HasId}(x)
\]

và:

\[
\exists s,\ \text{ProcessingRequest}(s).
\]

Trong đó:

- \(\forall\) nghĩa là **với mọi** đối tượng thuộc miền xét.
- \(\exists\) nghĩa là **tồn tại ít nhất một** đối tượng.
- Các biểu thức như **Authenticated(x)** là vị từ có đối số.

Hai ví dụ này minh họa giới hạn của logic mệnh đề khi cần diễn tả quan hệ giữa nhiều đối tượng. Phần trọng tâm của bài hiện tại vẫn là các mệnh đề đã có giá trị chân lý và phép kết hợp của chúng.

## 20. Những lỗi suy luận và lập trình thường gặp

| Lỗi | Ví dụ | Cách tránh |
| --- | --- | --- |
| **Nhầm OR với XOR** | “Chọn A hoặc B” nhưng hệ thống vẫn cho chọn cả hai | Xác nhận “ít nhất một” hay “đúng một” |
| **Đảo chiều kéo theo** | “Có quyền thì đã xác thực” bị hiểu thành “đã xác thực thì có quyền” | Viết p → q và kiểm tra chiều ngược bằng phản ví dụ |
| **Nhầm tương quan với nhân quả** | “Nếu CPU cao thì độ trễ cao” bị coi là CPU luôn là nguyên nhân | Tách quy tắc logic khỏi bằng chứng nhân quả |
| **Sai dấu ngoặc** | \(p\land(q\lor r)\) đổi thành \((p\land q)\lor r\) | Đặt ngoặc rõ ràng và kiểm tra bảng chân lý |
| **Phủ định sai** | \(\neg(p\lor q)\) bị viết thành \(\neg p\lor\neg q\) | Dùng De Morgan: \(\neg p\land\neg q\) |
| **Xem False như chưa biết** | Quyền chưa trả lời được đổi thành False hoặc True tùy tiện | Mô hình hóa UNKNOWN và lỗi độc lập |
| **Nhầm giá trị truthy với Boolean** | Trong Python, chuỗi không rỗng được đánh giá là đúng | Kiểm tra kiểu và viết so sánh đầy đủ |
| **Quên short-circuit** | Đổi thứ tự hai hàm điều kiện có tác dụng phụ | Tách logic thuần khỏi thao tác có tác dụng phụ |
| **Cho rằng bảng chân lý giải quyết mọi lỗi** | Quy tắc đúng nhưng ghi dữ liệu bị tranh chấp | Kiểm thử giao dịch, truy cập đồng thời và thời điểm |
| **Không xác định miền phát biểu** | “Mọi người dùng đều có quyền” nhưng không biết loại tài khoản | Xác định đối tượng, quyền và phạm vi trước khi lượng hóa |

## 21. Bài tập thực hành

### Bài 1 — Phân loại câu

Cho các câu sau, hãy xác định câu nào là **mệnh đề xác định**, câu nào chưa phải mệnh đề:

1. “9 > 5.”
2. “Bạn có sử dụng Linux không?”
3. “Hãy xóa tệp này.”
4. “n chia hết cho 3.”
5. “17 là số nguyên tố.”
6. “Máy chủ S ngừng hoạt động lúc 12:00 UTC ngày 1/1/2026.”

Với câu chưa phải mệnh đề nhưng có thể chuyển đổi, nêu cách cung cấp đủ ngữ cảnh.

### Bài 2 — Tính giá trị chân lý

Cho \(p=T,\ q=F,\ r=T\). Tính:

1. \(\neg p\).
2. \(p\land q\).
3. \(q\lor r\).
4. \(p\oplus r\).
5. \(q\rightarrow p\).
6. \(p\leftrightarrow r\).
7. \((p\land\neg q)\lor r\).
8. \(\neg(p\lor q)\).

### Bài 3 — OR và XOR

Một hệ thống cho phép người dùng nhận thông báo qua email hoặc tin nhắn:

1. Nếu yêu cầu là “**ít nhất một** kênh”, dùng biểu thức nào?
2. Nếu yêu cầu là “**đúng một** kênh”, dùng biểu thức nào?
3. Khi cả email và tin nhắn đều được chọn, hai biểu thức cho kết quả gì?

### Bài 4 — Kéo theo và phản đảo

Cho quy tắc “Nếu người dùng có quyền xóa tài liệu thì người dùng đã xác thực”.

1. Viết thành \(p\rightarrow q\), giải thích p và q.
2. Viết **mệnh đề phản đảo** tương đương.
3. Vì sao không suy ra “Nếu đã xác thực thì được xóa tài liệu”?

### Bài 5 — Kiểm tra tương đương

Hãy kiểm tra bằng bảng chân lý hoặc luật biến đổi:

\[
\neg(p\lor(q\land r))\stackrel{?}{\equiv}\neg p\land(\neg q\lor\neg r).
\]

Công thức hai vế tương đương hay không? Nêu quy tắc sử dụng.

### Bài 6 — Phản ví dụ suy luận

Cho hai tiền đề:

- “Nếu số nguyên n chia hết cho 6 thì n chia hết cho 3.”
- “n chia hết cho 3.”

Có thể kết luận “n chia hết cho 6” không? Hãy tìm một n cụ thể bác bỏ suy luận.

### Bài 7 — Quy tắc phân quyền

Cho \(A=p\land(q\lor r)\land\neg s\), với:

- p: đã xác thực;
- q: là chủ tài liệu;
- r: là quản trị viên;
- s: đang bị đình chỉ.

1. Tính A khi \(p=T,q=F,r=T,s=T\).
2. Tính A khi \(p=T,q=F,r=T,s=F\).
3. Viết biểu thức từ chối quyền \(\neg A\) bằng NOT, AND, OR.

### Bài 8 — SQL và NULL

Một dòng dữ liệu có trường **verified = NULL**. Điều kiện SQL **verified = TRUE** cho TRUE, FALSE hay UNKNOWN? Dòng đó có được chọn bởi một **WHERE verified = TRUE** không? Nếu cần tìm các dòng có thông tin xác thực chưa được cung cấp, dùng cách kiểm tra nào?

### Bài 9 — Độ phức tạp

Có 15 biến Boolean độc lập.

1. Bảng chân lý đầy đủ có bao nhiêu hàng?
2. Nếu mỗi hàng cần đánh giá 50 phép toán logic, chi phí duyệt thô theo n và m là gì?
3. Vì sao bảng chân lý đầy đủ không phải lựa chọn tốt khi số biến rất lớn?

### Bài 10 — Bài toán thiết kế

Một dịch vụ cho phép tải báo cáo khi:

- Người dùng đã đăng nhập.
- Người dùng là chủ báo cáo **hoặc** quản trị viên.
- Báo cáo không bị khóa.
- Dịch vụ cung cấp báo cáo đang hoạt động.

Hãy viết công thức logic với các biến Boolean cần thiết và đề xuất **ba tình huống kiểm thử** quan trọng. Nếu việc xác thực của người dùng **chưa rõ** do một dịch vụ từ xa bị timeout, liệu logic hai giá trị đã đủ để giải thích hoàn chỉnh hành vi hệ thống chưa?

## 22. Gợi ý lời giải

**Bài 1:** Câu (1), (5), (6) là mệnh đề (với đối tượng và thời điểm đã xác định ở câu 6); (2) là câu hỏi, (3) là mệnh lệnh, (4) là câu mở. Với (4), chỉ định n = 9 sẽ tạo mệnh đề đúng, n = 10 sẽ tạo mệnh đề sai; cũng có thể thêm lượng từ và miền xét.

**Bài 2:** (1) F; (2) F; (3) T; (4) F; (5) T; (6) T; (7) T; (8) F. Ở câu (5), tiền đề q sai nên \(q\rightarrow p\) đúng.

**Bài 3:** (1) \(e\lor s\). (2) \(e\oplus s\). (3) Khi cả hai cùng đúng, OR cho T còn XOR cho F.

**Bài 4:** Đặt p là “được xóa”, q là “đã xác thực”, suy ra \(p\rightarrow q\). Phản đảo là \(\neg q\rightarrow\neg p\): “Nếu chưa xác thực thì không được xóa”. Chiều \(q\rightarrow p\) không suy ra vì xác thực có thể chưa đủ để cấp quyền.

**Bài 5:** Hai biểu thức **tương đương**. Dùng De Morgan:

\[
\neg(p\lor(q\land r))
\equiv\neg p\land\neg(q\land r)
\equiv\neg p\land(\neg q\lor\neg r).
\]

**Bài 6:** Không. Chọn **n = 9**: chia hết cho 3 nhưng không chia hết cho 6. Đây là lỗi **khẳng định hệ quả**.

**Bài 7:** (1) F vì s đúng khiến \(\neg s=F\). (2) T. (3) \(\neg A\equiv\neg p\lor(\neg q\land\neg r)\lor s\).

**Bài 8:** Kết quả là **UNKNOWN** và dòng không được giữ bởi WHERE vì WHERE chỉ chọn TRUE. Dùng **verified IS NULL** để tìm giá trị NULL.

**Bài 9:** (1) \(2^{15}=32.768\) hàng. (2) Xấp xỉ **O(m × 2^n)** nếu dùng m phép đánh giá cho từng phép gán. (3) Số hàng tăng theo hàm mũ, tốn thời gian và bộ nhớ nếu lưu mọi hàng; có thể dùng biến đổi hoặc bộ giải SAT cho bài toán thích hợp.

**Bài 10:** Đặt p = đã đăng nhập, q = chủ báo cáo, r = quản trị viên, s = báo cáo bị khóa, t = dịch vụ đang hoạt động:

\[
A=p\land(q\lor r)\land\neg s\land t.
\]

Có thể kiểm tra: (i) đã đăng nhập, chủ, không khóa, dịch vụ hoạt động → cho phép; (ii) đã đăng nhập, quản trị viên nhưng báo cáo bị khóa → từ chối; (iii) chưa đăng nhập dù là chủ → từ chối. Ta sử dụng **năm biến** vì có năm điều kiện cần phân biệt. Nếu trạng thái xác thực chưa biết vì timeout thì mô hình chỉ True/False chưa mô tả được **nguyên nhân chưa biết**; cần hợp đồng xử lý lỗi, trạng thái chờ hoặc quy tắc từ chối an toàn theo đặc tả.

## 23. Kết luận

**Mệnh đề** là đơn vị phát biểu có giá trị chân lý xác định theo một cách diễn giải; **bảng chân lý** giúp kiểm tra mọi cách kết hợp đúng/sai; **phép toán logic** cho phép diễn đạt các quy tắc phức tạp bằng công thức gọn, chính xác. Khi dùng kéo theo, phải phân biệt điều kiện **cần** và **đủ**; khi biến đổi công thức, dùng luật tương đương và kiểm tra phản ví dụ để tránh đảo chiều hoặc sai dấu ngoặc.

Trong khoa học máy tính, logic hiện diện từ **mạch số và phép tính bit**, đến **câu lệnh điều kiện, thuật toán, phân quyền, truy vấn cơ sở dữ liệu, kiểm chứng yêu cầu và suy luận về hệ thống**. Việc viết đúng công thức là nền tảng; muốn chương trình vận hành đúng ngoài thực tế còn phải xác định dữ liệu, thời điểm, trạng thái chưa biết, tác dụng phụ, tính đồng thời và độ phức tạp của phép kiểm tra.

Người lập trình có tư duy logic tốt không chỉ hỏi “chương trình chạy được không?”, mà còn hỏi **“công thức đang biểu đạt chính xác quy tắc nào, nó đúng trong những trường hợp nào, và có phản ví dụ nào làm lộ ra cách hiểu sai?”**

