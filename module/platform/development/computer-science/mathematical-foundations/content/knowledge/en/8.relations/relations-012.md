# Mô hình hóa sự phụ thuộc, kết nối và quyền truy cập

Các câu “tác vụ này cần tác vụ kia”, “máy này đi tới máy kia” và “người này được đọc tài liệu đó” đều mô tả liên hệ giữa các đối tượng. Tuy nhiên, chúng có miền, hướng và quy tắc suy ra khác nhau.

Logic quan hệ giúp chuyển những câu đó thành một mô hình có thể kiểm tra:

- Đối tượng nào tham gia và giữ vai trò gì?
- Liên hệ được ghi trực tiếp hay suy ra qua nhiều bước?
- Những tính chất nào được yêu cầu?
- Có thể dùng mô hình để trả lời truy vấn nào?

Bài học xây dựng ba mô hình: phụ thuộc tác vụ, kết nối có hướng và quyền truy cập qua vai trò. Mục tiêu là giữ đúng ý nghĩa của từng quan hệ khi ghép chúng vào một hệ thống.

## 1. Bắt đầu từ miền và cách đọc một cặp

Một quan hệ hai ngôi từ $A$ đến $B$ là:

$$
R\subseteq A\times B.
$$

Cặp $(a,b)\in R$ phải được đọc theo một câu đã định nghĩa. Tên quan hệ một mình thường chưa đủ làm rõ hướng.

| Quan hệ | Cách đọc |
|---|---|
| $Requires(x,y)$ | Tác vụ $x$ cần tác vụ $y$ hoàn thành trước |
| $Link(x,y)$ | Có thể chuyển tiếp trực tiếp từ nút $x$ sang nút $y$ trong ngữ cảnh đang xét |
| $UserRole(u,r)$ | Người dùng $u$ được gán vai trò $r$ |
| $RolePermission(r,a,o)$ | Vai trò $r$ có quyền thực hiện hành động $a$ trên đối tượng $o$ |

Quan hệ cuối có ba ngôi. Các vị trí không thể tự đổi chỗ: người dùng, vai trò, hành động và tài nguyên là những miền khác nhau.

Trước khi vẽ đồ thị hoặc viết bảng, nên ghi một câu cụ thể cho một cặp hoặc bộ mẫu. Cách đó giúp phát hiện hướng bị đảo và thành phần ngữ cảnh còn thiếu.

## 2. Mô hình phụ thuộc giữa các tác vụ

Cho tập tác vụ:

$$
T=\{Compile,Test,Package,Deploy\}.
$$

Định nghĩa:

$$
D\subseteq T\times T,
$$

trong đó $D(x,y)$ nghĩa là $x$ phụ thuộc trực tiếp vào $y$.

Giả sử:

$$
\begin{aligned}
D=\{& (Test,Compile),\\
& (Package,Compile),\\
& (Deploy,Test),\\
& (Deploy,Package)\}.
\end{aligned}
$$

Mũi tên trong mô hình này đi từ tác vụ phụ thuộc sang tác vụ tiên quyết:

```text
Deploy -> Test    -> Compile
       -> Package -> Compile
```

### 2.1. Hướng cạnh khác với thứ tự thực hiện

Vì $D(Test,Compile)$, `Compile` phải hoàn thành trước `Test`.

Một thứ tự hợp lệ là:

```text
Compile, Test, Package, Deploy
```

Cũng có thể đổi chỗ `Test` và `Package` vì mô hình không đặt phụ thuộc trực tiếp hay gián tiếp giữa hai tác vụ đó.

Nếu dùng một thuật toán sắp xếp tôpô với quy ước cạnh đi từ tác vụ trước sang tác vụ sau, cần biểu diễn bằng quan hệ đảo của $D$. Quy ước mũi tên phải khớp với quy ước của thuật toán.

### 2.2. Phụ thuộc trực tiếp không cần bắc cầu

Quan hệ $D$ có thể chỉ lưu những yêu cầu trực tiếp. Không bắt buộc thêm $(Deploy,Compile)$ vào dữ liệu gốc.

Nhưng `Deploy` vẫn cần `Compile` qua chuỗi:

$$
Deploy\to Test\to Compile.
$$

Phụ thuộc qua một hoặc nhiều bước được biểu diễn bằng bao đóng bắc cầu:

$$
D^+.
$$

Ta có:

$$
D^+(Deploy,Compile).
$$

Quan hệ trực tiếp và quan hệ suy ra trả lời hai câu hỏi khác nhau, nên có thể được giữ tách biệt trong mô hình dữ liệu.

