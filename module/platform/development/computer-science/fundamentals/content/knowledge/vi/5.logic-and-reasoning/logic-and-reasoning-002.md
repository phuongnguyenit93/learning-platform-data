# Bảng chân trị và kiểm tra tương đương logic

> **Chương:** Logic và suy luận  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình hoạt động trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một lập trình viên muốn viết lại điều kiện:

~~~text
not (is_admin and is_active)
~~~

thành:

~~~text
(not is_admin) or (not is_active)
~~~

Hai biểu thức này có luôn đưa ra cùng kết quả không? Muốn trả lời chính xác, ta cần xác định ý nghĩa các phép toán, xét mọi tổ hợp giá trị đầu vào và so sánh kết quả. **Bảng chân trị** là công cụ có hệ thống để làm việc đó. Nó giúp giải thích vì sao một phép biến đổi đúng, tìm phản ví dụ khi sai và củng cố cách suy luận trước khi viết hoặc tối ưu mã.

Sau bài này, bạn có thể:

1. Phân biệt mệnh đề, biến mệnh đề và giá trị chân trị.
2. Lập bảng chân trị cho phủ định, hội, tuyển, hoặc loại trừ, kéo theo và tương đương hai chiều.
3. Tính bảng chân trị của biểu thức nhiều toán tử theo từng cột trung gian.
4. Chứng minh hai biểu thức **tương đương logic** hoặc bác bỏ bằng một phép gán phản ví dụ.
5. Nhận diện hằng đúng, mâu thuẫn và biểu thức thỏa được.
6. Vận dụng các luật logic để biến đổi điều kiện và biết khi nào mô hình Boolean chưa đủ cho mã thực tế.

## 1. Mệnh đề và giá trị chân trị

Trong **logic mệnh đề**, một *mệnh đề* là phát biểu có thể xác định là **đúng** hoặc **sai** trong một cách diễn giải cụ thể. Ta ký hiệu:

- **T** (*true*): đúng.
- **F** (*false*): sai.
- **P, Q, R**: các biến mệnh đề, đại diện cho những phát biểu chưa biết giá trị.

Ví dụ với một phiên truy cập:

| Ký hiệu | Phát biểu | Giá trị ở một phiên cụ thể |
|---|---|---|
| \(P\) | Người dùng đã xác thực | T hoặc F |
| \(Q\) | Người dùng còn quyền truy cập | T hoặc F |
| \(R\) | Tài nguyên đang khả dụng | T hoặc F |

Khi viết \(P\land Q\), ta đang đặt câu hỏi: “Người dùng đã xác thực **và** còn quyền truy cập hay không?”. Muốn tính kết quả, phải biết giá trị của cả \(P\) và \(Q\).

Các câu hỏi như “Bạn đã đăng nhập chưa?” hoặc mệnh lệnh như “Hãy đăng nhập!” không tự thân là mệnh đề theo cách hiểu đơn giản này. Một biểu thức chứa biến chưa được gán, chẳng hạn “\(x>5\)”, chỉ có giá trị xác định khi biết \(x\) hoặc khi có quy tắc lượng hóa trong hệ logic phù hợp.

### 1.1. Phân biệt ký hiệu với ý nghĩa

Các biến \(P, Q\) là ký hiệu trừu tượng: bảng chân trị không cần biết chúng nói về đăng nhập, số học hay một cảm biến. Nếu mọi biến đầu vào nhận giá trị Boolean, cách tính bảng giống nhau.

Tuy nhiên, **mô hình đầu vào** phải chính xác. Nếu một trường dữ liệu có thể mang giá trị “chưa biết”, hoặc phép kiểm tra có thể phát sinh ngoại lệ, ta chưa thể xem nó là biến chỉ nhận T/F nếu không quy định cách xử lý. Phần cuối bài sẽ quay lại giới hạn này.

## 2. Các phép toán logic cơ bản

### 2.1. Phủ định: NOT (\(\neg P\))

Phủ định đảo giá trị chân trị:

| \(P\) | \(\neg P\) |
|:---:|:---:|
| T | F |
| F | T |

Nếu \(P\) là “đã đăng nhập”, \(\neg P\) là “chưa đăng nhập”. Phủ định chỉ tác động đến **mệnh đề mà nó bao phủ**: \(\neg(P\land Q)\) không phải cách viết khác của \((\neg P)\land Q\).

### 2.2. Hội: AND (\(P\land Q\))

\(P\land Q\) đúng **chỉ khi cả hai mệnh đề đều đúng**. Đây là điều kiện thường gặp khi một thao tác yêu cầu đồng thời nhiều quyền hoặc nhiều ràng buộc.

### 2.3. Tuyển bao hàm: OR (\(P\lor Q\))

\(P\lor Q\) đúng nếu **ít nhất một** mệnh đề đúng; bao gồm trường hợp **cả hai cùng đúng**. Trong logic mệnh đề, OR mặc định là **OR bao hàm** (*inclusive OR*), trừ khi được quy định khác.

### 2.4. Hoặc loại trừ: XOR (\(P\oplus Q\))

\(P\oplus Q\) đúng khi **chính xác một** trong hai mệnh đề đúng. Nó khác OR bao hàm ở hàng \(P=T, Q=T\): OR đúng nhưng XOR sai.

### 2.5. Kéo theo: \(P\to Q\)

Đọc là “nếu \(P\) thì \(Q\)”. Theo **kéo theo vật chất** (*material implication*) trong logic mệnh đề cổ điển, \(P\to Q\) **chỉ sai khi \(P\) đúng nhưng \(Q\) sai**. Khi \(P\) sai, mệnh đề kéo theo được coi là đúng theo định nghĩa.

