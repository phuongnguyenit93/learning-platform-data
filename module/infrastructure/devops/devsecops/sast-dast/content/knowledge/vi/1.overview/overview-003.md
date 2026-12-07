# Phân biệt lỗi lập trình, điểm yếu bảo mật, lỗ hổng và khả năng khai thác

Trong DevSecOps, một dòng mã có vẻ nguy hiểm chưa chắc đang tạo ra một lỗ hổng có thể bị tấn công, và một ứng dụng hoạt động đúng chức năng vẫn có thể không an toàn. Phân biệt chính xác **lỗi lập trình** (*bug*), **điểm yếu bảo mật** (*security weakness*), **lỗ hổng bảo mật** (*vulnerability*) và **khả năng khai thác** (*exploitability*) giúp nhóm phát triển đọc đúng kết quả từ Semgrep, CodeQL, ZAP, ưu tiên sửa lỗi và thiết lập các cổng kiểm tra hợp lý trong CI/CD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích bốn khái niệm và mối quan hệ giữa chúng mà không đánh đồng mọi lỗi mã nguồn với lỗ hổng.
- Phân biệt **CWE**, **CVE**, mức độ nghiêm trọng và khả năng khai thác trong một báo cáo bảo mật.
- Dựa vào luồng dữ liệu, vị trí triển khai và điều kiện tấn công để kiểm chứng một cảnh báo từ SAST hoặc DAST.
- Phân loại cảnh báo đúng, giảm cảnh báo sai và đề xuất hành động sửa chữa, kiểm tra hồi quy, kiểm soát trong CI/CD.

## 2. Bốn khái niệm cốt lõi

### 2.1. Lỗi lập trình — *bug*

Lỗi lập trình là sự sai lệch giữa hành vi thực tế của chương trình và yêu cầu hoặc hành vi mà người phát triển dự kiến. Lỗi có thể xuất hiện trong thuật toán, xử lý dữ liệu, kiểm tra đầu vào, trạng thái hoặc tích hợp.

Ví dụ: trang phân trang hiển thị 19 kết quả thay vì 20 do điều kiện vòng lặp sai; phép tính phí giao hàng làm tròn không đúng; hệ thống gửi thông báo trùng lặp. Đây đều có thể là bug, nhưng **chưa đủ căn cứ** để gọi chúng là lỗ hổng bảo mật.

Một bug có thể trở thành vấn đề bảo mật nếu tác nhân không đáng tin cậy lợi dụng được nó để vượt qua một ranh giới tin cậy, truy cập trái phép, làm hỏng dữ liệu hoặc làm gián đoạn dịch vụ. Chẳng hạn, lỗi truy cập vượt giới hạn mảng trong chương trình xử lý dữ liệu đầu vào có thể gây hỏng bộ nhớ; ngược lại, lỗi hiển thị sai dấu phân cách hàng nghìn thường chỉ ảnh hưởng giao diện.

### 2.2. Điểm yếu bảo mật — *security weakness*

Điểm yếu bảo mật là một đặc điểm trong **thiết kế, mã nguồn, cấu hình hoặc cách vận hành** có thể làm suy giảm một thuộc tính an toàn như tính bí mật, toàn vẹn hoặc sẵn sàng. Điểm yếu là khái niệm rộng: nó mô tả **cách hệ thống có thể thất bại về bảo mật**, kể cả khi chưa chứng minh được đường tấn công vào một hệ thống cụ thể.

Ví dụ:

- Ghép dữ liệu đầu vào vào câu truy vấn SQL thay vì dùng truy vấn có tham số.
- Thiếu bước kiểm tra quyền đối với tài nguyên thuộc người dùng khác.
- Ghi token xác thực vào nhật ký ứng dụng.
- Cấu hình dịch vụ với quyền rộng hơn mức cần thiết.

Danh mục **CWE (Common Weakness Enumeration)** đặt tên và phân loại các *loại điểm yếu*. Ví dụ, **CWE-89** mô tả việc trung hòa không đúng các phần tử đặc biệt trong câu lệnh SQL (*SQL Injection*); **CWE-862** mô tả thiếu kiểm tra ủy quyền (*Missing Authorization*). Một mã CWE **không phải** mã định danh của một lỗ hổng đơn lẻ trong một phiên bản sản phẩm.