## 3. Những truy vấn khác nhau trên cùng đồ thị phụ thuộc

### 3.1. Tác vụ này cần những gì?

Các tiên quyết trực tiếp hoặc gián tiếp của tác vụ $x$ là:

$$
Prerequisites(x)=\{y\in T\mid D^+(x,y)\}.
$$

Trong ví dụ:

$$
Prerequisites(Deploy)=\{Test,Package,Compile\}.
$$

### 3.2. Thay đổi một tác vụ có thể ảnh hưởng những gì?

Những tác vụ phụ thuộc vào $y$ là:

$$
Affected(y)=\{x\in T\mid D^+(x,y)\}.
$$

Với `Compile`:

$$
Affected(Compile)=\{Test,Package,Deploy\}.
$$

Hai truy vấn đi theo hai vai trò khác nhau của cùng quan hệ. Nếu đảo nhầm hướng, hệ thống có thể trả các tiên quyết thay vì các đối tượng bị ảnh hưởng.

Từ “có thể ảnh hưởng” ở đây nghĩa là có đường phụ thuộc trong mô hình. Việc thay đổi thực tế có làm một kết quả khác đi hay không còn tùy ý nghĩa cụ thể của tác vụ và dữ liệu.

### 3.3. Khi nào một tác vụ sẵn sàng?

Gọi $Done\subseteq T$ là tập tác vụ đã hoàn thành. Một điều kiện sẵn sàng là:

$$
Ready(x,Done)
\equiv
x\notin Done
\land
\forall y\in T\;(D(x,y)\rightarrow y\in Done).
$$

Tác vụ chưa hoàn thành và mọi tiên quyết trực tiếp đã hoàn thành thì được chọn tiếp.

Nếu quá trình luôn chỉ hoàn thành tác vụ theo quy tắc này từ trạng thái ban đầu hợp lệ, những tiên quyết gián tiếp cũng đã được xử lý qua các bước trước.

## 4. Chu trình và khả năng lập lịch

Nếu mỗi tiên quyết phải hoàn thành nghiêm ngặt trước tác vụ phụ thuộc, chu trình tạo ra yêu cầu không thể thỏa theo thứ tự tuyến tính.

Ví dụ:

$$
D(A,B),\qquad D(B,C),\qquad D(C,A).
$$

Muốn hoàn thành A phải có B; muốn có B phải có C; muốn có C lại phải có A.

Một tiêu chuẩn phát hiện chu trình là:

$$
\exists x\in T:\quad D^+(x,x).
$$

Dấu cộng yêu cầu ít nhất một bước. Nếu dùng $D^*$, mọi tác vụ đều đạt được chính nó trong 0 bước, nên đường chéo không còn phân biệt chu trình.

### Phản đối xứng một mình chưa đủ

Quan hệ ba cạnh trong ví dụ không có cặp ngược trực tiếp giữa hai tác vụ khác nhau. Nó vẫn có chu trình dài ba.

Do đó không thể thay điều kiện không chu trình bằng điều kiện phản đối xứng của quan hệ phụ thuộc trực tiếp.

Yêu cầu cấm chu trình phụ thuộc vào ý nghĩa mô hình. Với loại phụ thuộc “phải hoàn thành trước” đang xét, chu trình là vi phạm. Những mô hình khác có thể cho phép nhóm đối tượng phụ thuộc lẫn nhau và cần một ngữ nghĩa xử lý riêng.

## 5. Mô hình kết nối giữa các nút

Cho tập nút $N$ và quan hệ:

$$
L\subseteq N\times N.
$$

Định nghĩa $L(x,y)$ là “có thể chuyển tiếp trực tiếp từ $x$ sang $y$ trong ngữ cảnh đã cố định”. Ta giả sử các nút trung gian có thể tiếp tục chuyển tiếp theo chính quy tắc của mô hình.

Ví dụ:

$$
N=\{Laptop,Gateway,Server\},
$$

$$
L=\{(Laptop,Gateway),(Gateway,Server),(Server,Gateway)\}.
$$

Khi đó:

- Laptop nối trực tiếp tới Gateway.
- Laptop đi tới Server qua Gateway.
- Chưa có đường từ Server về Laptop vì không có cạnh từ Gateway về Laptop.

### 5.1. Kết nối trực tiếp và khả năng đi tới

Quan hệ trực tiếp là $L$. Khả năng đi tới qua ít nhất một bước là:

$$
Reachable=L^+.
$$