Ví dụ: “Nếu một số chia hết cho 4, thì nó là số chẵn”. Với số 3, tiền đề “chia hết cho 4” sai; không có phản ví dụ cho phát biểu này. Điều đó **không khẳng định** số 3 chẵn. Kéo theo logic khác với quan hệ nguyên nhân – kết quả trong ngôn ngữ tự nhiên.

### 2.6. Tương đương hai chiều: \(P\leftrightarrow Q\)

\(P\leftrightarrow Q\) đúng khi **hai vế có cùng giá trị chân trị**: cùng T hoặc cùng F. Nó có nghĩa “\(P\) khi và chỉ khi \(Q\)”, tương đương với \((P\to Q)\land(Q\to P)\).

### 2.7. Bảng chân trị tổng hợp cho hai biến

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) | \(P\oplus Q\) | \(P\to Q\) | \(P\leftrightarrow Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | F | T | T | F | T | T |
| T | F | F | F | T | T | **F** | F |
| F | T | T | F | T | T | T | F |
| F | F | T | F | F | F | T | T |

Điểm cần nhớ: **chỉ một hàng khiến \(P\to Q\) sai**, đó là \(P=T, Q=F\). Tương tự, OR và XOR chỉ khác khi cả hai cùng đúng. Việc đọc chính xác bảng quan trọng hơn học thuộc lời diễn giải mơ hồ.

## 3. Thứ tự ưu tiên và dấu ngoặc

Một biểu thức dài cần được nhóm rõ ràng trước khi lập bảng. Trong ký pháp logic thường gặp, thứ tự từ ưu tiên cao đến thấp là:

1. Dấu ngoặc \((\cdots)\).
2. Phủ định \(\neg\).
3. Hội \(\land\).
4. Tuyển \(\lor\) (và XOR nếu có, tùy quy ước).
5. Kéo theo \(\to\).
6. Tương đương hai chiều \(\leftrightarrow\).

**Thứ tự ưu tiên không hoàn toàn giống nhau giữa mọi sách, ngôn ngữ hoặc công cụ.** Đặc biệt với XOR và các toán tử có độ ưu tiên gần nhau, hãy dùng dấu ngoặc để tránh phải đoán.

Hai biểu thức sau **khác nhau**:

\[
(\neg P)\land Q
\qquad\text{và}\qquad
\neg(P\land Q).
\]

Lấy \(P=F, Q=F\):

- \((\neg P)\land Q=T\land F=F\).
- \(\neg(P\land Q)=\neg F=T\).

Chỉ một phép gán đã cho hai kết quả khác nhau. Vì thế, ký hiệu logic cần thể hiện rõ **phạm vi của phủ định**.

## 4. Lập bảng chân trị từng bước

Giả sử cần tính:

\[
F(P,Q)=(P\lor Q)\land\neg P.
\]

**Bước 1 — Xác định biến.** Có hai biến độc lập là \(P, Q\), mỗi biến có hai giá trị nên có \(2^2=4\) phép gán.

**Bước 2 — Liệt kê mọi phép gán.** Dùng thứ tự TT, TF, FT, FF hoặc bất kỳ thứ tự nào **đầy đủ, không trùng**.

**Bước 3 — Tạo cột trung gian.** Tính \(\neg P\) và \(P\lor Q\) trước, rồi mới tính hội của chúng.

| \(P\) | \(Q\) | \(\neg P\) | \(P\lor Q\) | \((P\lor Q)\land\neg P\) |
|:---:|:---:|:---:|:---:|:---:|
| T | T | F | T | F |
| T | F | F | T | F |
| F | T | T | T | **T** |
| F | F | T | F | F |

Kết quả đúng **chỉ khi \(P\) sai và \(Q\) đúng**. Từ đó, ta có thể nghi ngờ \(F(P,Q)\) tương đương biểu thức ngắn hơn:

\[
G(P,Q)=\neg P\land Q.
\]

Kiểm tra cột kết quả của \(G\):

| \(P\) | \(Q\) | \(F=(P\lor Q)\land\neg P\) | \(G=\neg P\land Q\) | Bằng nhau? |
|:---:|:---:|:---:|:---:|:---:|
| T | T | F | F | Có |
| T | F | F | F | Có |
| F | T | T | T | Có |
| F | F | F | F | Có |

Do **mọi hàng đều có cùng giá trị**, hai biểu thức tương đương logic:

\[
(P\lor Q)\land\neg P\ \equiv\ \neg P\land Q.
\]

Ở đây ký hiệu \(\equiv\) nói về **quan hệ giữa hai biểu thức**: chúng cho cùng kết quả dưới mọi phép gán. Khác với \(\leftrightarrow\), vốn là **một phép toán** tạo ra biểu thức Boolean, dù hai khái niệm có liên hệ chặt chẽ.

## 5. Tương đương logic là gì?

Hai biểu thức Boolean \(F\) và \(G\) được gọi là **tương đương logic**, ký hiệu \(F\equiv G\), nếu:

\[
\forall\,v,\quad F(v)=G(v),
\]

trong đó \(v\) chạy qua **mọi phép gán T/F cho các biến xuất hiện trong hai biểu thức**.

Có hai cách diễn đạt tương đương:

- Hai cột kết quả trong bảng chân trị **giống nhau trên tất cả các hàng**.
- Biểu thức \(F\leftrightarrow G\) là **hằng đúng** (*tautology*), tức luôn T.

Điều quan trọng là phải xét **hợp các biến xuất hiện** trong hai vế. Ví dụ \(P\) và \(P\land(Q\lor\neg Q)\) được so sánh trên cả \(P,Q\). Dù vế trái không chứa \(Q\), kết quả của nó vẫn được tính ở mỗi phép gán và bằng vế phải ở mọi hàng.

### 5.1. Quy trình chứng minh bằng bảng chân trị

1. Ghi hai biểu thức có dấu ngoặc rõ ràng.
2. Liệt kê toàn bộ biến xuất hiện ở **một trong hai** biểu thức.
3. Tạo đủ \(2^n\) hàng cho \(n\) biến.
4. Tính các cột trung gian rồi cột kết quả cuối của từng biểu thức.
5. So sánh **từng hàng**, không chỉ một vài ví dụ thuận lợi.
6. Nếu tất cả bằng nhau: kết luận **tương đương logic** trong logic Boolean đã quy định. Nếu có hàng khác nhau: đưa ra **phép gán phản ví dụ** và kết luận không tương đương.

Một vài hàng giống nhau **chưa phải chứng minh**. Ngược lại, chỉ cần **một hàng khác nhau** đã đủ bác bỏ mệnh đề “tương đương trên mọi phép gán”.

## 6. Ví dụ chứng minh: luật De Morgan

Hai biểu thức sau tương đương:

\[
\neg(P\land Q)\ \equiv\ \neg P\lor\neg Q.
\]

Đọc bằng lời: “Không phải cả hai đều đúng” tương đương “Ít nhất một trong hai không đúng”.

| \(P\) | \(Q\) | \(P\land Q\) | \(\neg(P\land Q)\) | \(\neg P\) | \(\neg Q\) | \(\neg P\lor\neg Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | T | **F** | F | F | **F** |
| T | F | F | **T** | F | T | **T** |
| F | T | F | **T** | T | F | **T** |
| F | F | F | **T** | T | T | **T** |

Hai cột in đậm giống nhau ở cả bốn hàng. Đây là một chứng minh hoàn chỉnh bằng bảng chân trị cho hai biến.

Luật De Morgan còn có dạng đối ngẫu:

\[
\neg(P\lor Q)\ \equiv\ \neg P\land\neg Q.
\]

Đọc: “Cả hai đều không đúng” tương đương “Không có cái nào đúng”. Không nên viết sai thành \(\neg(P\lor Q)\equiv\neg P\lor\neg Q\): chỉ cần \(P=T,Q=F\) là phát hiện khác biệt.

### 6.1. Áp dụng vào điều kiện chương trình

Nếu \(P=\text{is_admin}\) và \(Q=\text{is_active}\), ta có:

~~~python
def denied_a(is_admin: bool, is_active: bool) -> bool:
    return not (is_admin and is_active)


def denied_b(is_admin: bool, is_active: bool) -> bool:
    return (not is_admin) or (not is_active)
~~~

Với **hai đầu vào Boolean thuần** và không có tác dụng phụ trong việc tính toán các biến, hai hàm trên trả cùng kết quả ở mọi tổ hợp. Nhưng “không phải vừa là quản trị viên vừa đang hoạt động” **không nhất thiết là quy tắc nghiệp vụ đúng** để từ chối quyền: điều đó phải được đặc tả riêng.

## 7. Ví dụ bác bỏ: hai chiều kéo theo không giống nhau

Xét:

\[
F=P\to Q,\qquad G=Q\to P.
\]

Một người có thể suy luận nhầm: “Nếu có quyền quản trị thì được xem báo cáo” đồng nghĩa “Nếu xem được báo cáo thì có quyền quản trị”. Hai câu khác nhau vì người không có quyền quản trị cũng có thể được xem báo cáo theo quy tắc khác.

| \(P\) | \(Q\) | \(P\to Q\) | \(Q\to P\) |
|:---:|:---:|:---:|:---:|
| T | T | T | T |
| T | F | **F** | **T** |
| F | T | **T** | **F** |
| F | F | T | T |

Ngay ở hàng \(P=T,Q=F\), hai kết quả đã khác. **Chứng cứ bác bỏ** là phép gán cụ thể ấy; không cần kiểm tra thêm để kết luận hai biểu thức **không tương đương**.

### 7.1. Đảo, phản đảo và phản chứng

Từ \(P\to Q\):

| Tên | Biểu thức | Có tương đương với \(P\to Q\)? |
|---|---|---|
| Mệnh đề gốc | \(P\to Q\) | Chính nó |
| Mệnh đề đảo (*converse*) | \(Q\to P\) | **Không**, nói chung |
| Mệnh đề phản (*inverse*) | \(\neg P\to\neg Q\) | **Không**, nói chung |
| Mệnh đề phản đảo (*contrapositive*) | \(\neg Q\to\neg P\) | **Có** |

Ta có thể kiểm tra quy tắc phản đảo bằng công thức:

\[
P\to Q\ \equiv\ \neg P\lor Q
\ \equiv\ \neg Q\to\neg P.
\]

Lưu ý các tên gọi trong tài liệu tiếng Việt có thể được dịch khác nhau; hãy nhìn **công thức** để xác định chính xác phép biến đổi. Không được thay “nếu P thì Q” thành “nếu Q thì P” chỉ vì nghe có vẻ thuận tai.

## 8. Bảng chân trị với ba biến

Ba biến độc lập \(P,Q,R\) tạo \(2^3=8\) phép gán. Xét hai biểu thức:

\[
F=(P\lor Q)\to R,
\qquad
G=(P\to R)\land(Q\to R).
\]

Ta muốn kiểm tra phát biểu: “Nếu P hoặc Q thì R” tương đương “Nếu P thì R, đồng thời nếu Q thì R”.

| \(P\) | \(Q\) | \(R\) | \(P\lor Q\) | \(F=(P\lor Q)\to R\) | \(P\to R\) | \(Q\to R\) | \(G=(P\to R)\land(Q\to R)\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | T | T | **T** | T | T | **T** |
| T | T | F | T | **F** | F | F | **F** |
| T | F | T | T | **T** | T | T | **T** |
| T | F | F | T | **F** | F | T | **F** |
| F | T | T | T | **T** | T | T | **T** |
| F | T | F | T | **F** | T | F | **F** |
| F | F | T | F | **T** | T | T | **T** |
| F | F | F | F | **T** | T | T | **T** |

Hai cột cuối của \(F\) và \(G\) bằng nhau trên cả tám hàng, vì vậy:

\[
(P\lor Q)\to R\ \equiv\ (P\to R)\land(Q\to R).
\]

Điều dễ nhầm là hàng **F, F, F**: tiền đề \(P\lor Q\) sai, nên cả hai kéo theo trong \(G\) và kéo theo trong \(F\) đều đúng, dù \(R\) sai.

### 8.1. Kiểm tra số hàng

Với \(n\) biến Boolean độc lập, bảng chân trị có:

\[
2^n\ \text{hàng}.
\]

| Số biến | Số hàng |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1.024 |
| 20 | 1.048.576 |

Khi số biến tăng, bảng sẽ rất lớn. Với 2–4 biến, làm bằng tay rất hữu ích để học; với nhiều biến, ta thường sử dụng chương trình hoặc các kỹ thuật suy luận, rút gọn và giải bài toán thỏa được để hỗ trợ.

## 9. Các luật tương đương logic thường dùng

Có thể dùng bảng chân trị để xác nhận các luật dưới đây. Sau khi đã hiểu, ta dùng chúng như **quy tắc biến đổi** để rút gọn biểu thức mà không phải lập lại toàn bộ bảng mỗi lần.

| Tên luật | Dạng tương đương |
|---|---|
| Đồng nhất | \(P\land T\equiv P\); \(P\lor F\equiv P\) |
| Chi phối | \(P\lor T\equiv T\); \(P\land F\equiv F\) |
| Lũy đẳng | \(P\land P\equiv P\); \(P\lor P\equiv P\) |
| Phủ định kép | \(\neg\neg P\equiv P\) |
| Bù | \(P\lor\neg P\equiv T\); \(P\land\neg P\equiv F\) |
| Giao hoán | \(P\land Q\equiv Q\land P\); \(P\lor Q\equiv Q\lor P\) |
| Kết hợp | \((P\land Q)\land R\equiv P\land(Q\land R)\); tương tự với \(\lor\) |
| Phân phối | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| Phân phối đối ngẫu | \(P\lor(Q\land R)\equiv(P\lor Q)\land(P\lor R)\) |
| Hấp thụ | \(P\lor(P\land Q)\equiv P\); \(P\land(P\lor Q)\equiv P\) |
| De Morgan | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| De Morgan đối ngẫu | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Khử kéo theo | \(P\to Q\equiv\neg P\lor Q\) |
| Khử tương đương hai chiều | \(P\leftrightarrow Q\equiv(P\to Q)\land(Q\to P)\) |
| XOR | \(P\oplus Q\equiv(P\land\neg Q)\lor(\neg P\land Q)\) |

Trong bảng, \(T\) và \(F\) ở vế phải là **hằng Boolean**, không phải các biến chưa biết. Một số luật có thể biến đổi theo hai chiều; chọn chiều nào tùy mục đích rút gọn hoặc chuẩn hóa.

### 9.1. Ví dụ rút gọn bằng luật phân phối và bù

Xét:

\[
H=(P\land Q)\lor(P\land\neg Q).
\]

Đặt \(P\) làm nhân tử chung:

\[
\begin{aligned}
H
&\equiv P\land(Q\lor\neg Q)
&&\text{(luật phân phối)}\\
&\equiv P\land T
&&\text{(luật bù)}\\
&\equiv P
&&\text{(luật đồng nhất).}
\end{aligned}
\]

Điều này có nghĩa \(H\) **không phụ thuộc vào Q** về mặt kết quả Boolean, dù \(Q\) có xuất hiện trong cách viết ban đầu.

### 9.2. Ví dụ rút gọn bằng luật hấp thụ

\[
P\lor(P\land Q)\equiv P.
\]

Giải thích bằng hai trường hợp:

- Nếu \(P=T\), cả hai vế đều đúng, bất kể \(Q\).
- Nếu \(P=F\), \(P\land Q=F\), nên cả hai vế đều sai.

Hai trường hợp này đã bao phủ toàn bộ khả năng của \(P\) trong logic Boolean cổ điển. Ta có thể kiểm tra lại bằng bảng 4 hàng nếu muốn.

## 10. Hằng đúng, mâu thuẫn và tính thỏa được

Một biểu thức có thể được phân loại theo tập hợp các hàng trong bảng chân trị:

| Loại | Điều kiện | Ví dụ |
|---|---|---|
| **Hằng đúng** (*tautology*) | Đúng ở **mọi** phép gán | \(P\lor\neg P\) |
| **Mâu thuẫn** (*contradiction*) | Sai ở **mọi** phép gán | \(P\land\neg P\) |
| **Thỏa được** (*satisfiable*) | Đúng ở **ít nhất một** phép gán | \(P\land Q\) |
| **Ngẫu nhiên đúng/sai** (*contingency*) | Có hàng đúng và hàng sai | \(P\to Q\) |

Một hằng đúng cũng là biểu thức **thỏa được**. Một mâu thuẫn **không thỏa được**. Một contingency cũng thỏa được, nhưng không phải hằng đúng.

| \(P\) | \(\neg P\) | \(P\lor\neg P\) | \(P\land\neg P\) |
|:---:|:---:|:---:|:---:|
| T | F | **T** | **F** |
| F | T | **T** | **F** |

Liên hệ quan trọng với tương đương:

\[
F\equiv G
\quad\Longleftrightarrow\quad
(F\leftrightarrow G)\text{ là hằng đúng}.
\]

Hoặc, tương đương hơn:

\[
F\equiv G
\quad\Longleftrightarrow\quad
(F\oplus G)\text{ là mâu thuẫn}.
\]

Biểu thức XOR \(F\oplus G\) đúng đúng tại các hàng mà \(F\) và \(G\) **khác nhau**. Nếu không tồn tại hàng nào như vậy, hai biểu thức tương đương. Đây là cơ sở cho nhiều công cụ kiểm tra tương đương và tìm phản ví dụ bằng bộ giải thỏa được.

## 11. Chứng minh bằng bảng hay bằng biến đổi đại số?

Hai phương pháp phục vụ các mục đích hơi khác nhau:

| Phương pháp | Cách làm | Ưu điểm | Giới hạn |
|---|---|---|---|
| Bảng chân trị | Liệt kê mọi phép gán T/F và so cột | Trực quan, cơ học, cho phản ví dụ cụ thể | \(2^n\) hàng tăng nhanh |
| Biến đổi bằng luật | Thay từng phần bằng biểu thức tương đương đã biết | Ngắn gọn; giải thích cấu trúc | Dễ áp dụng nhầm luật nếu bỏ dấu ngoặc |
| Kiểm tra bằng chương trình | Sinh các phép gán, tính hai hàm, so sánh | Nhanh, tránh lỗi ghi bảng bằng tay | Phụ thuộc độ đúng của bộ đánh giá và vẫn tăng mũ |
| Kiểm tra thỏa được (*SAT*) | Tìm phép gán khiến \(F\oplus G=T\) | Có thể xử lý nhiều bài toán thực tế lớn hơn bảng thủ công | Không phải lúc nào cũng rẻ; cần mã hóa đúng bài toán |

Đối với bài nhập môn, nên **làm bảng cho những biểu thức nhỏ** và thử **biến đổi từng bước** để luyện cả hai dạng hiểu biết. Khi tuyên bố “tương đương”, phải nêu rõ căn cứ: toàn bộ bảng, chuỗi biến đổi hợp lệ hoặc phương pháp kiểm chứng khác.

### 11.1. Một phản ví dụ tốt phải chứa phép gán rõ ràng

Nếu nói “\(P\to Q\) khác \(Q\to P\)” mà không chỉ ra hàng cụ thể, người đọc khó kiểm tra. Cách phản bác chặt chẽ:

> Chọn \(P=T, Q=F\). Khi đó \(P\to Q=F\), còn \(Q\to P=T\); do hai kết quả khác nhau trong một phép gán, hai biểu thức không tương đương.

Một phản ví dụ đủ để bác bỏ **khẳng định phổ quát**, nhưng không đủ để chứng minh một luật khác luôn đúng.

## 12. Tự động tạo bảng chân trị với Python

Ví dụ Python 3 dưới đây dùng \`itertools.product\` để sinh mọi tổ hợp Boolean cho hai biến. Hàm \`bool\` trong Python có hai giá trị \`True\` và \`False\`; mã chỉ dùng toán tử trên các giá trị Boolean.

~~~python
from itertools import product


def de_morgan_left(p: bool, q: bool) -> bool:
    return not (p and q)


def de_morgan_right(p: bool, q: bool) -> bool:
    return (not p) or (not q)


def check_equivalence(left, right):
    """Trả về (True, None) nếu bằng nhau trên mọi p,q;
    ngược lại trả (False, (p,q)) làm phản ví dụ.
    """
    for p, q in product((False, True), repeat=2):
        if left(p, q) != right(p, q):
            return False, (p, q)
    return True, None


print(check_equivalence(de_morgan_left, de_morgan_right))
# (True, None)
~~~

Để tìm phản ví dụ cho hai chiều kéo theo, định nghĩa \(P\to Q\) thành \(\neg P\lor Q\):

~~~python
def implies(p: bool, q: bool) -> bool:
    return (not p) or q


same, counterexample = check_equivalence(
    lambda p, q: implies(p, q),
    lambda p, q: implies(q, p),
)

print(same, counterexample)
# False (False, True)
~~~

Vì mã sinh phép gán theo thứ tự \`False\` trước rồi \`True\`, phản ví dụ đầu tiên nó tìm thấy là \(P=F,Q=T\). Bất kỳ hàng khác biệt nào đều hợp lệ; chương trình **không nhất thiết** trả về cùng phản ví dụ nếu đổi thứ tự duyệt.

### 12.1. Kiểm tra ba biến

~~~python
from itertools import product


def implies(p: bool, q: bool) -> bool:
    return (not p) or q


def left_expr(p: bool, q: bool, r: bool) -> bool:
    return implies(p or q, r)


def right_expr(p: bool, q: bool, r: bool) -> bool:
    return implies(p, r) and implies(q, r)


for p, q, r in product((False, True), repeat=3):
    lhs = left_expr(p, q, r)
    rhs = right_expr(p, q, r)
    print(p, q, r, lhs, rhs)
    assert lhs == rhs
~~~

Đoạn mã này là **ví dụ minh họa**, giúp tự chạy và đối chiếu với bảng 8 hàng ở mục 8. Nó không thay thế nghĩa của phép kéo theo: hàm \`implies\` đã **định nghĩa phép kéo theo** từ những toán tử cơ bản.

### 12.2. Chi phí của cách liệt kê

Nếu có \(n\) biến, việc duyệt toàn bộ cần \(2^n\) phép gán. Nếu đánh giá mỗi biểu thức tốn \(O(m)\) thao tác đối với biểu thức có kích thước \(m\), phép kiểm tra trực tiếp dùng thời gian \(O(2^n m)\) trong mô hình chi phí đơn giản. Nếu **in ra cả bảng**, bộ nhớ để giữ một bảng đầy đủ cũng tăng theo số hàng; còn nếu so sánh **từng phép gán rồi bỏ đi**, bộ nhớ dùng riêng cho tập kết quả có thể giữ nhỏ.

Nếu tìm thấy một hàng khác biệt, ta có thể **dừng ngay** và trả phản ví dụ. Nhưng để chứng minh hai biểu thức tương đương bằng liệt kê, phải kiểm tra **tất cả các hàng**.

## 13. Ứng dụng trong lập trình và hệ thống thực tế

### 13.1. Điều kiện xác thực và phân quyền

Giả sử hệ thống cho phép người dùng nhận báo cáo khi:

- \(V\): tài khoản đã xác thực.
- \(P\): tài khoản đã thanh toán.
- \(T\): tài khoản đang trong thời gian dùng thử.

Quy tắc nghiệp vụ:

\[
\text{allow}=(V\land P)\lor(V\land T).
\]

Dùng phân phối:

\[
(V\land P)\lor(V\land T)
\equiv V\land(P\lor T).
\]

Mã có thể viết:

~~~python
def can_access(verified: bool, paid: bool, trial: bool) -> bool:
    return verified and (paid or trial)
~~~

Biến đổi làm nổi bật quy tắc: **luôn phải xác thực**, rồi có thể thanh toán **hoặc** đang dùng thử. Nếu một yêu cầu mới thêm ngoại lệ cho quản trị viên, cần bổ sung biểu thức và kiểm tra lại với bảng ba hoặc bốn biến; không tự suy rằng quy tắc cũ bao phủ yêu cầu mới.

### 13.2. Biểu thức đúng về Boolean chưa chắc thay thế được mã có tác dụng phụ

Trong logic Boolean thuần:

\[
P\lor(P\land Q)\equiv P.
\]

Nhưng khi \(P\) và \(Q\) trong mã chương trình là **lời gọi hàm có thể ghi log, thay đổi trạng thái, phát sinh ngoại lệ hoặc thực hiện I/O**, việc thay thế có thể làm thay đổi những điều quan sát được ngoài giá trị Boolean.

~~~python
def should_allow(user):
    # Hai lời gọi có thể tốn chi phí hoặc có tác dụng phụ.
    return has_permission(user) or (
        has_permission(user) and log_attempt(user)
    )
~~~

Về **giá trị chân trị**, biểu thức trông giống luật hấp thụ với \(P=\text{has_permission(user)}\), nhưng trong mã gốc, khi lần gọi đầu trả \`False\`, \`has_permission\` có thể được gọi **lần nữa**. Nếu hàm không thuần, hai lần gọi có thể cho kết quả khác nhau. Hơn nữa, \`log_attempt\` có thể là tác dụng phụ. Do đó, chỉ áp dụng biến đổi logic trực tiếp cho biểu thức **thuần, xác định và cho giá trị Boolean theo đúng hợp đồng**. Với mã có tác dụng phụ, phải kiểm tra thứ tự đánh giá và hành vi quan sát được.

Đối với những giá trị Boolean đã được tính sẵn, biểu thức:

~~~python
allowed = is_verified and (is_paid or is_trial)
~~~

có thể so sánh bằng bảng chân trị theo nghĩa Boolean. Với các lời gọi hàm, ta cần xem thêm **thứ tự thực thi, short-circuit, ngoại lệ và tác động trạng thái**. Trong Python, \`and\` và \`or\` cũng có thể **trả về một trong các toán hạng** thay vì bắt buộc trả về \`True\`/\`False\` nếu toán hạng không phải Boolean.

### 13.3. Bộ lọc dữ liệu và SQL: chú ý giá trị NULL

Logic mệnh đề của bài dùng **hai giá trị T/F**. Trong SQL, nhiều phép so sánh liên quan đến **NULL** cho kết quả **UNKNOWN**, tạo ra một hệ logic ba giá trị trong ngữ cảnh truy vấn.

Ví dụ, một điều kiện tương tự \(P\lor\neg P\) luôn đúng trong logic Boolean hai giá trị. Nhưng với SQL, nếu cột \`score\` là \`NULL\`, biểu thức:

~~~sql
score > 10 OR NOT (score > 10)
~~~

có thể cho kết quả **UNKNOWN**, nên dòng đó không được giữ lại bởi \`WHERE\` chỉ chọn điều kiện **TRUE**. Vì vậy, không thể tự động áp dụng kết luận “luôn đúng nên bộ lọc bỏ được” khi chưa xét cách SQL xử lý NULL. Cần hiểu rõ ngữ nghĩa của kiểu dữ liệu và toán tử trong hệ thống đích.

### 13.4. Mạng, hệ điều hành và bit cờ

Một số hệ thống lưu trạng thái bằng bit cờ. Khi xét hai cờ như \`connected\` và \`authorized\`, logic Boolean cho biết điều kiện như “đang kết nối **và** có quyền” có đúng hay không. Tuy nhiên, dữ liệu có thể cập nhật **đồng thời**, hoặc cờ được lấy ở những thời điểm khác nhau. Bảng chân trị mô tả đúng quan hệ giữa **các giá trị đầu vào tại một thời điểm hoặc ảnh chụp nhất quán**, nhưng tự nó không chứng minh các giá trị đầu vào thực tế đã được đọc nhất quán.

Tương tự với các gói mạng, một quy tắc “chỉ xử lý nếu kiểm tra định dạng thành công và nguồn được phép” có thể viết bằng hội Boolean, nhưng tính bảo mật của toàn hệ thống còn phụ thuộc vào dữ liệu kiểm tra, thời điểm kiểm tra và cách hệ thống thực thi các thao tác tiếp theo.

### 13.5. Thuật toán, cấu trúc dữ liệu và biểu thức điều kiện

Điều kiện trong vòng lặp, truy tìm trong cây, kiểm tra phần tử rỗng và điều kiện dừng thường kết hợp nhiều phép so sánh. Bảng chân trị giúp kiểm tra các phép biến đổi:

\[
\neg(\text{hasItem}\land\text{isValid})
\equiv
\neg\text{hasItem}\lor\neg\text{isValid}.
\]

Nhưng với một vòng lặp, phải chú ý điều kiện có được đánh giá khi chỉ số vượt miền hay không. Ví dụ trong Python:

~~~python
# Với danh sách items và chỉ số i:
safe = (i < len(items)) and (items[i] == target)
~~~

Nếu \`i\` là chỉ số nguyên **không âm** và \`items\` không thay đổi trong lúc kiểm tra, vế phải chỉ được đánh giá khi chỉ số còn nhỏ hơn độ dài. Tuy nhiên, để bảo đảm chỉ số hợp lệ hoàn toàn trong Python, cần kiểm tra **\`0 <= i < len(items)\`** vì chỉ số âm có ý nghĩa riêng. Việc đảo thứ tự hai vế:

~~~python
# Có thể truy cập sai chỉ số trước khi xét điều kiện độ dài.
unsafe = (items[i] == target) and (i < len(items))
~~~

có thể phát sinh \`IndexError\` khi \`i\` vượt giới hạn. Đây là ví dụ cho thấy bảng chân trị của **các giá trị Boolean đã có** không mô hình hóa đầy đủ quá trình đánh giá mã có thể lỗi.

## 14. Những lỗi suy luận thường gặp

| Ngộ nhận | Vì sao sai | Cách sửa |
|---|---|---|
| “OR có nghĩa đúng một vế” | \(\lor\) bao hàm cả trường hợp TT | Dùng XOR \(\oplus\) nếu muốn đúng một vế |
| “Nếu P thì Q” đồng nghĩa “Nếu Q thì P” | Mệnh đề đảo nói điều khác | Tìm phản ví dụ \(P=T,Q=F\) |
| “P sai thì P→Q sai” | Kéo theo chỉ sai khi P đúng, Q sai | Tra hàng của phép kéo theo |
| “Không (P và Q)” bằng “không P và không Q” | Luật De Morgan đổi AND thành OR | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| “Hai biểu thức cho cùng 3 ví dụ thì tương đương” | Chưa xét đủ các phép gán | Lập đủ bảng hoặc chứng minh bằng luật |
| “Một biểu thức có hàng đúng thì là hằng đúng” | Đó mới chỉ là tính thỏa được | Kiểm tra **mọi** hàng |
| “Viết lại điều kiện không thể đổi hành vi” | Mã có thể có tác dụng phụ, ngoại lệ, dữ liệu không Boolean | Xem ngữ nghĩa ngôn ngữ và thứ tự đánh giá |
| “Biến thêm không cần đưa vào bảng” | Cần xem mọi biến có mặt ở một trong hai biểu thức | Dùng hợp các biến của hai vế |
| “Đủ hàng nhưng đảo cột cũng được” | Các cột phải cùng nói về **một phép gán trên cùng hàng** | Gắn nhãn hàng P,Q,R rõ ràng |

Một mẹo kiểm tra nhanh: khi nghi ngờ hai biểu thức tương đương, thử các ca **toàn T**, **toàn F**, rồi từng biến đổi riêng. Nếu phát hiện hàng khác nhau, bạn có ngay phản ví dụ; nếu chưa phát hiện, vẫn cần kiểm tra toàn bộ hoặc chứng minh tổng quát.

## 15. Bài tập tự luyện

Hãy lập bảng hoặc biến đổi theo luật trước khi xem đáp án. Với mỗi khẳng định tương đương, nêu rõ **vì sao nó đúng với mọi phép gán** hoặc đưa **một hàng phản ví dụ**.

**Bài 1 — Bảng hai biến.** Tính giá trị của \(P\land\neg Q\), \(P\lor\neg Q\), và \(P\to Q\) với bốn phép gán TT, TF, FT, FF.

**Bài 2 — De Morgan.** Kiểm tra:

\[
\neg(P\lor Q)\ \stackrel{?}{\equiv}\ \neg P\land\neg Q.
\]

**Bài 3 — Hấp thụ.** Chứng minh \(P\land(P\lor Q)\equiv P\) bằng bảng hoặc hai trường hợp \(P=T/F\).

**Bài 4 — Đảo chiều kéo theo.** \(P\to Q\) có tương đương \(Q\to P\) không? Nếu không, cho một phản ví dụ.

**Bài 5 — Phản đảo.** Chứng minh \(P\to Q\equiv\neg Q\to\neg P\). Gợi ý: thay kéo theo bằng \(\neg P\lor Q\).

**Bài 6 — Phủ định kéo theo.** Kiểm tra:

\[
\neg(P\to Q)\ \stackrel{?}{\equiv}\ P\land\neg Q.
\]

**Bài 7 — Ba biến.** Kiểm tra tính tương đương:

\[
P\land(Q\lor R)\ \stackrel{?}{\equiv}\
(P\land Q)\lor(P\land R).
\]

**Bài 8 — Đếm số hàng.** Bảng chân trị với 5 biến cần bao nhiêu hàng? Với 12 biến? Vì sao số lượng này ảnh hưởng cách kiểm chứng?

**Bài 9 — Đọc điều kiện mã.** Với ba biến Boolean \`verified\`, \`paid\`, \`trial\`, biểu thức:

~~~python
(verified and paid) or (verified and trial)
~~~

có tương đương:

~~~python
verified and (paid or trial)
~~~

không? Nếu thay biến Boolean bằng những lời gọi API có tác dụng phụ, cần xem xét thêm điều gì?

**Bài 10 — SQL.** Trong SQL, tại sao không thể vội khẳng định \`(x > 10) OR NOT (x > 10)\` luôn chọn mọi hàng? Hãy đưa một tình huống dữ liệu cụ thể.

### Gợi ý đáp án

**Bài 1.** Bảng đối chiếu:

| \(P\) | \(Q\) | \(\neg Q\) | \(P\land\neg Q\) | \(P\lor\neg Q\) | \(P\to Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | F | F | T | T |
| T | F | T | T | T | F |
| F | T | F | F | F | T |
| F | F | T | F | T | T |

**Bài 2.** Có. Nếu \(P,Q\) đều sai, cả hai vế đúng; ở ba phép gán còn lại, cả hai vế sai. Đây là luật De Morgan thứ hai.

**Bài 3.** Có. Nếu \(P=T\), \(P\land(P\lor Q)=T\); nếu \(P=F\), cả biểu thức bằng F. Hai trường hợp bao phủ mọi \(P\).

**Bài 4.** Không. Chọn \(P=T, Q=F\): \(P\to Q=F\), nhưng \(Q\to P=T\).

**Bài 5.** Có:

\[
\neg Q\to\neg P
\equiv \neg(\neg Q)\lor\neg P
\equiv Q\lor\neg P
\equiv\neg P\lor Q
\equiv P\to Q.
\]

**Bài 6.** Có:

\[
\neg(P\to Q)\equiv\neg(\neg P\lor Q)
\equiv\neg\neg P\land\neg Q
\equiv P\land\neg Q.
\]

**Bài 7.** Có, đó là luật phân phối. Có thể lập bảng tám hàng hoặc xét \(P=F\) thì cả hai vế sai; \(P=T\) thì cả hai vế bằng \(Q\lor R\).

**Bài 8.** 5 biến có \(2^5=32\) hàng; 12 biến có \(2^{12}=4096\) hàng. Số hàng tăng theo hàm mũ, khiến bảng thủ công nhanh chóng trở nên kém thực tế.

**Bài 9.** Có, nếu đầu vào đã là Boolean thuần, theo luật phân phối. Với lời gọi API, cần xét tác dụng phụ, thứ tự đánh giá, short-circuit, ngoại lệ, khả năng hai lần gọi cho kết quả khác nhau và yêu cầu nghiệp vụ.

**Bài 10.** Nếu \`x\` là **NULL**, điều kiện \`x > 10\` có thể là **UNKNOWN**; \`NOT UNKNOWN\` cũng UNKNOWN và \`UNKNOWN OR UNKNOWN\` vẫn UNKNOWN. Mệnh đề lọc trong \`WHERE\` không chọn hàng đó.

## 16. Checklist trước khi kết luận hai biểu thức tương đương

- [ ] Tôi đã xác định rõ **mệnh đề và tập biến** của cả hai vế.
- [ ] Tôi dùng đúng ý nghĩa của **NOT, AND, OR, XOR, →, ↔**.
- [ ] Tôi đặt dấu ngoặc để loại bỏ mơ hồ về thứ tự ưu tiên.
- [ ] Tôi có đủ **\(2^n\)** hàng, không trùng hoặc bỏ sót phép gán.
- [ ] Tôi đã tính các cột trung gian và so sánh **hai cột cuối trên cùng phép gán**.
- [ ] Tôi hiểu rằng **một hàng khác nhau là phản ví dụ đủ mạnh**.
- [ ] Nếu kết luận tương đương, tôi đã kiểm tra **mọi hàng** hoặc đưa ra phép biến đổi/chứng minh hợp lệ.
- [ ] Tôi phân biệt hằng đúng, mâu thuẫn, thỏa được và tương đương logic.
- [ ] Khi đưa vào mã, tôi đã xem xét kiểu dữ liệu, thứ tự đánh giá, tác dụng phụ, ngoại lệ và dữ liệu chưa xác định.

**Ý chính:** bảng chân trị biến một khẳng định logic thành kiểm tra có hệ thống trên **mọi tổ hợp giá trị Boolean**. Nó giúp chứng minh tương đương, bác bỏ bằng phản ví dụ và kiểm tra các quy tắc suy luận. Khi vận dụng vào thuật toán, điều kiện chương trình, hệ điều hành, mạng hay cơ sở dữ liệu, hãy giữ rõ ranh giới giữa **tính tương đương của giá trị chân trị** và **toàn bộ hành vi của hệ thống thực tế**.