Một công cụ SAST có thể phát hiện dấu hiệu của CWE-89 ngay trong mã nguồn. Kết quả ấy là **cảnh báo cần kiểm tra**: công cụ có thể chưa biết đoạn mã có được thực thi, nhận dữ liệu từ người dùng không đáng tin hay đã có lớp bảo vệ hiệu quả ở nơi khác hay chưa.

### 2.3. Lỗ hổng bảo mật — *vulnerability*

Lỗ hổng bảo mật là một điểm yếu trong **một hệ thống, sản phẩm, phiên bản hoặc cấu hình cụ thể** mà tác nhân đe dọa có thể lợi dụng, khi đáp ứng các điều kiện phù hợp, để gây ra hậu quả bất lợi về bảo mật. Để khẳng định một lỗ hổng, cần hiểu điểm yếu nằm ở đâu, tài sản nào bị ảnh hưởng và đường tấn công khả thi là gì.

Ví dụ: trong một phiên bản đang được triển khai, API `/orders/:id` cho phép người dùng A đọc đơn hàng của người dùng B vì ứng dụng chỉ kiểm tra người gọi đã đăng nhập, nhưng không kiểm tra đơn hàng thuộc về ai. Đây là lỗ hổng kiểm soát truy cập ở một endpoint cụ thể. Nó có thể tồn tại ngay cả khi ứng dụng không bị lỗi cú pháp, không ném ngoại lệ và vẫn vượt qua các bài kiểm thử chức năng thông thường.

**CVE (Common Vulnerabilities and Exposures)** là hệ thống mã định danh cho các lỗ hổng được công bố hoặc được quản lý theo quy trình gán CVE. Một lỗ hổng nội bộ có thể đã được xác minh mà **chưa có CVE**. Ngược lại, việc một vấn đề có CVE không tự nó cho biết hệ thống của bạn đang dùng phiên bản bị ảnh hưởng hay có đường khai thác trong môi trường triển khai hiện tại.

### 2.4. Khả năng khai thác — *exploitability*

Khả năng khai thác mô tả mức độ **có thể biến một lỗ hổng thành hành vi tấn công thành công trong những điều kiện cụ thể**. Nó phụ thuộc vào các yếu tố như khả năng tiếp cận chức năng bị lỗi, quyền và kiến thức của kẻ tấn công, dữ liệu đầu vào có thể điều khiển, cấu hình triển khai, cơ chế phòng vệ và độ khó của chuỗi khai thác.

Ví dụ, cùng một mẫu mã dễ gây SQL injection nhưng:

- Nếu endpoint nhận trực tiếp dữ liệu người dùng qua Internet, được thực thi và nối chuỗi vào truy vấn, đường khai thác có thể rõ ràng hơn.
- Nếu đoạn mã chỉ nằm trong công cụ bảo trì không được triển khai, không nhận đầu vào của kẻ tấn công, cảnh báo có thể không tương ứng với lỗ hổng ở ứng dụng đang chạy.
- Nếu cần tài khoản đặc quyền hoặc điều kiện cấu hình hiếm gặp, việc khai thác khó hơn; điều đó **không đồng nghĩa** lỗ hổng đã được sửa.

Cần phân biệt thêm ba trạng thái:

1. **Có thể khai thác**: tồn tại đường tấn công khả thi khi đáp ứng tiền điều kiện.
2. **Có mã hoặc cách chứng minh khai thác (PoC)**: đã có bằng chứng cho một kịch bản cụ thể; chưa chắc xảy ra trên mọi hệ thống.
3. **Đang bị khai thác trong thực tế**: có bằng chứng về hoạt động tấn công thực sự. Không được suy ra trạng thái này chỉ từ sự xuất hiện của một CVE hoặc một PoC.

## 3. Đặt bốn khái niệm cạnh nhau