Vì có $Laptop\to Gateway\to Server$:

$$
Reachable(Laptop,Server)
$$

đúng, dù $L(Laptop,Server)$ sai.

Nếu muốn tính cả việc một nút ở ngay tại chính nó, dùng $L^*$.

### 5.2. Có hướng và hai chiều

Không thể tự suy ra $L(y,x)$ từ $L(x,y)$ nếu mô hình cho phép liên kết một chiều.

Nếu yêu cầu là xét kết nối khi bỏ hướng cạnh, có thể dùng:

$$
L\cup L^{-1}.
$$

Nhưng đó là một quan hệ được diễn giải khác với chuyển tiếp có hướng ban đầu.

Một liên kết vật lý, một đường chuyển tiếp mạng và một phiên giao tiếp ứng dụng cũng không phải cùng một quan hệ. Mô hình cần nói rõ đang xét lớp liên hệ nào.

## 6. Ngữ cảnh của kết nối phải được giữ nhất quán

Một cạnh có thể phụ thuộc vào giao thức, loại lưu lượng hoặc thời điểm. Nếu bỏ những thành phần đó quá sớm, việc ghép các cạnh có thể tạo kết luận không hợp lệ.

Giả sử có hai loại truyền $p_1,p_2$:

$$
L_{p_1}=\{(A,B)\},
$$

$$
L_{p_2}=\{(B,C)\}.
$$

Nếu gộp các cạnh vào một quan hệ duy nhất, ta thấy chuỗi $A\to B\to C$.

Nhưng nếu một lần truyền phải giữ cùng loại $p$ qua mọi bước, không có loại nào trong ví dụ đi được từ A đến C. Cạnh đầu và cạnh sau thuộc hai ngữ cảnh không tương thích.

Về công thức, không thể mặc nhiên thay:

$$
\bigcup_p (L_p)^+
$$

bằng:

$$
\left(\bigcup_p L_p\right)^+.
$$

Vế thứ hai cho phép ghép các cạnh thuộc những giá trị $p$ khác nhau.

Có thể giữ ngữ cảnh bằng quan hệ nhiều ngôi $Link(x,y,p)$, hoặc tính trên từng quan hệ $L_p$ riêng.

Điều tương tự xảy ra với thời gian: các cạnh tồn tại ở những thời điểm khác nhau không tự tạo một đường có sẵn tại cùng một thời điểm. Nếu bài toán cho phép di chuyển theo thời gian, cần định nghĩa rõ các bước thời gian được ghép thế nào.

## 7. Mô hình quyền truy cập qua vai trò

Cho các tập:

- $U$: người dùng.
- $R$: vai trò.
- $A$: hành động.
- $O$: tài nguyên.

Dùng hai quan hệ:

$$
UserRole\subseteq U\times R,
$$

$$
RolePermission\subseteq R\times A\times O.
$$

Quyền được suy ra trực tiếp qua vai trò:

$$
\begin{aligned}
Allow(u,a,o)\leftrightarrow\exists r\in R:\quad
&UserRole(u,r)\\
&\land RolePermission(r,a,o).
\end{aligned}
$$

Một người có quyền nếu có ít nhất một vai trò được gán cung cấp quyền đó.

Có thể xem mỗi cặp $(a,o)$ là một đối tượng quyền trong miền $A\times O$. Khi đó, việc suy ra quyền là ghép quan hệ người dùng–vai trò với quan hệ vai trò–quyền.

Không cần hoặc được phép ghép hai quan hệ chỉ vì chúng đều có dạng cặp. Miền ở vị trí nối phải khớp về vai trò và ý nghĩa.

## 8. Kế thừa vai trò và bao đóng phản xạ bắc cầu

Giả sử có quan hệ:

$$
H\subseteq R\times R,
$$

với cách đọc:

$$
H(r,s):\quad r\text{ kế thừa quyền từ }s.
$$

Ví dụ:

$$
H=\{(Editor,Reader),(Admin,Editor)\}.
$$

Quyền trực tiếp trên tài liệu $d_1$:

| Vai trò | Hành động | Tài nguyên |
|---|---|---|
| Reader | read | $d_1$ |
| Editor | edit | $d_1$ |
| Admin | delete | $d_1$ |

Ta muốn mỗi vai trò có cả quyền trực tiếp của chính nó và quyền từ các vai trò được kế thừa. Vì vậy dùng $H^*$:

$$
\begin{aligned}
EffectiveAllow(u,a,o)
\leftrightarrow\exists r,s\in R:\quad
&UserRole(u,r)\\
&\land H^*(r,s)\\
&\land RolePermission(s,a,o).
\end{aligned}
$$

### 8.1. Vì sao cần đường đi 0 bước?

$H^*(r,r)$ luôn đúng, nên quyền trực tiếp của vai trò $r$ được tính vào kết quả.

Nếu chỉ dùng $H^+$ và vai trò không có chu trình kế thừa về chính nó, các quyền trực tiếp của chính vai trò có thể bị bỏ sót.

### 8.2. Ví dụ người dùng

Giả sử:

$$
UserRole(An,Editor),
$$

$$
UserRole(Bình,Reader),
$$

$$
UserRole(Chi,Admin).
$$

Các hành động hiệu lực trên $d_1$ là:

| Người dùng | Vai trò được gán | Hành động được suy ra |
|---|---|---|
| An | Editor | read, edit |
| Bình | Reader | read |
| Chi | Admin | read, edit, delete |

Quan hệ kế thừa có hướng. Reader không tự nhận quyền edit chỉ vì Editor kế thừa từ Reader.

### 8.3. Chu trình vai trò cần được giải thích

Nếu hai vai trò kế thừa lẫn nhau qua chuỗi, chúng có thể nhận cùng một tập quyền suy ra trong mô hình này.

Nếu đặc tả yêu cầu hệ phân cấp nghiêm ngặt giữa các vai trò khác nhau, cần cấm chu trình của quan hệ kế thừa trực tiếp. Khi đó $H^*$ là một quan hệ thứ tự bộ phận: phản xạ, bắc cầu và phản đối xứng.

Mô hình phải nói rõ có chấp nhận vai trò kế thừa lẫn nhau hay không, thay vì mặc nhiên suy từ tên “phân cấp”.

## 9. Cho phép và từ chối là các thành phần chính sách riêng

Có quyền suy ra từ vai trò chưa nhất thiết là quyết định cuối nếu chính sách còn có điều kiện từ chối.

Giả sử thêm:

$$
Deny\subseteq U\times A\times O.
$$

Chọn quy tắc cho ví dụ:

> Chỉ cho phép khi có quyền hiệu lực và không có điều kiện từ chối trực tiếp tương ứng.

Công thức:

$$
Authorized(u,a,o)
\equiv
EffectiveAllow(u,a,o)\land\neg Deny(u,a,o).
$$

Nếu An có quyền edit $d_1$ qua Editor nhưng đồng thời có:

$$
Deny(An,edit,d_1),
$$

thì quyết định cuối cho hành động đó là không cho phép.

Đây là quy tắc kết hợp được lựa chọn cho mô hình ví dụ. Các chính sách có thể có điều kiện và thứ tự ưu tiên khác; công thức cuối phải phản ánh đúng quy tắc đã được đặc tả.

Trong mô hình này, dữ liệu chính sách được xem là đầy đủ tại thời điểm đánh giá. Sự vắng mặt của quyền cho phép không tự được biến thành một quyền mới qua suy đoán.

### Quyền sử dụng không đồng nghĩa quyền cấp lại

Từ $Authorized(u,read,o)$ không thể tự suy ra $u$ được gán quyền read cho người khác. Quyền sử dụng và quyền quản lý hoặc ủy quyền là những quan hệ khác nhau, cần được mô hình hóa bằng các hành động và điều kiện thích hợp.

## 10. Một truy vấn minh họa quyền hiệu lực

Giả sử có các bảng:

- `user_roles(user_id, role_id)`.
- `role_permissions(role_id, action_code, resource_id)`.
- `role_closure(senior_role, inherited_role)` biểu diễn $H^*$, có cả các cặp vai trò với chính nó.
- `denies(user_id, action_code, resource_id)`.

Với các cột dùng để so sánh có giá trị xác định, truy vấn cho một người dùng có thể là:

```sql
SELECT DISTINCT
       ur.user_id,
       rp.action_code,
       rp.resource_id
FROM user_roles AS ur
JOIN role_closure AS hc
  ON hc.senior_role = ur.role_id
JOIN role_permissions AS rp
  ON rp.role_id = hc.inherited_role
WHERE ur.user_id = :user_id
  AND NOT EXISTS (
      SELECT 1
      FROM denies AS d
      WHERE d.user_id = ur.user_id
        AND d.action_code = rp.action_code
        AND d.resource_id = rp.resource_id
  );
```

`:user_id` biểu diễn một tham số của truy vấn ví dụ.