| Khái niệm | Câu hỏi cần trả lời | Đối tượng quan sát | Ví dụ | Bằng chứng thường dùng |
| --- | --- | --- | --- | --- |
| **Lỗi lập trình** | Chương trình có hoạt động sai yêu cầu không? | Hành vi, thuật toán, mã nguồn | Số tiền tính sai do làm tròn | Kiểm thử chức năng, log, tái hiện lỗi |
| **Điểm yếu bảo mật** | Thiết kế, mã hoặc cấu hình có mẫu gây mất an toàn không? | Mẫu lỗi, luồng dữ liệu, kiểm soát bảo mật | Ghép chuỗi SQL từ đầu vào chưa tin cậy (CWE-89) | Phân tích mã, quy tắc SAST, rà soát thiết kế |
| **Lỗ hổng** | Điểm yếu có tạo cơ hội tấn công trong hệ thống cụ thể không? | Endpoint, phiên bản, cấu hình, tài nguyên | Endpoint thực tế trả dữ liệu của người khác | Kiểm chứng luồng xử lý, kiểm thử có kiểm soát, bằng chứng ảnh hưởng |
| **Khả năng khai thác** | Cần điều kiện gì để tấn công thành công, khó đến đâu? | Bề mặt tấn công, quyền, bảo vệ, tiền điều kiện | Endpoint công khai và dễ điều khiển đầu vào | Phân tích đường tấn công, xác minh an toàn, bối cảnh triển khai |

Một cách hình dung là:

```text
Lỗi lập trình / quyết định thiết kế / cấu hình không an toàn
                         │
                         ▼
            Có tạo điểm yếu bảo mật?
                 │             │
                Có           Không
                 │             └──► Bug hoặc vấn đề chức năng thông thường
                 ▼
     Điểm yếu xuất hiện trong hệ thống cụ thể
     và có đường tác động tới tài sản bảo vệ?
                 │
                 ▼
             Lỗ hổng
                 │
                 ▼
      Xét đường tiếp cận, quyền, tiền điều kiện,
      cơ chế phòng vệ và độ khó của tấn công
                 │
                 ▼
          Khả năng khai thác
```

Sơ đồ mô tả cách suy luận thường gặp, **không phải chuỗi bắt buộc**: một điểm yếu thiết kế có thể tạo lỗ hổng mà không xuất phát từ bug lập trình; một bug có thể không liên quan đến bảo mật; một lỗ hổng có thể chưa khai thác được trong một cấu hình triển khai nhất định nhưng vẫn cần quản lý, theo dõi và khắc phục.

## 4. Tình huống thực hành: từ mã nguồn đến lỗ hổng SQL injection

Xét ứng dụng Node.js sử dụng thư viện `pg` truy vấn PostgreSQL. Ví dụ rút gọn dưới đây giả định biến `db` là đối tượng kết nối cơ sở dữ liệu:

```js
app.get('/orders/:id', async (req, res) => {
  const sql = "SELECT * FROM orders WHERE id = '" + req.params.id + "'";
  const result = await db.query(sql);
  res.json(result.rows);
});
```

### 4.1. Phân loại từng lớp

**Nhìn từ mã nguồn:** `req.params.id` đi từ HTTP request vào cú pháp SQL thông qua phép nối chuỗi. Đây là một **điểm yếu tiềm tàng kiểu CWE-89**. Semgrep có thể nhận diện mẫu nối chuỗi đáng ngờ; truy vấn luồng dữ liệu của CodeQL có thể phân tích đường đi từ nguồn đầu vào đến lệnh gọi cơ sở dữ liệu.

**Nhìn từ hành vi ứng dụng:** muốn khẳng định lỗ hổng SQL injection, cần xác minh route thực sự được triển khai, đầu vào có thể đi đến câu truy vấn, truy vấn được thực thi và không có bảo vệ thích hợp chặn dữ liệu nguy hiểm trước đó. Không thể kết luận chắc chắn chỉ vì nhìn thấy một đoạn nối chuỗi trong mã nằm ngoài đường thực thi.

**Nhìn từ khả năng khai thác:** cần hỏi endpoint có truy cập được từ bên ngoài không, có yêu cầu xác thực không, người gọi điều khiển được tham số đến mức nào, tài khoản DB có quyền gì, và các biện pháp bảo vệ có thay đổi đường tấn công hay không. Mức độ ảnh hưởng có thể khác nhau rất xa giữa môi trường thử nghiệm và môi trường sản xuất.

**Nhìn từ hậu quả:** nếu tấn công thành công, kẻ tấn công có thể làm thay đổi logic truy vấn, đọc dữ liệu không được phép hoặc gây ảnh hưởng khác tùy quyền của cơ sở dữ liệu. Không nên tự suy ra toàn bộ dữ liệu đều bị lộ khi chưa kiểm chứng phạm vi ảnh hưởng.

### 4.2. Khắc phục đúng nguyên nhân

Sử dụng truy vấn có tham số để dữ liệu đầu vào không bị diễn giải thành một phần cú pháp SQL. Đồng thời xác thực kiểu dữ liệu và kiểm soát quyền truy cập tài nguyên:

```js
// Minh họa: middleware requireAuth bảo đảm req.user.id có giá trị tin cậy.
app.get('/orders/:id', requireAuth, async (req, res) => {
  const orderId = Number(req.params.id);
  if (!Number.isSafeInteger(orderId) || orderId <= 0) {
    return res.sendStatus(400);
  }

  const result = await db.query(
    'SELECT id, user_id, total FROM orders WHERE id = $1 AND user_id = $2',
    [orderId, req.user.id]
  );

  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

Trong ví dụ này, `$1`, `$2` là cú pháp tham số của `pg`/PostgreSQL; cú pháp tương ứng có thể khác ở các driver khác. Điều kiện `user_id = $2` nhằm kiểm tra quyền sở hữu tài nguyên cho mô hình truy cập đơn hàng cá nhân. Nếu sản phẩm có quy tắc phân quyền phức tạp hơn, phải áp dụng chính sách phân quyền của sản phẩm, không chỉ thêm một phép so sánh đơn giản.

**Điểm dễ bỏ sót:** thay nối chuỗi bằng truy vấn có tham số giúp xử lý **SQL injection**, nhưng chưa tự động xử lý **lỗ hổng kiểm soát truy cập**. Nếu chỉ dùng `WHERE id = $1` rồi trả đơn hàng của người khác, ứng dụng vẫn có thể bị truy cập tài nguyên trái phép (*IDOR/BOLA*). Một chức năng có thể chứa **nhiều điểm yếu độc lập** và cần cách khắc phục khác nhau.

### 4.3. Đối chiếu với SAST và DAST

| Bước | SAST: Semgrep, CodeQL | DAST: ZAP |
| --- | --- | --- |
| Dữ liệu quan sát | Mã nguồn hoặc mô hình luồng dữ liệu | Request và response của ứng dụng đang chạy |
| Có thể phát hiện | Câu truy vấn dựng từ đầu vào không tin cậy | Dấu hiệu endpoint phản hồi bất thường khi được kiểm tra bằng đầu vào được kiểm soát |
| Không tự bảo đảm | Route có thực sự được triển khai và có thể khai thác không | Chính xác dòng mã nào gây ra lỗi, hoặc mọi nhánh logic đều đã được kiểm thử chưa |
| Điều kiện để kết luận | Rà soát đường dữ liệu, kiểm soát và vị trí triển khai | Xác nhận phản hồi có ý nghĩa, giảm nhiễu từ proxy, cache, lỗi mạng và ứng dụng |
| Vai trò tốt nhất | Phát hiện sớm trong PR, phân tích nguyên nhân ở mã nguồn | Kiểm tra hành vi thực tế tại môi trường kiểm thử có quyền truy cập |

ZAP có các hình thức kiểm tra thụ động và chủ động. Kiểm tra thụ động chủ yếu quan sát lưu lượng; kiểm tra chủ động gửi request kiểm thử và **chỉ nên chạy với phạm vi, môi trường được cho phép**. Một kết quả DAST có bằng chứng hành vi thường hữu ích để củng cố nghi vấn về lỗ hổng, nhưng vẫn cần xác định nguyên nhân và kiểm tra kết quả tránh kết luận sai.

## 5. Phân biệt CWE, CVE, CVSS và đánh giá rủi ro

Những nhãn này phục vụ các mục đích khác nhau:

| Khái niệm | Dùng để làm gì? | Không có nghĩa là gì? |
| --- | --- | --- |
| **CWE** | Phân loại **kiểu điểm yếu** (ví dụ CWE-89, CWE-862) | Không định danh một lỗ hổng riêng của sản phẩm |
| **CVE** | Định danh một **lỗ hổng được ghi nhận** theo chương trình CVE | Không chứng minh phiên bản đang dùng bị ảnh hưởng hoặc có thể khai thác ngay |
| **CVSS** | Mô tả, tính điểm **mức độ nghiêm trọng kỹ thuật** theo các đặc điểm và điều kiện đánh giá | Không phải xác suất lỗ hổng sẽ bị tấn công trong tổ chức |
| **EPSS** | Ước tính xác suất một **CVE công bố** bị khai thác trong thực tế trong khoảng thời gian dự báo của mô hình | Không thay thế việc xác minh phiên bản, tài sản và đường tấn công của hệ thống |

Lỗ hổng ảnh hưởng đến dữ liệu nhạy cảm, có endpoint công khai và không yêu cầu xác thực thường cần được xem xét gấp hơn một lỗi tương tự chỉ có thể chạm tới từ mạng quản trị đã được giới hạn. Tuy nhiên, **mức độ nghiêm trọng**, **khả năng khai thác trong môi trường thực tế** và **mức rủi ro đối với tổ chức** là các chiều đánh giá có liên quan nhưng khác nhau.

Một báo cáo nên ghi rõ: loại điểm yếu (CWE nếu phù hợp), hệ thống/phiên bản/endpoint liên quan, bằng chứng xác minh, điều kiện khai thác, tác động, biện pháp kiểm soát hiện có, mức độ tin cậy của kết luận và người chịu trách nhiệm xử lý. Nếu chưa xác minh, hãy gắn nhãn **nghi vấn/cần kiểm tra** thay vì ghi chắc chắn “đã khai thác được”.

## 6. Đọc và xác minh kết quả quét bảo mật

Một cảnh báo hữu ích cần trả lời được **nguồn dữ liệu → đường đi → thao tác nhạy cảm → điều kiện bảo vệ → hậu quả**. Với mỗi finding từ Semgrep, CodeQL hoặc ZAP, có thể áp dụng quy trình sau.

### Bước 1. Xác nhận phạm vi và tài sản

Xác định commit, nhánh, phiên bản, thành phần, endpoint và môi trường liên quan. Kiểm tra đoạn mã có nằm trong bản phát hành không, route có được bật không và tài sản nào có thể bị ảnh hưởng. Tránh nhầm kết quả quét dependency, code ví dụ hoặc test fixture với đường thực thi sản xuất.

### Bước 2. Xác minh đường dữ liệu và kiểm soát

Với SAST, truy theo nguồn dữ liệu không tin cậy (*source*), phép biến đổi, nơi sử dụng nhạy cảm (*sink*) và các bước xác thực/chuẩn hóa/ủy quyền. Đánh giá biện pháp bảo vệ có hiệu quả với **đúng loại điểm yếu** hay không; chẳng hạn kiểm tra dữ liệu là số nguyên có ích, nhưng bảo vệ gốc chống SQL injection vẫn là truy vấn có tham số.

Với DAST, đối chiếu request, response, phiên đăng nhập, trạng thái dữ liệu và sự ổn định của kết quả. Một mã HTTP 500 đơn lẻ chưa chứng minh có lỗ hổng khai thác dữ liệu. Cần phân biệt lỗi nghiệp vụ bình thường, phản hồi từ WAF, cache, rate limit và bằng chứng vi phạm chính sách bảo mật.

### Bước 3. Kiểm chứng an toàn và phân loại

Trên môi trường kiểm thử được cho phép, dùng tài khoản, dữ liệu giả lập và kịch bản có thể lặp lại để xác minh tác động mà không làm thay đổi dữ liệu thật. Sau đó gắn một trong các kết quả:

| Trạng thái finding | Khi nào dùng | Hành động |
| --- | --- | --- |
| **Đã xác nhận lỗ hổng** | Có đường tấn công và bằng chứng tác động phù hợp | Sửa nguyên nhân, xác định phạm vi, thêm kiểm thử hồi quy |
| **Điểm yếu tiềm tàng / cần xác minh** | Có mẫu mã hoặc dấu hiệu runtime nhưng thiếu bằng chứng đường tấn công | Thu thập thêm bối cảnh, kiểm tra đường dữ liệu và kiểm soát |
| **Cảnh báo sai (*false positive*)** | Có bằng chứng rõ ràng cảnh báo không áp dụng, như dữ liệu đã được ràng buộc tham số tại sink | Ghi lý do và bằng chứng, tinh chỉnh quy tắc hoặc loại trừ có phạm vi |
| **Rủi ro được chấp nhận tạm thời** | Lỗ hổng có thật nhưng quyết định xử lý được phê duyệt theo quy trình tổ chức | Ghi chủ sở hữu, biện pháp giảm thiểu, lý do và thời hạn xem xét lại |

**Cảnh báo sai** khác với **lỗ hổng khó khai thác**. Đoạn mã thực sự dễ bị SQL injection nhưng yêu cầu quyền quản trị cao vẫn là vấn đề cần đánh giá; không nên đóng thành false positive chỉ vì tấn công khó xảy ra. Ngược lại, một finding nhầm dữ liệu tĩnh đã được tham số hóa với SQL động có thể là false positive và phải được ghi bằng chứng cụ thể.

### Bước 4. Sửa, kiểm thử hồi quy và xác minh lại

Ưu tiên sửa tại nguồn: dùng API an toàn, thực thi ủy quyền ở máy chủ, quản lý bí mật, giảm quyền, hoặc thay đổi thiết kế. Viết kiểm thử chứng minh hành vi hợp lệ vẫn hoạt động và tình huống truy cập trái phép bị ngăn chặn. Chạy lại công cụ đã phát hiện lỗi và, khi phù hợp, kiểm thử theo hướng còn lại để phát hiện vấn đề mà một công cụ không nhìn thấy.

## 7. Đưa SAST và DAST vào CI/CD theo đúng vai trò

Phối hợp hai kỹ thuật vì chúng nhìn vào **hai mặt khác nhau** của ứng dụng:

```text
Commit / Pull Request
    ├── Semgrep hoặc CodeQL: kiểm tra mã nguồn, luồng dữ liệu
    ├── Rà soát finding mới: tính liên quan, bằng chứng, mức ưu tiên
    └── Sửa mã + kiểm thử hồi quy
                 │
                 ▼
          Build và triển khai staging
                 │
                 ▼
       ZAP: thụ động / chủ động theo phạm vi được phép
                 │
                 ▼
       Đối chiếu finding, xác minh và quyết định phát hành