Các phép nối tương ứng với các biến vai trò được lượng từ tồn tại trong công thức. `DISTINCT` biểu diễn việc một quyền chỉ cần xuất hiện một lần trong tập kết quả, dù có thể được cung cấp qua nhiều vai trò.

Quan hệ `role_closure` phải phản ánh đúng dữ liệu kế thừa ở thời điểm đánh giá. Nếu dữ liệu gốc thay đổi, quan hệ suy ra dùng cho quyết định cũng phải phù hợp với trạng thái chính sách đang xét.

## 11. Kết nối và quyền truy cập trả lời những câu hỏi khác nhau

Một nút có thể đi tới máy chủ lưu tài nguyên nhưng người dùng không có quyền đọc tài nguyên đó. Ngược lại, một người có quyền theo chính sách nhưng dịch vụ đang không sẵn sàng hoặc không có đường kết nối phù hợp.

Có thể mô hình hóa riêng:

$$
NetworkReachable(endpoint,host),
$$

$$
Authorized(user,action,resource),
$$

$$
ServiceReady(resource).
$$

Một đặc tả hệ thống có thể kết hợp chúng thành điều kiện thực hiện thao tác. Việc các điều kiện đó là cần, đủ hay còn phải kết hợp điều kiện khác phải do đặc tả quyết định.

Không nên dùng bằng chứng về một quan hệ để tự kết luận quan hệ khác. Một đường đi trong đồ thị kết nối không phải chứng cứ quyền truy cập; một vai trò có quyền cũng không phải chứng cứ đường truyền đang tồn tại.

Giữ các miền và quan hệ riêng giúp chỉ ra đúng nguyên nhân khi một thao tác chưa thực hiện được.

## 12. Đối chiếu các tính chất cần thiết

| Quan hệ | Những điểm cần kiểm tra |
|---|---|
| Phụ thuộc trực tiếp | Hướng từ phụ thuộc đến tiên quyết; có cấm tự phụ thuộc và chu trình không |
| Phụ thuộc qua nhiều bước | Bao đóng bắc cầu; có tính chính tác vụ hiện tại không |
| Kết nối trực tiếp | Một chiều hay hai chiều; ngữ cảnh chuyển tiếp nào |
| Khả năng đi tới | Có được ghép các cạnh cùng ngữ cảnh; dùng $L^+$ hay $L^*$ |
| Gán vai trò | Đúng miền người dùng và vai trò; một người có thể có những vai trò nào |
| Kế thừa vai trò | Hướng kế thừa; cách xử lý chu trình; bao đóng gồm quyền của chính vai trò |
| Quyết định quyền cuối | Cách kết hợp quyền suy ra, từ chối và các điều kiện chính sách khác |

Không có một bộ tính chất chung phù hợp cho mọi quan hệ. Chẳng hạn, quan hệ kết nối trực tiếp hai chiều có thể đối xứng nhưng không bắc cầu: A nối B và B nối C không tự tạo liên kết trực tiếp A nối C.

Trong khi đó, khả năng đi tới qua chuỗi là bắc cầu theo định nghĩa, khi ngữ cảnh và quy tắc chuyển tiếp được giữ nhất quán.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đảo hướng cạnh phụ thuộc | Trả tác vụ tiên quyết khi cần tìm đối tượng bị ảnh hưởng hoặc ngược lại | Ghi câu đọc chính xác cho một cặp mẫu |
| Coi trực tiếp và gián tiếp là cùng dữ liệu | Khó giải thích nguồn của liên hệ | Giữ quan hệ gốc và định nghĩa bao đóng suy ra |
| Dùng phản đối xứng để kết luận không chu trình | Bỏ sót chu trình dài | Kiểm tra $R^+(x,x)$ hoặc dùng thuật toán phát hiện chu trình phù hợp |
| Tự thêm cạnh ngược cho kết nối có hướng | Suy ra đường truyền không được mô hình cho phép | Chỉ dùng đối xứng khi đúng ý nghĩa bài toán |
| Ghép các cạnh khác giao thức hoặc thời điểm | Tạo đường không hợp lệ trong ngữ cảnh yêu cầu | Giữ các thuộc tính ngữ cảnh trong quan hệ |
| Dùng $H^+$ cho mọi quyền kế thừa mà quên quyền trực tiếp | Có thể bỏ quyền của chính vai trò | Dùng $H^*$ hoặc kết hợp rõ quyền trực tiếp |
| Có quyền qua vai trò rồi bỏ qua quy tắc từ chối | Quyết định cuối khác chính sách đã chọn | Viết công thức kết hợp đầy đủ |
| Đồng nhất quyền dùng với quyền cấp lại | Tự suy ra một loại quyền khác | Mô hình hóa hành động quản lý quyền riêng |
| Dùng kết nối làm bằng chứng được phép truy cập | Nhầm điều kiện mạng với điều kiện chính sách | Đánh giá đúng từng quan hệ rồi kết hợp theo đặc tả |

## 14. Bài tập tự kiểm tra

### Bài 1: Truy vấn tác động thay đổi

Với quy ước $D(x,y)$ nghĩa là $x$ cần $y$, khi `Compile` thay đổi, cần tìm các $x$ thỏa $D^+(Compile,x)$ hay $D^+(x,Compile)$?

**Gợi ý đáp án:** $D^+(x,Compile)$. Đó là những tác vụ phụ thuộc trực tiếp hoặc gián tiếp vào `Compile`.

### Bài 2: Kết nối qua hai bước

Nếu $L(A,B)$ và $L(B,C)$, có luôn có $L(A,C)$ không? Có $L^+(A,C)$ không?

**Gợi ý đáp án:** không nhất thiết có liên kết trực tiếp $L(A,C)$. Có $L^+(A,C)$ theo mô hình chuỗi, với giả thiết các bước chuyển tiếp cùng ngữ cảnh và được ghép hợp lệ.

### Bài 3: Quyền trực tiếp của vai trò

Vì sao công thức quyền hiệu lực dùng $H^*$ thay vì chỉ $H^+$?

**Gợi ý đáp án:** $H^*$ có cặp $(r,r)$, giúp tính cả quyền trực tiếp được gán cho chính vai trò $r$. $H^+$ không tự chứa cặp đó khi không có chu trình.

### Bài 4: Quy tắc từ chối của ví dụ

An có quyền edit $d_1$ qua vai trò, nhưng $Deny(An,edit,d_1)$ đúng. Theo công thức trong bài, An có được edit $d_1$ không?

**Gợi ý đáp án:** không. $Authorized$ yêu cầu đồng thời có quyền hiệu lực và không có điều kiện từ chối tương ứng.

### Bài 5: Chu trình phụ thuộc ba tác vụ

Quan hệ gồm $A\to B$, $B\to C$, $C\to A$ có cặp ngược trực tiếp không? Có thể lập lịch để mọi tiên quyết hoàn thành nghiêm ngặt trước tác vụ phụ thuộc không?

**Gợi ý đáp án:** không có cặp ngược trực tiếp, nhưng có chu trình ba bước. Không có thứ tự hoàn thành đáp ứng đồng thời các yêu cầu trước sau đó.

### Bài 6: Ngữ cảnh bị mất

Chỉ có $A\to B$ cho loại truyền $p_1$ và $B\to C$ cho loại truyền $p_2$. Có đủ để kết luận tồn tại đường A đến C giữ nguyên một loại truyền không?

**Gợi ý đáp án:** chưa. Hai cạnh thuộc hai loại khác nhau. Cần có cùng một giá trị ngữ cảnh hỗ trợ toàn bộ chuỗi, hoặc có quy tắc chuyển đổi loại truyền được mô hình hóa rõ.

## 15. Quy trình xây dựng một mô hình quan hệ ứng dụng

Có thể thực hiện theo thứ tự:

1. Xác định các miền đối tượng và vai trò của từng vị trí.
2. Ghi chính xác ý nghĩa một cặp hoặc một bộ thuộc quan hệ.
3. Phân biệt liên hệ trực tiếp với liên hệ suy ra.
4. Chọn đúng bao đóng và quy ước có tính đường đi 0 bước hay không.
5. Nêu các ràng buộc về hướng, chu trình, tồn tại và duy nhất.
6. Giữ những thuộc tính ngữ cảnh cần thiết cho việc ghép quan hệ.
7. Viết các truy vấn bằng lượng từ hoặc phép nối có miền khớp nhau.
8. Đối chiếu kết quả với các ví dụ biên và những trường hợp dễ đảo hướng.

Quan hệ giúp thống nhất cách mô tả phụ thuộc, kết nối và quyền truy cập, nhưng ý nghĩa của từng liên hệ vẫn phải được xác định riêng. Khi giữ đúng miền, hướng và ngữ cảnh, các phép hợp thành và bao đóng trở thành công cụ chính xác để suy ra những thông tin mà dữ liệu trực tiếp chưa ghi rõ.