```

Các nguyên tắc vận hành:

- **Quét sớm tại PR:** dùng SAST cho những thay đổi mã mới; ưu tiên cảnh báo mới có độ tin cậy và ảnh hưởng cao, để lập trình viên nhận phản hồi khi còn đủ ngữ cảnh.
- **Kiểm tra ứng dụng đang chạy:** dùng DAST ở môi trường staging gần với cấu hình phát hành; khai báo phạm vi, tài khoản thử nghiệm và dữ liệu mẫu.
- **Đặt cổng chất lượng có điều kiện:** quyết định chặn build dựa trên mức độ nghiêm trọng, độ tin cậy, khả năng tiếp cận, tài sản chịu ảnh hưởng và chính sách đội ngũ. Không dùng số lượng cảnh báo thô làm tiêu chí duy nhất.
- **Quản lý cảnh báo sai minh bạch:** mỗi suppression/exception có lý do, phạm vi, người phụ trách và mốc rà soát; không tắt toàn bộ quy tắc vì một trường hợp ngoại lệ.
- **Giữ lại bằng chứng và theo dõi kết quả:** gắn finding với commit, phiên bản, endpoint, ticket sửa chữa và lần quét xác nhận sau sửa để tránh tái phát.

Vì SAST có thể thiếu bối cảnh triển khai, còn DAST phụ thuộc vào các đường ứng dụng đã được khám phá và kiểm thử, **không công cụ đơn lẻ nào bảo đảm phát hiện mọi lỗ hổng**. Kiểm thử phân quyền, rà soát thiết kế và đánh giá thủ công vẫn cần thiết cho các luồng nghiệp vụ nhạy cảm.

## 8. Bài tập nhận diện

Hãy phân loại mô tả ở cột đầu vào trước khi xem đáp án. Một trường hợp có thể thuộc nhiều lớp khi đã có thêm bằng chứng.

| Tình huống | Phân loại phù hợp | Vì sao? |
| --- | --- | --- |
| A. Hàm hiển thị ngày sai múi giờ, không tác động quyền hoặc dữ liệu nhạy cảm | **Bug chức năng** | Có hành vi sai nhưng chưa thấy thuộc tính bảo mật bị ảnh hưởng |
| B. Semgrep báo chuỗi nhận từ request được ghép vào SQL; chưa biết route có đang chạy hay không | **Điểm yếu tiềm tàng; cần xác minh** | Mẫu CWE-89 đáng chú ý nhưng chưa đủ ngữ cảnh để khẳng định lỗ hổng có thể tiếp cận |
| C. Tại staging, tài khoản A đọc được hồ sơ riêng của B bằng cách thay ID, dù không có quyền | **Lỗ hổng kiểm soát truy cập đã xác nhận trong staging** | Có bằng chứng vượt qua ranh giới ủy quyền ở hệ thống cụ thể; cần xác định phạm vi phiên bản khác |
| D. Lỗ hổng đã xác nhận nhưng endpoint chỉ mở từ mạng nội bộ và yêu cầu vai trò quản trị | **Lỗ hổng có tiền điều kiện khai thác chặt hơn** | Bảo vệ môi trường ảnh hưởng độ dễ khai thác, không xóa bỏ nguyên nhân của lỗ hổng |
| E. ZAP báo nghi vấn SQL injection vì một request trả HTTP 500 | **Cảnh báo cần kiểm chứng** | Lỗi 500 một mình không chứng minh dữ liệu đã điều khiển được cú pháp SQL |

### Câu hỏi tự kiểm tra

1. Vì sao một finding gắn CWE không tự động đồng nghĩa có CVE? **Vì CWE phân loại kiểu điểm yếu, còn CVE định danh một lỗ hổng cụ thể được ghi nhận.**
2. Một dịch vụ bị lỗ hổng nhưng chưa thấy ai tấn công thì có an toàn không? **Chưa thể kết luận:** không có bằng chứng đang bị khai thác không có nghĩa là không thể khai thác; cần xác minh đường tấn công và mức ảnh hưởng.
3. Khi sửa SQL injection bằng truy vấn tham số, có thể bỏ qua kiểm tra quyền xem đơn hàng không? **Không:** truy vấn tham số xử lý việc diễn giải đầu vào thành SQL; kiểm tra quyền sở hữu hoặc chính sách truy cập giải quyết một ranh giới bảo mật khác.

## 9. Checklist khi nhận một finding mới

Trước khi đánh dấu “lỗ hổng đã xác nhận” hoặc đóng thành “cảnh báo sai”, hãy trả lời:

1. **Điều gì sai?** Đây là bug chức năng, loại điểm yếu bảo mật nào, hay một nghi vấn từ công cụ?
2. **Nằm ở đâu?** Phiên bản, commit, endpoint, luồng dữ liệu và tài sản cụ thể là gì?
3. **Ai điều khiển được gì?** Đầu vào, tài khoản, vai trò, mạng truy cập và các tiền điều kiện ra sao?
4. **Bảo vệ nào đang hoạt động?** Xác thực, ủy quyền, tham số hóa, phân đoạn mạng và giảm quyền có áp dụng ở đúng chỗ không?
5. **Bằng chứng đến đâu?** Chỉ có mẫu mã, dấu hiệu runtime, kịch bản xác minh an toàn hay đã có quan sát tấn công thực tế?
6. **Cần làm gì tiếp?** Sửa gốc, giảm thiểu tạm thời, mở rộng xác minh, chấp nhận rủi ro có thời hạn hoặc đóng false positive có căn cứ?

**Ghi nhớ:** *Bug* nói về hành vi sai; *weakness* nói về mẫu có thể gây mất an toàn; *vulnerability* nói về cơ hội tấn công trong hệ thống cụ thể; *exploitability* nói về điều kiện và độ khó để tận dụng cơ hội đó. Đọc SAST/DAST theo bốn lớp này giúp chuyển cảnh báo của công cụ thành quyết định bảo mật có chứng cứ.
