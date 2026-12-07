# Ghi nhận kết luận có bằng chứng và mức tin cậy

Một cảnh báo SAST ghi “Possible SQL Injection — High” không đồng nghĩa người kiểm thử đã **chứng minh một lỗ hổng có thể khai thác**. Công cụ có thể tìm thấy phép nối chuỗi vào truy vấn SQL nhưng chưa biết route có đang được triển khai, thư viện thực sự nhận tham số thế nào, hay một wrapper có thực hiện tham số hóa ở tầng sâu. Ngược lại, một cảnh báo “Low confidence” không phải lý do tự động bỏ qua: nguồn dữ liệu, luồng gọi hàm hoặc mô hình framework có thể chưa được công cụ phân tích đầy đủ.

Trong công việc DevSecOps, điều quan trọng không chỉ là **tìm finding**, mà còn là viết được một kết luận mà người khác có thể **kiểm tra lại**: đã quan sát điều gì, dựa trên bản mã nào, bằng chứng source→sink đến đâu, có bước kiểm chứng runtime nào, những giả định nào chưa xác nhận, và vì sao người rà soát đánh giá độ tin cậy như vậy.

Bài học thuộc chương **Kiểm chứng SAST** của module **DEVSECOPS_SAST_DAST**. Nội dung hướng dẫn cách ghi nhận bằng chứng từ **Semgrep**, **CodeQL**, kiểm thử API và **OWASP ZAP**; phân biệt lỗ hổng đã xác nhận với nghi vấn hoặc cảnh báo sai; bảo vệ dữ liệu nhạy cảm trong báo cáo; và thiết kế quy trình phê duyệt, sửa lỗi, kiểm tra lại trong **CI/CD**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **finding**, **giả thuyết bảo mật**, **bằng chứng**, **kết luận** và **mức tin cậy**.
2. Giải thích sự khác biệt giữa **confidence**, **severity**, **impact**, **likelihood**, **risk priority** và **coverage**.
3. Ghi một finding có thể tái kiểm tra với commit, vị trí mã, rule ID, source, sink, đường dữ liệu, điều kiện, phép thử và giới hạn.
4. Xây dựng thang **mức tin cậy có tiêu chí** để hai người rà soát đưa ra kết luận nhất quán, không giả vờ rằng mọi công cụ dùng chung một thang.
5. Phân loại **confirmed**, **suspected/needs review**, **false positive**, **not applicable**, **not tested** và **accepted risk** mà không đánh đồng các khái niệm.
6. Kiểm chứng bằng mã và bằng thử nghiệm runtime an toàn, dùng phép thử đối chứng để tránh nhầm lỗi môi trường với lỗ hổng.
7. Áp dụng hồ sơ bằng chứng để quyết định quality gate, giao người sửa, kiểm thử hồi quy và theo dõi finding qua các lần quét.

## 2. Từ cảnh báo của công cụ tới kết luận của người kiểm chứng

SAST (*Static Application Security Testing*) phân tích mã nguồn hoặc biểu diễn phân tích của chương trình. Nó có thể tìm những đoạn mã khớp rule cấu trúc hoặc đường dữ liệu nghi vấn từ **source** tới **sink**. **Finding** là bản ghi kết quả phát hiện của công cụ; bản ghi ấy **chưa tự động là sự thật về khả năng khai thác**.

Hãy phân biệt các tầng phát biểu:

| Tầng | Ví dụ phát biểu | Đòi hỏi bằng chứng nào? |
| --- | --- | --- |
| **Tín hiệu** (*signal*) | “Semgrep báo rule `js.sql-string-concat` tại dòng 42.” | File report, rule ID, scanner version, vị trí và commit |
| **Quan sát mã nguồn** | “Giá trị từ `req.params.id` đi vào phép nối tạo chuỗi SQL.” | Đoạn mã, liên kết biến/hàm, đường source→sink |
| **Giả thuyết lỗ hổng** | “Có thể xảy ra SQL injection nếu driver xử lý chuỗi này như SQL text.” | Mô hình driver, data flow, cấu hình, điều kiện truy cập |
| **Kết luận đã xác minh về mã** | “Ở commit X, route này xây SQL text từ dữ liệu request mà không dùng bind parameter.” | Rà mã đầy đủ và xác minh API của driver/wrapper |
| **Kết luận về hành vi runtime** | “Trên bản staging Y, phép kiểm thử được phép đã xác nhận đầu vào tác động sai lên việc xử lý truy vấn.” | Môi trường, phiên bản, request/response đã che dữ liệu, đối chứng |
| **Đánh giá rủi ro** | “Cần ưu tiên sửa trước phát hành vì đường truy cập và hậu quả đã được xác minh.” | Tài sản, quyền truy cập, ảnh hưởng, chính sách xử lý và người duyệt |

Không cần lúc nào cũng chạy một payload khai thác để khẳng định **mã đang có cách dựng SQL không an toàn**. Tuy nhiên, không nên tự chuyển kết luận về **mẫu mã** thành kết luận “kẻ tấn công có thể lấy toàn bộ DB production” nếu chưa có bằng chứng về đường truy cập, đặc quyền, dữ liệu và môi trường.

### 2.1. Bốn câu hỏi người đọc báo cáo phải trả lời được

1. **Cái gì đã được quan sát?** Đoạn mã, giá trị, request, response hoặc log nào?
2. **Ai/cái gì có thể tạo đầu vào?** Một người chưa xác thực, người dùng đã đăng nhập, quản trị viên, đối tác, hay dữ liệu từ môi trường?
3. **Điều kiện nào biến quan sát thành điểm yếu?** Truy vấn không tham số hóa, đầu ra HTML không escape, thiếu kiểm tra quyền, hoặc một API thực thi hành vi nhạy cảm?
4. **Điều gì đã xác minh và điều gì còn giả định?** Phiên bản driver, route đang chạy, dữ liệu test, quyền tài khoản, WAF, policy, hay phạm vi của scanner?

Một báo cáo có thể ngắn nhưng vẫn đạt chất lượng nếu trả lời rõ bốn câu hỏi trên và liên kết trực tiếp đến bằng chứng. Một báo cáo dài nhưng chỉ ghi “Scanner says vulnerable” vẫn **không đủ để người khác tái kiểm chứng**.

## 3. Confidence, severity và risk là các trục khác nhau

Điểm dễ nhầm là gộp **mức tin cậy của kết luận** với **mức độ nghiêm trọng của lỗ hổng**.

### 3.1. Mức tin cậy (*confidence*)

**Confidence** thể hiện người đánh giá **tin tưởng đến mức nào rằng giả thuyết/kết luận được nêu là đúng**, dựa trên bằng chứng đang có. Nó có thể tăng khi người rà soát:

- xác nhận đúng source và quyền chủ thể điều khiển input;
- xác nhận source→sink đi qua những biến và lời gọi cụ thể;
- kiểm tra sink thực sự diễn giải dữ liệu theo cách nhạy cảm;
- kiểm tra các bước validation, encoding, parameterization hoặc authorization liên quan;
- xác minh code được triển khai và điều kiện thực thi;
- có test runtime đáng tin trong môi trường phù hợp;
- lặp lại kết quả và dùng đối chứng để loại trừ sai lệch.

**Confidence thấp không đồng nghĩa rủi ro thấp.** Nó thường nói rằng còn thiếu bằng chứng để kết luận. Một nghi vấn có ảnh hưởng tiềm tàng lớn vẫn cần được ưu tiên **xác minh**.

### 3.2. Mức độ nghiêm trọng (*severity*)

**Severity** mô tả mức hậu quả của một lỗ hổng theo một hệ đánh giá xác định, có thể xét các yếu tố như ảnh hưởng tới bí mật, toàn vẹn và tính sẵn sàng, đặc quyền cần có, tương tác người dùng và phạm vi bị tác động. Các công cụ có thể gắn nhãn `ERROR`, `WARNING`, `INFO` hoặc mức `High/Medium/Low`, nhưng **ngữ nghĩa không nhất thiết giống nhau**.

Ví dụ: rule Semgrep có `severity: WARNING` mô tả **mức do tác giả rule cấu hình**, không phải một thang confidence đã chuẩn hóa. Báo cáo CodeQL/SARIF cũng có cách biểu diễn rule, level hoặc độ chính xác/precision tùy kết quả và query. Không được coi một giá trị `level` trong SARIF là thang xác suất “lỗ hổng chắc chắn khai thác được”.

### 3.3. Khả năng khai thác và mức ưu tiên xử lý

**Likelihood/exploitability** liên quan đến điều kiện kẻ tấn công có thể kích hoạt đường lỗi trong hệ thống thực. **Risk/priority** cần kết hợp hậu quả, khả năng xảy ra, tài sản cần bảo vệ, phạm vi ảnh hưởng và ưu tiên của tổ chức.

| Tình huống | Confidence về điểm yếu | Severity tiềm tàng | Hành động hợp lý |
| --- | --- | --- | --- |
| Nối SQL text từ request đã rõ ở mã, route xác nhận đang chạy | Cao về điểm yếu trong code | Có thể cao, tùy quyền DB/tài sản | Sửa sớm và kiểm tra hồi quy; đánh giá phạm vi ảnh hưởng |
| SAST báo đường xuyên nhiều helper nhưng chưa thấy thân wrapper | Thấp/trung bình | Có thể cao | Điều tra wrapper, source/sink và reachability trước khi chốt |
| XSS đã tái hiện trong trang test nội bộ chỉ có dữ liệu giả | Cao về hành vi runtime trong môi trường đó | Phụ thuộc người xem/tài sản | Sửa, kiểm tra nơi khác dùng cùng sink và đánh giá mức ảnh hưởng thật |
| Rule báo `innerHTML` với literal cố định, không có input không tin cậy | Cao về việc rule khớp, thấp về giả thuyết XSS | Không kết luận XSS từ bằng chứng hiện có | Ghi false positive có căn cứ cho giả thuyết cụ thể |
| Lỗi phân quyền nghiêm trọng nhưng scanner chưa đăng nhập được | Không đủ bằng chứng về tình trạng ứng dụng | Chưa thể xác nhận | Bổ sung tài khoản test và dữ liệu nhiều chủ thể |

Một finding có thể **confidence cao và severity thấp**; cũng có thể **confidence thấp và hậu quả tiềm tàng rất cao**. Nên lưu chúng thành các trường riêng thay vì tạo một nhãn tổng hợp mơ hồ.

## 4. Hệ bằng chứng: điều gì được tính là đủ?

Trong SAST, bằng chứng nên gồm **dữ liệu gốc có thể đối chiếu** và **lập luận liên kết**. Chỉ có ảnh chụp nhãn severity là chưa đủ.

### 4.1. Bằng chứng mã nguồn có thể truy vết

Tối thiểu nên lưu:

| Thành phần | Cách ghi | Vì sao cần? |
| --- | --- | --- |
| Repository, nhánh, commit SHA | Commit đầy đủ hoặc định danh build bất biến | Đảm bảo người khác nhìn đúng bản mã đã phân tích |
| Đường dẫn, dòng, hàm, class | Ví dụ `src/api/account.js:17` | Tìm đúng code, tránh nhầm khi file chuyển vị trí |
| Rule/query ID và thông điệp | ID của Semgrep/CodeQL, mô tả rule, query pack | Biết giả thuyết nào tạo ra cảnh báo |
| Phiên bản công cụ, ruleset | Phiên bản CLI/engine, query packs, config, phạm vi quét | Tái lập phân tích và giải thích khác biệt kết quả |
| Source | Biểu thức đọc input và người có thể điều khiển | Chứng minh giả định dữ liệu không tin cậy |
| Propagation | Các gán, đối số/return, helper, chuyển đổi quan trọng | Theo dõi được đường tới sink |
| Sink và vị trí đối số | Ví dụ đối số SQL text của `db.query` | Không nhầm SQL value parameter với câu lệnh SQL |
| Barrier / kiểm soát | Tham số hóa, sanitizer đúng ngữ cảnh, phân quyền đối tượng | Có căn cứ xác nhận hay bác bỏ giả thuyết |
| Điều kiện / hạn chế | Route/role, flag, dữ liệu, module không được parse | Không suy rộng vượt phạm vi |

**Đường dẫn và số dòng không phải bằng chứng vĩnh viễn** nếu chỉ lưu line number: mã có thể đổi. Commit, path, đoạn mã hoặc permalink có quyền truy cập thích hợp phải đi cùng. Với repository nhạy cảm, dùng liên kết nội bộ và phân quyền thay vì chép toàn bộ mã vào hệ ticket công khai.

### 4.2. Bằng chứng runtime khi thật sự cần

Nếu bài toán đòi hỏi chứng minh hành vi của ứng dụng đang chạy, nên ghi:

- môi trường **lab/staging được phép**, version artifact, commit, schema, feature flags và thành phần proxy liên quan;
- URL/endpoint thử nghiệm và **loại tài khoản test**, tránh lưu password/token thật;
- dữ liệu giả/fixture, điều kiện trước khi gửi request, thứ tự bước kiểm thử;
- request/response ở mức tối thiểu, đã **che cookie, Authorization, dữ liệu cá nhân, secret, token và kết quả nhạy cảm**;
- log/audit/tracing hoặc ảnh chụp DOM trước/sau được quyền lưu;
- đối chứng (request hợp lệ thành công, request không hợp lệ bị từ chối, tài nguyên thực sự tồn tại);
- kết quả lặp lại và điều kiện dừng;
- các giả định chưa kiểm tra như WAF, CDN, SSO, policy/tenant hoặc bản production.

**DAST không thay SAST và ngược lại**: Semgrep/CodeQL cung cấp bằng chứng về mã và luồng dữ liệu; ZAP và kiểm thử API/trình duyệt cho thấy ứng dụng **trong môi trường đã chạy** phản hồi thế nào. Kết quả của một môi trường test không tự mở rộng thành kết luận về production nếu cấu hình khác nhau đáng kể.

### 4.3. Tách bằng chứng gốc khỏi diễn giải

Ví dụ ghi chép:

| Loại | Nội dung |
| --- | --- |
| **Quan sát** | “Tại commit `abc123`, hàm `makeSql` trả về chuỗi được tạo bởi phép `+` với `req.params.id`.” |
| **Quan sát** | “Đối số đầu tiên của `db.query` là giá trị trả về từ `makeSql`.” |
| **Giả định đã kiểm tra** | “Driver đang dùng là `pg` và đối số thứ nhất là SQL text.” |
| **Giả định chưa kiểm tra** | “Chưa biết route có được bật trong production hay không.” |
| **Kết luận giới hạn** | “Đã xác minh cách tạo SQL text từ input không tin cậy trong source; chưa kiểm chứng exploitability runtime.” |
| **Hành động** | “Sửa sang bind parameter; thêm unit/integration test; xác minh staging và quét lại.” |

Viết **kết luận giới hạn** tránh hai cực đoan: quá chắc chắn (“đã bị khai thác”) hoặc quá mơ hồ (“có vấn đề, cần sửa”) khi bằng chứng đang đủ để khẳng định một điểm yếu cụ thể.

## 5. Một thang confidence thực hành cho nhóm

Không có một thang số duy nhất được mọi công cụ SAST và mọi tổ chức dùng chung. Nhóm có thể định nghĩa thang nội bộ, chẳng hạn bốn mức dưới đây, với **điều kiện áp dụng rõ**. Đây là **rubric ví dụ**, không phải giá trị Semgrep/CodeQL hoặc tiêu chuẩn đánh giá lỗ hổng chính thức.

| Mức | Diễn giải | Điều kiện điển hình | Cách ghi kết luận |
| --- | --- | --- | --- |
| **C0 — Chưa đánh giá** | Chỉ nhận được alert; chưa xác minh điều kiện | Có rule ID và vị trí, nhưng chưa đọc source/sink | “Untriaged; chưa có kết luận.” |
| **C1 — Thấp** | Có tín hiệu nhưng nhiều giả định quyết định còn chưa rõ | Rule quá rộng, không rõ source, driver/wrapper, template context | “Suspected; cần xác minh X và Y.” |
| **C2 — Trung bình** | Đường mã và phần lớn điều kiện hợp lý, còn giới hạn trọng yếu | Source→sink tĩnh rõ, nhưng reachability hoặc biện pháp bảo vệ chưa xác minh hết | “Điểm yếu có cơ sở trên code; runtime chưa xác minh.” |
| **C3 — Cao** | Có bằng chứng trực tiếp đủ cho **kết luận được nêu** và kết quả có thể đối chiếu | Rà code/source-sink/barrier đầy đủ; hoặc test đối chứng và tái hiện runtime | “Confirmed [phạm vi kết luận]; dẫn chứng và giới hạn như sau.” |

**C3 về một nhận định hẹp không tự là C3 về mọi hậu quả.** Ví dụ, có thể rất tin tưởng rằng source nối vào SQL text nhưng vẫn chưa xác nhận kẻ tấn công có thể đọc dữ liệu qua endpoint trên production. Khi đó ghi: **“Confidence cao về insecure SQL construction; runtime exploitability chưa kiểm tra.”**

### 5.1. Phân biệt “bằng chứng thiếu” và “bằng chứng phủ định”

Không tìm thấy alert ở ZAP có thể đơn giản vì scanner không tới được endpoint hoặc chưa có phiên đăng nhập. Đó là **thiếu bao phủ**, không phải bằng chứng ứng dụng an toàn.

Ngược lại, nếu đối chiếu trực tiếp code và xác nhận `db.query` nhận SQL cố định có placeholder còn dữ liệu request nằm trong mảng tham số của driver hỗ trợ, đó là **bằng chứng phủ định cho giả thuyết “dữ liệu được nối vào SQL text ở vị trí này”**, miễn không có tầng wrapper khác phá vỡ tính chất ấy.

### 5.2. Khi nào nên nâng hoặc hạ confidence?

| Phát hiện bổ sung | Ảnh hưởng hợp lý |
| --- | --- |
| Tìm được source thật và chuỗi truyền tham số/return đến sink | Tăng confidence về đường dữ liệu |
| Xác minh sink nhận SQL text/raw HTML thay vì API tham số hóa/escape | Tăng confidence về điểm yếu đang đánh giá |
| Tái hiện trong staging có cùng code/cấu hình liên quan, với test đối chứng | Tăng confidence về hành vi runtime **trên staging đó** |
| Phát hiện code đã xóa khỏi artifact đang triển khai | Giảm confidence về tính áp dụng cho bản triển khai; giữ lịch sử của commit cũ |
| Thấy sanitizer/barrier đúng ngữ cảnh có bằng chứng và test | Giảm confidence của giả thuyết lỗ hổng tại đường được bảo vệ |
| Có parser/extractor lỗi hoặc quét nhầm thư mục | Kết quả **không đủ độ bao phủ**; không kết luận an toàn |
| Chỉ có một HTTP 500 không đối chứng | Không đủ để nâng lên “confirmed injection” |

Người rà soát nên ghi **vì sao** thay đổi confidence và **bằng chứng mới ở đâu**. Không dùng việc “đồng nghiệp đồng ý” hay “scanner đánh nhãn High” làm lý do duy nhất nâng mức tin cậy.

## 6. Quy trình kiểm chứng finding từ Semgrep/CodeQL

Một quy trình thống nhất giúp người rà soát không bỏ qua bước quan trọng khi có hàng trăm kết quả.

```mermaid
flowchart TD
    A[Finding SAST theo commit] --> B{Scan hợp lệ, đủ phạm vi?}
    B -->|Không| X[Ghi analysis incomplete; sửa scan/extraction]
    B -->|Có| C[Đọc rule và giả thuyết]
    C --> D[Đối chiếu source -> propagation -> sink]
    D --> E[Kiểm tra context, barrier, reachability]
    E --> F{Đủ bằng chứng để kết luận?}
    F -->|Không| N[Needs review: câu hỏi và bước tiếp theo]
    F -->|Có| G{Giả thuyết lỗ hổng đúng?}
    G -->|Không| FP[False positive / not applicable, có lý do]
    G -->|Có| H[Confirmed trong phạm vi được kiểm tra]
    H --> I[Đánh giá severity, asset và mức ưu tiên riêng]
    I --> J[Fix / owner / kiểm thử hồi quy]
    J --> K[Rescan và test lại; lưu bằng chứng]
```

### Bước 1 — Xác minh đầu vào quét

Kiểm tra scanner/version/ruleset/query pack, commit, cấu hình ngôn ngữ, path và file được phân tích. Nếu CodeQL tạo database không đủ source do lỗi build, hoặc Semgrep không tải được rule, **không tiếp tục phân loại kết quả rỗng như thành công**.

Một số báo cáo phân tích có thể chứa cảnh báo “unsupported syntax”, “analysis truncated” hoặc bị timeout. Ghi các giới hạn này trong hồ sơ thay vì chỉ lưu số finding.

### Bước 2 — Hiểu rule muốn chứng minh điều gì

Một rule tìm mọi `innerHTML` là rule **cảnh báo hành vi cần rà soát**, không phải rule chỉ chứng minh XSS khi có input không tin cậy. Một rule taint tìm `req.query` → `db.query` cần phân biệt **vị trí SQL text** với **vị trí giá trị bind parameter**.

Đọc mô tả rule, source/sink model, giả định sanitizer, framework và các giới hạn được tài liệu hóa. Với CodeQL, đường data-flow path là **mô hình tĩnh**; cần rà từng bước khi ngữ cảnh quan trọng.

### Bước 3 — Truy đường dữ liệu và xem điều kiện

Mục tiêu là xác định:

- Ai điều khiển source, qua những lớp nào đến sink?
- Giá trị bị biến đổi, chuẩn hóa, lọc, encode, kiểm tra quyền hoặc tham số hóa ở đâu?
- Hàm có được gọi theo đúng nhánh và đúng nơi triển khai không?
- Có wrapper, ORM, template engine, reverse proxy hoặc thư viện làm đổi ý nghĩa sink không?
- Có đường input khác công cụ chưa thấy hoặc đường gọi quá phức tạp bị bỏ qua không?

**Authentication không thay thế authorization; validation không thay thế encoding hay parameterization.** Nhưng một biện pháp đúng ngữ cảnh có thể bác bỏ một giả thuyết cụ thể, vì vậy cần đọc kỹ thay vì mặc định mọi nguồn input đến sink đều là lỗ hổng.

### Bước 4 — Quyết định có cần kiểm chứng runtime không

Cần cân nhắc một phép thử trên môi trường được phép khi: điều kiện khai thác phụ thuộc cấu hình, route hoặc role; nghi vấn liên quan đến DOM/runtime; hoặc người xử lý không thể phân định một wrapper có an toàn hay không chỉ từ mã.

Không nhất thiết phải chứng minh khả năng xâm nhập thành công để sửa một lỗi cấu trúc đã được xác minh rõ. Đối với phép thử có thể làm thay đổi dữ liệu hoặc tăng tải, dùng **lab/staging cô lập, dữ liệu giả, tài khoản test và giới hạn đã duyệt**. Không tự gửi payload tấn công vào production để tăng confidence.

### Bước 5 — Ghi kết luận có phạm vi

Tránh ghi “SQLi — confirmed” nếu thực tế chỉ xác minh đường nối chuỗi trong code mà chưa kiểm tra driver, route hay cấu hình. Ghi cụ thể:

> **Đã xác minh trên mã tại commit X:** dữ liệu HTTP được nối trực tiếp vào SQL text trước lời gọi driver. **Chưa xác minh:** route ở production và tác động runtime. **Confidence về lỗi dựng truy vấn:** cao; **trạng thái khai thác:** chưa kiểm tra.

Nếu đã có test đối chứng trên staging, ghi thêm môi trường và kết quả đó; không xóa đi các giới hạn liên quan production.

### Bước 6 — Phân công và tái kiểm tra

Gắn owner, phương án khắc phục, commit sửa, regression test và lần re-scan. Với finding từ nhiều engine, có thể dùng cùng một hồ sơ lỗ hổng nhưng **giữ tham chiếu về từng detector** để so sánh chất lượng quét và tránh đếm trùng.

## 7. Ví dụ xuyên suốt: từ alert SQL injection tới kết luận

Giả sử một API Node.js sử dụng thư viện PostgreSQL `pg` và có đoạn mã sau. Đây là **fixture minh họa**, không phải kết quả quét thực tế của repository người học.

```javascript
function makeSql(accountId) {
  return "SELECT id, email FROM accounts WHERE id = " + accountId;
}

router.get("/accounts/:id", requireAuthenticated, async (req, res) => {
  const statement = makeSql(req.params.id);
  const result = await db.query(statement);
  return res.json(result.rows[0] ?? null);
});
```

### 7.1. Cảnh báo ban đầu

Giả sử một rule SAST tìm được đường dữ liệu:

```text
Source: req.params.id            (request path parameter)
    ↓ truyền đối số
Parameter: accountId
    ↓ nối với SQL literal
Return: makeSql(accountId)
    ↓ gán biến
Variable: statement
    ↓
Sink: db.query(statement)        (SQL text argument)
```

Đây là bằng chứng đáng quan tâm: nếu `db.query` thực sự diễn giải `statement` như câu SQL, input do client điều khiển ảnh hưởng tới **cú pháp câu truy vấn**.

### 7.2. Bảng tách bằng chứng và giả định

| Điều kiểm tra | Kết quả giả định trong bài tập | Trạng thái |
| --- | --- | --- |
| `req.params.id` đến từ request | Đã thấy tại route | **Verified in code** |
| `makeSql` nối `accountId` vào chuỗi SQL | Đã thấy thân hàm | **Verified in code** |
| `statement` đi vào đối số SQL text của `db.query` | Giả sử xác nhận API `pg` và wrapper không biến đổi | **Verified after library review** |
| Request đến được route nếu đã đăng nhập | Middleware yêu cầu xác thực | **Partially understood** |
| Route đang bật trên production | Chưa kiểm chứng deployment | **Unknown** |
| Có thể đọc dữ liệu khác hoặc thay đổi DB runtime | Chưa thử trong môi trường được phép | **Not tested** |
| Người gọi chỉ đọc được account của họ | Chưa thấy authorization theo account/tenant | **Separate authorization concern** |

Không nên cộng tất cả các dòng thành một tuyên bố “đã lấy được dữ liệu khách hàng”. Nhưng các dòng đầu **đủ cơ sở để ưu tiên sửa cách dựng câu SQL**, trong khi đồng thời rà soát phân quyền cho endpoint.

### 7.3. Cách sửa và bằng chứng đóng lỗi

Ví dụ thay bằng truy vấn tham số với `pg`:

```javascript
router.get("/accounts/:id", requireAuthenticated, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    return res.status(400).json({ error: "Invalid account ID" });
  }

  // Bắt buộc: kiểm tra quyền đọc account này theo người gọi/tenant.
  // Ví dụ cố ý lược bớt phần authorization cụ thể của sản phẩm.
  const result = await db.query(
    "SELECT id, email FROM accounts WHERE id = $1",
    [id]
  );
  return res.json(result.rows[0] ?? null);
});
```

Sau sửa, có thể xác minh:

1. SQL text là chuỗi cố định với placeholder `$1`;
2. dữ liệu request đi vào mảng tham số, không được nối vào SQL;
3. test chức năng với ID hợp lệ và ID không hợp lệ đạt;
4. rule SAST/report được quét lại trên **commit sửa lỗi**;
5. test phân quyền riêng xác nhận người gọi không đọc được account của chủ thể khác khi chính sách không cho phép.

**Không được kết luận “route hoàn toàn an toàn” chỉ vì đã sửa SQL injection.** SQL parameterization không giải quyết BOLA/IDOR, logic quyền, lỗi trả dữ liệu nhạy cảm hoặc mọi nguy cơ khác. Đây là lý do hồ sơ cần mô tả **phạm vi kết luận**.

### 7.4. Ví dụ một kết luận đạt yêu cầu

```text
Finding: SEC-2026-EXAMPLE-014 (minh họa)
Category: SQL injection risk from dynamic SQL construction
Affected: src/api/accounts.js, makeSql / GET /accounts/:id
Commit observed: <commit-identifier>
Evidence: req.params.id -> makeSql(accountId)
          -> SQL concatenation -> db.query(statement)
Control verified: requireAuthenticated; no SQL binding in original path
Conclusion: Confirmed unsafe SQL construction in source
Confidence: C3 for the code-level conclusion
Runtime exploitability: NOT TESTED
Severity/risk: requires separate assessment of asset, access and impact
Remediation: replace concatenation with parameterized pg query
Verification after fix: unit/integration test, SAST re-scan,
                        separate object-authorization test
```

Ở đây, các giá trị như ID và commit là **placeholder của bài học**, không phải phát hiện đã xảy ra. Người học phải điền dữ liệu thật từ artifact được phép đọc khi áp dụng.

## 8. Ví dụ cảnh báo sai và kết luận không đủ bằng chứng

### 8.1. False positive: rule không phân biệt tham số SQL

```javascript
async function findAccount(req, db) {
  return db.query(
    "SELECT id, email FROM accounts WHERE id = $1",
    [req.params.id]
  );
}
```

Một rule chỉ tìm “`req.params` đi tới `db.query`” có thể báo SQL injection. Nhưng với driver `pg`, dữ liệu đang ở **giá trị tham số** tách khỏi SQL text; nếu xác minh không có wrapper tự nối chuỗi lại, đây là căn cứ bác bỏ **giả thuyết SQL injection do nối input vào SQL tại vị trí này**.

Ví dụ ghi:

```text
Disposition: False positive for the specified SQL-injection rule.
Evidence: SQL text is constant with $1; request data passed in values[].
Library model: node-postgres parameter binding at this call site.
Scope: this query call only; other queries and authorization not assessed.
Action: refine sink model or suppress this instance with documented reason.
```

**Không ghi** “input đáng tin” vì `req.params.id` vẫn do người dùng điều khiển; chỉ có **cách dùng giá trị này trong SQL** đã được kiểm chứng là không tạo cú pháp SQL mới.

### 8.2. Needs review: wrapper chưa rõ

```javascript
const sql = queryBuilder.forAccount(req.params.id);
const rows = await dataSource.execute(sql);
```

Nếu chưa biết `queryBuilder.forAccount` có tạo SQL text động hay query object tham số hóa, và `dataSource.execute` diễn giải input thế nào, chưa đủ bằng chứng để kết luận **vulnerable** hay **false positive**.

Hồ sơ nên ghi:

```text
Disposition: Needs review
Confidence: C1
Known: request parameter is passed to queryBuilder.forAccount.
Unknown: queryBuilder output, execute contract, deployed route configuration.
Next action: inspect both implementations or their trusted library model;
             compare against a parameterized safe call.
Owner and target review: <assigned person / agreed date>
```

Điểm quan trọng là **ghi câu hỏi có thể hành động**, không để status “pending” tồn tại vô hạn mà không rõ cần kiểm tra điều gì.

### 8.3. False negative: kết quả quét rỗng nhưng mã chưa được bao phủ

Ví dụ Semgrep chỉ quét `frontend/` trong khi SQL query builder nằm ở `backend/src/`. Kết quả “0 alerts” phản ánh **phạm vi scanner**, không phản ánh trạng thái bảo mật của backend. Tương tự, CodeQL database có thể thiếu module do build/extraction thất bại, và ZAP có thể chưa đăng nhập nên chỉ thấy trang login.

Trong trường hợp này, kết luận chính xác là **analysis incomplete / coverage gap**, không phải một bản “false positive đã đóng”. Nên sửa phạm vi, chạy lại và lưu báo cáo xác nhận độ bao phủ.

## 9. Kiểm thử đối chứng: tránh kết luận từ triệu chứng mơ hồ

Một request trả HTTP `500`, một trang có dữ liệu bất thường hoặc một yêu cầu bị `403` chưa đủ để kết luận đúng loại lỗ hổng. **Đối chứng** giúp xác định hiện tượng do input/đường bảo mật, hay do fixture, permission, môi trường và sự cố khác.

### 9.1. Đối chứng cho truy cập vượt quyền (BOLA/IDOR)

Giả sử lab có:

| Chủ thể | Tenant | Tài nguyên được sở hữu | Quyền kỳ vọng |
| --- | --- | --- | --- |
| `alice` | `tenant-a` | `ORDER-A` | Đọc đơn của chính Alice |
| `bob` | `tenant-a` | `ORDER-B` | Không đọc đơn của Alice nếu policy không cho |
| `chloe` | `tenant-b` | `ORDER-C` | Không đọc đơn của tenant A |

Thứ tự thử:

1. Alice đăng nhập với tài khoản **test** và gọi `GET /orders/ORDER-A`: kỳ vọng được phép.
2. Bob sử dụng **cùng ID tồn tại** `ORDER-A`: kỳ vọng bị từ chối theo policy.
3. Chloe gọi cùng ID: kỳ vọng bị từ chối theo ranh giới tenant.
4. Tài khoản không đăng nhập gọi endpoint: kiểm tra cơ chế xác thực riêng.
5. Xem dữ liệu trước/sau và log audit trong lab, ghi response đã che thông tin nhạy cảm.

Nếu Bob nhận `404` còn Alice cũng nhận `404`, có thể ID/fixture đã sai. Khi đó **chưa có đối chứng dương tính** để xác nhận đúng đường kiểm thử. Khi Bob nhận `403` và Alice nhận `200` với đúng tài nguyên, ta có bằng chứng hỗ trợ **policy hoạt động như kỳ vọng ở ca thử đó**; chưa chứng minh mọi route đều không có BOLA.

### 9.2. Đối chứng cho XSS trong template

Nếu tên hiển thị chứa ký tự markup nhưng ứng dụng hiển thị nguyên văn và không tạo thêm DOM node, đó là bằng chứng cho **đường render cụ thể**. Tuy nhiên cần kiểm tra:

- server dùng template autoescape hay `th:utext`/raw HTML;
- dữ liệu được frontend xử lý tiếp bằng `textContent` hay `innerHTML`;
- Content-Type, view và phiên bản đang chạy;
- stored content có xuất hiện ở trang/role khác không.

Một kiểm thử HTML text không bảo đảm ngữ cảnh URL, HTML attribute hoặc inline JavaScript cũng đúng. Khi ghi confidence, hãy nêu rõ **ngữ cảnh đã xác minh**.

### 9.3. Kết quả của ZAP nên được hiểu thế nào?

OWASP ZAP có thể ghi lại HTTP request/response và alert theo những kiểm tra đã thực hiện. Bằng chứng DAST cần gắn với **endpoint, phiên đăng nhập, trạng thái dữ liệu, scope, thời điểm và loại scan**.

- **Passive scan** chủ yếu quan sát lưu lượng; không tự chứng minh mọi injection/XSS đã được thử.
- **Active scan** có thể gửi request làm đổi trạng thái hoặc tạo tải; chỉ chạy trên hệ thống **được phép** và môi trường có dữ liệu giả, giới hạn rõ.
- Một alert “possible” có thể cần kiểm tra lại trước khi chốt; một scan “0 alerts” có thể do chưa tới được đường có rủi ro.
- Không tự xác nhận lỗ hổng chỉ từ một response code hay một dấu hiệu ngẫu nhiên; cần đối chứng và lý giải cơ chế.

**Tuyệt đối không lưu token/cookie thật hoặc dữ liệu người dùng trong artifact để “tăng bằng chứng”.** Báo cáo tốt là bằng chứng **tối thiểu nhưng đủ kiểm chứng**, có quyền truy cập hạn chế.

## 10. Công cụ và định dạng kết quả: Semgrep, CodeQL, SARIF

### 10.1. Ghi nhận kết quả Semgrep

Ví dụ lệnh minh họa ở repo đã có rule nội bộ:

```bash
# Quét mã và lưu báo cáo JSON; chạy trong dự án thử hoặc CI được phép.
semgrep scan --config .semgrep/security.yml \
  --json --output reports/semgrep.json .
```

Cấu trúc chính xác của kết quả tùy phiên bản và chế độ scanner. Những thông tin người kiểm chứng cần trích gồm **rule ID, đường dẫn, vị trí, message, severity, phần source liên quan và metadata** nếu có. Với các rule chỉ đối chiếu cú pháp, báo cáo có thể **không chứa toàn bộ data-flow path**; phải rà code thủ công hoặc dùng kỹ thuật phân tích khác.

Khi CI dùng `--error` hoặc cơ chế gate khác, hãy tách **finding cần xử lý** khỏi **lỗi tool/rule download/parse**. Một exit code không thành công không nói rõ nguyên nhân nếu chưa đọc log và trạng thái run.

### 10.2. Ghi nhận kết quả CodeQL

CodeQL sử dụng database phân tích mã và các truy vấn cho từng ngôn ngữ, có thể xuất SARIF:

```bash
# Giả sử đã tạo database phù hợp; tên pack cần có trong môi trường.
codeql database analyze codeql-db codeql/javascript-queries \
  --format=sarif-latest \
  --output=reports/codeql.sarif
```

Khi đọc CodeQL, cần biết **database build/extractor**, query pack và các mô hình source/sink có đủ phù hợp cho framework không. Với một finding taint/path, lưu đường dữ liệu liên quan và ghi rõ những lời gọi/thư viện còn chưa được mô hình.

### 10.3. SARIF giúp trao đổi kết quả, không thay người đánh giá

**SARIF** (*Static Analysis Results Interchange Format*) giúp trao đổi phát hiện giữa công cụ và nền tảng quản lý mã. Một result có thể chứa rule ID, thông điệp, location và dữ liệu liên quan tới đường phân tích; cấu trúc trường và metadata phụ thuộc công cụ phát sinh.

Không giả định một trường như `level` hay `precision` **được mọi công cụ hiểu như cùng một confidence rubric của nhóm**. Khi tích hợp, nên giữ nguyên giá trị gốc từ tool và thêm **trường đánh giá nội bộ** riêng, có người xác minh và lý do. Việc upload SARIF lên nền tảng code scanning là thao tác **riêng** đòi hỏi cấu hình và quyền phù hợp, không phải kết quả tự động của lệnh tạo file.

### 10.4. Bảng nguồn bằng chứng và giới hạn

| Nguồn | Bằng chứng mạnh nhất thường cung cấp | Điều chưa thể tự kết luận |
| --- | --- | --- |
| Semgrep pattern | Mẫu cú pháp hoặc API nguy hiểm xuất hiện ở vị trí cụ thể | Data flow/runtime exploitability nếu rule không mô hình |
| Semgrep taint | Đường source–sink theo mô hình và chế độ hỗ trợ | Mọi lời gọi động, mọi sanitizer và mọi ngữ cảnh triển khai |
| CodeQL data flow | Liên kết dữ liệu qua biến/hàm, source/sink theo query | Tính đầy đủ của framework model và mọi điều kiện runtime |
| Rà code thủ công | Cách driver/wrapper, policy và logic nghiệp vụ thực sự được viết | Hành vi runtime nếu cấu hình/deployment khác mã |
| Unit/integration tests | Hành vi trên kịch bản, fixture và môi trường xác định | Mọi input, mọi role, mọi đường chạy |
| ZAP/API/browser test | Request/response, DOM hoặc tác động runtime trong scope | Những trang, trạng thái hoặc hệ thống chưa được kiểm thử |
| Log/audit được che dữ liệu | Dấu vết xử lý ở thời điểm và môi trường cụ thể | Một đường mã khác không được kích hoạt có an toàn không |

## 11. Mẫu hồ sơ finding có thể sao chép

Mẫu dưới đây phù hợp cho issue tracker, pull request review hoặc báo cáo nội bộ. Điền **thông tin có thật** và giữ những trường “chưa biết” thay vì tự bịa cho đầy mẫu.

```markdown
## Finding: <ID> — <tên vấn đề ngắn gọn>

**Trạng thái:** untriaged | needs review | confirmed | false positive
                | not applicable | accepted risk | fixed | verified
**Confidence (rubric nhóm):** C0 | C1 | C2 | C3
**Về kết luận nào:** <code-level / runtime / một đường xử lý cụ thể>
**Severity / priority:** <đánh giá riêng, có lý do>

### Phạm vi
- Repository / module / commit / build:
- Ngôn ngữ / framework / môi trường:
- Scanner, version, ruleset/query pack, rule ID:
- File:line hoặc permalink gắn commit:
- Ngày, người phân loại, người chịu trách nhiệm:

### Bằng chứng
1. Source và người có thể điều khiển dữ liệu:
2. Đường propagation (hàm, tham số, return, trạng thái):
3. Sink và ngữ cảnh/đối số chính xác:
4. Biện pháp bảo vệ đã kiểm tra và tác dụng:
5. Phạm vi/đường chưa kiểm tra:
6. Artifact tham chiếu, phân quyền truy cập, hash nếu cần:

### Kiểm chứng runtime (nếu có)
- Environment / artifact version / cấu hình liên quan:
- Test identities và fixture (không lưu secret):
- Các bước tái hiện có kiểm soát:
- Kết quả đối chứng dương tính / âm tính:
- Quan sát đã che dữ liệu và giới hạn:

### Kết luận
- Quan sát đã xác minh:
- Giả định còn mở:
- Kết luận trong phạm vi cụ thể:
- Vì sao confidence ở mức đã chọn:
- Phạm vi ảnh hưởng / mức ưu tiên / giả định rủi ro:

### Hành động và vòng đời
- Owner / sửa lỗi dự kiến / biện pháp giảm thiểu:
- Commit sửa:
- Test hồi quy:
- Kết quả re-scan / re-test / người xác nhận:
- Quyết định duyệt rủi ro hoặc ngoại lệ, nếu có:
```

**Không lưu token/password vào phần “bước tái hiện”.** Dùng tài khoản và dữ liệu giả, mô tả tên biến/role/fixture thay cho secret. Nếu ảnh chụp hay log cần quyền truy cập đặc biệt, ghi đường dẫn nội bộ và ACL thay vì sao chép nguyên nội dung vào ticket.

### 11.1. Viết một câu kết luận có thể kiểm tra

Mẫu câu:

> “Trên **[commit/build]**, tại **[file/hàm/route]**, dữ liệu **[source]** do **[chủ thể]** điều khiển đi qua **[các bước]** tới **[sink và ngữ cảnh]**. **[Biện pháp]** đã/không được xác nhận có hiệu lực. Kết luận **[điểm yếu/hành vi]** trong **[phạm vi]** với confidence **[mức]**, dựa trên **[bằng chứng]**. Chưa kiểm tra **[giới hạn]**; bước tiếp theo **[hành động]**.”

Một câu như vậy thường hữu ích hơn “High vulnerability — please fix ASAP” vì chỉ ra chính xác **điều gì cần sửa và điều gì còn chưa biết**.

## 12. Quản lý vòng đời finding: không đánh đồng các trạng thái

| Trạng thái | Ý nghĩa | Yêu cầu trước khi chuyển trạng thái |
| --- | --- | --- |
| **Untriaged** | Kết quả công cụ mới, chưa xác minh | Gán chủ sở hữu và phạm vi kiểm tra |
| **Needs review / suspected** | Có tín hiệu nhưng thiếu dữ kiện quyết định | Ghi câu hỏi còn mở, người phụ trách và thời hạn |
| **Confirmed** | Đủ bằng chứng cho **kết luận cụ thể** | Đính kèm bằng chứng, confidence và giới hạn |
| **False positive** | Giả thuyết do rule báo **không đúng** ở vị trí đã xét | Chỉ ra cơ chế bảo vệ/luồng mã thực tế bác bỏ giả thuyết |
| **Not applicable** | Finding không thuộc bản build/phạm vi cần đánh giá | Xác minh commit, module, feature/deployment và giải thích |
| **Accepted risk** | Điểm yếu có thật hoặc chưa loại trừ, nhưng được duyệt chấp nhận tạm thời | Chủ sở hữu rủi ro, biện pháp bù, thời hạn và phê duyệt |
| **Fixed** | Có thay đổi mã/cấu hình dự kiến xử lý nguyên nhân | Liên kết commit, mô tả sửa và test bổ sung |
| **Verified** | Đã kiểm tra lại đúng bản sửa và kịch bản liên quan | Re-scan, test hồi quy/DAST khi phù hợp, bằng chứng sau sửa |
| **Analysis incomplete** | Công cụ không phân tích đủ mã/phạm vi | Khắc phục scan, parser/extractor hoặc quyền và chạy lại |

**Accepted risk không phải false positive.** Một lỗi đã biết được chấp nhận trong thời hạn nhất định vẫn là rủi ro; việc ẩn nó khỏi dashboard không làm nó biến mất. Cũng không nên đổi trạng thái thẳng từ “đã sửa code” sang “đã xác minh” nếu chưa chạy kiểm thử lại.

### 12.1. Loại trùng finding và giữ lịch sử

Semgrep và CodeQL có thể phát hiện **cùng một nguyên nhân gốc** với hai rule ID và hai vị trí report khác nhau. Có thể gộp chúng thành **một vấn đề cần sửa**, nhưng vẫn lưu từng detector, đường bằng chứng và lần quét.

Đừng gộp mọi cảnh báo vào một issue chỉ vì cùng loại CWE, ví dụ nhiều chỗ dùng HTML raw có nguồn/sink và owner khác nhau. Khi mã thay đổi, path/line có thể di chuyển; dùng commit, biểu thức, hàm, sink và fingerprint do nền tảng cung cấp (khi có) để hỗ trợ theo dõi, nhưng vẫn cho phép người rà soát kiểm tra lại việc trùng/khác nhau.

### 12.2. Lưu bằng chứng có bảo mật và thời hạn

Báo cáo bảo mật có thể tiết lộ đường source, nội bộ API, cấu trúc database, đoạn mã nhạy cảm hoặc dữ liệu từ response. Cần:

- giới hạn quyền xem artifact, issue, SARIF và log theo vai trò;
- che hoặc loại bỏ token, cookie, PII, API key, header xác thực, dữ liệu khách hàng;
- sử dụng dữ liệu giả có thể tái tạo để giảm nhu cầu lưu dữ liệu thật;
- giữ commit/ruleset/environment và hash artifact khi cần chứng minh không bị sửa;
- đặt thời hạn lưu và cơ chế xóa phù hợp chính sách nội bộ;
- ghi nhận ai thay đổi kết luận, confidence hoặc risk acceptance, kèm lý do.

Một bằng chứng **có thể truy vết** không đòi hỏi phải được công bố rộng rãi. Chỉ cần người được ủy quyền có thể tiếp cận và kiểm tra lại theo quy trình.

## 13. Tích hợp kiểm chứng finding vào CI/CD

Mục tiêu pipeline không phải làm cho dashboard luôn bằng không, mà là **biết cái gì đã được kiểm tra, phát hiện có căn cứ, và ai chịu trách nhiệm hành động**.

```mermaid
flowchart TD
    PR[PR / commit xác định] --> SCAN[Semgrep + CodeQL]
    SCAN --> HEALTH{Quét đủ phạm vi và không lỗi?}
    HEALTH -->|Không| INC[Analysis incomplete: sửa CI]
    HEALTH -->|Có| NORMALIZE[Chuẩn hóa report, giữ raw evidence]
    NORMALIZE --> DIFF[So sánh với baseline và lịch sử đã duyệt]
    DIFF --> TRIAGE[Phân loại finding mới và confidence]
    TRIAGE --> GATE{Có vi phạm chính sách gate?}
    GATE -->|Có| FIX[Phân công sửa và thêm test hồi quy]
    GATE -->|Không| STAGING[Triển khai cùng commit tới staging được phép]
    FIX --> PR
    STAGING --> DAST[API / ZAP / browser tests nếu phù hợp]
    DAST --> REVIEW[Xác minh hành vi, phạm vi và kết luận]
    REVIEW --> ARCHIVE[Lưu bằng chứng, owner và trạng thái]
```

### 13.1. Những nguyên tắc cho gate

1. **Analysis incomplete là lỗi quy trình**, không phải “không có lỗ hổng”. Có thể chặn PR nếu phần mã trọng yếu chưa được quét.
2. Chặn theo **finding mới được xác nhận** hoặc policy đã được định nghĩa cho nhóm rule có độ tin cậy cao. Một quy tắc cú pháp thử nghiệm có nhiều false positive nên yêu cầu rà soát chứ không nhất thiết chặn mọi PR.
3. **Không nhầm severity của tool với confidence của người rà soát.** Policy có thể cân nhắc cả hai, nhưng cần lưu riêng.
4. Với nghi vấn tác động lớn mà chưa đủ bằng chứng, dùng trạng thái **needs review có owner và thời hạn**, thay vì tự chấp nhận rủi ro hoặc xóa kết quả.
5. Với finding đã sửa, cần **re-scan và kiểm thử hồi quy**; với trường hợp phụ thuộc runtime, thêm API/DAST theo scope được phép.
6. Cho phép ngoại lệ theo quy trình được duyệt với **lý do, người phê duyệt, thời hạn và điều kiện tái xem xét**.
7. Báo cáo chất lượng nên ghi cả **coverage**, test failures, số finding theo trạng thái và thời gian xử lý; chỉ số “0 alerts” không đủ.

### 13.2. Mẫu bảng bàn giao giữa scanner và người rà soát

| Finding ID | Rule | Confidence ban đầu | Reviewer status | Evidence thiếu | Hành động |
| --- | --- | --- | --- | --- | --- |
| `F-101` | SQL source→sink | C2 | Needs review | Driver/wrapper và deploy route | Review code, xác nhận API |
| `F-102` | Raw HTML output | C3 về code sink | Confirmed code-level | Runtime/role chưa thử | Sửa template, MockMvc test |
| `F-103` | Generic query input | C1 | False positive sau kiểm tra | Không; đã thấy bind parameter | Tinh chỉnh rule, lưu lý do |
| `F-104` | Potential BOLA | C1 | Needs review | Không có fixture A/B | Tạo dữ liệu giả, test quyền |
| `F-105` | Scanner skipped files | Không áp dụng | Analysis incomplete | Module backend không được quét | Sửa path và chạy lại |

**Đây là bảng giả định để minh họa**, không phải kết quả quét nào đã diễn ra. Ưu điểm của bảng là mỗi dòng có **hành động rõ**, không chỉ một mức “High/Low” thiếu ngữ cảnh.

### 13.3. Báo cáo quản trị chất lượng kết luận

Một nhóm có thể theo dõi:

- **Coverage:** tỷ lệ thành phần trọng yếu được phân tích thành công, các ngôn ngữ và rule áp dụng;
- **Triage completeness:** tỷ lệ finding đã có source/sink, confidence, trạng thái, owner và lý do;
- **Confirmed findings:** số vấn đề đã được chứng minh trong phạm vi xác định, phân theo hậu quả và tài sản;
- **False-positive feedback:** nguyên nhân lặp lại để cải thiện rule/model;
- **Retest status:** số finding `fixed` nhưng chưa `verified`;
- **Time to review/fix:** thời gian phản hồi và sửa theo chính sách;
- **Coverage gaps / runtime assumptions:** những phần chưa thể xác minh bởi SAST/DAST hiện tại.

Không biến các chỉ số thành động cơ **tắt rule hoặc thu hẹp scope để đẹp dashboard**. Kết quả quét cần phản ánh trạng thái kiểm soát thật, kể cả phần còn chưa biết.

## 14. Bài tập thực hành: phân loại bốn hồ sơ

Đọc tình huống và xác định: (1) kết luận nào đã có bằng chứng, (2) confidence nào hợp lý theo rubric C0–C3, (3) bước tiếp theo, (4) điều gì không nên tuyên bố.

### Tình huống A — SQL text qua helper

```javascript
function buildQuery(id) {
  return "SELECT * FROM accounts WHERE id = " + id;
}

function getAccount(req, db) {
  return db.query(buildQuery(req.params.id));
}
```

Chỉ biết code như trên, chưa rõ driver và route thực tế đã được triển khai.

**Đáp án tham khảo:** có thể xác minh phép nối source vào chuỗi có hình dạng SQL, nhưng cần xác nhận `db.query` là sink diễn giải raw SQL và việc route được gọi. Confidence **C2** cho giả thuyết SQL injection dựa trên mã hiện tại; có thể đạt **C3 về phép nối SQL trong source** vì điều đó trực tiếp nhìn thấy. Không khẳng định đã khai thác production. Bước tiếp theo: đọc wrapper/driver, sửa sang parameter binding và thêm test.

### Tình huống B — XSS qua template

```java
model.addAttribute("displayName", req.getParameter("name"));
```

```html
<span th:text="${displayName}">Name</span>
```

Rule SAST báo “input from request reaches template — high severity”.

**Đáp án tham khảo:** cần xác minh template engine/phiên bản và ngữ cảnh text; với `th:text` của Thymeleaf, dữ liệu được escape khi đưa vào HTML text. Đây là **bằng chứng bác bỏ giả thuyết raw HTML XSS tại sink cụ thể** nếu không có xử lý khác sau đó. Có thể ghi false positive cho rule quá rộng với confidence **C3 về nhận định hẹp**, nhưng không kết luận toàn ứng dụng không có XSS.

### Tình huống C — Scanner không có alert

Semgrep chạy `semgrep scan --config ... frontend/` và trả không có finding. CodeQL bị lỗi build phần backend. Người phụ trách ghi “Full application secure”.

**Đáp án tham khảo:** kết luận không hợp lệ. Backend chưa được Semgrep quét và CodeQL chưa trích xuất thành công; phải ghi **analysis incomplete/coverage gap**, sửa cấu hình, chạy lại và đánh giá các loại kiểm thử khác. “Không có alert ở phần frontend đã quét” khác “ứng dụng an toàn”.

### Tình huống D — Nghi ngờ BOLA

Kiểm thử viên dùng tài khoản Bob yêu cầu `GET /orders/ORDER-A` và nhận `404`; không có dữ liệu về `ORDER-A` có tồn tại không, Alice có đọc được không, policy có cho Bob đọc không.

**Đáp án tham khảo:** chưa thể khẳng định **đã từ chối đúng** hoặc **đã có lỗ hổng**. Cần fixture thật sự tồn tại, test Alice đọc thành công, test Bob/tenant khác đọc cùng ID và đối chiếu response theo policy. Giữ trạng thái **needs review / not tested đầy đủ**, confidence C1 đối với kết luận phân quyền. Không biến một `404` thành bằng chứng mọi đối tượng đều an toàn.

### 14.1. Tự viết một hồ sơ bằng chứng ngắn

Chọn một tình huống trên rồi điền:

```text
Claim đang kiểm tra:
Observations (chỉ sự kiện nhìn thấy):
Assumptions verified:
Assumptions unresolved:
Source / sink / control:
Conclusion (giới hạn trong phạm vi):
Confidence và lý do:
Severity/priority (đánh giá riêng):
Next evidence needed:
Owner / retest:
```

Mục tiêu của bài tập không phải đoán “High/Low” nhanh nhất, mà là **trình bày đường lập luận để người khác phản biện được**.

## 15. Checklist trước khi đóng hoặc phê duyệt một finding SAST

- [ ] Đã ghi **commit/build, scanner version, ruleset/query pack và phạm vi quét**?
- [ ] Đã phân biệt **finding của công cụ** với **kết luận do người rà soát xác minh**?
- [ ] Source có thật sự không tin cậy và thuộc quyền điều khiển của chủ thể nào?
- [ ] Đường dữ liệu gồm những biến, lời gọi, tham số, giá trị trả về hoặc trạng thái nào?
- [ ] Sink có **ngữ nghĩa thật** nào: SQL text, bind parameter, HTML, DOM, file, command, API quyền?
- [ ] Biện pháp xử lý như parameterization, output encoding, sanitizer hoặc authorization có **đúng ngữ cảnh** không?
- [ ] Có tình huống nào công cụ bỏ sót vì parser, extractor, framework wrapper hoặc ngôn ngữ khác?
- [ ] Đã ghi rõ điều **được xác minh** và điều **chưa thể xác minh** ở runtime?
- [ ] Confidence có **lý do theo rubric**; severity và risk priority có được đánh giá **riêng** không?
- [ ] Với DAST/API, đã dùng **môi trường được phép, dữ liệu giả và test đối chứng**?
- [ ] Đã che token, cookie, PII và bảo vệ quyền đọc artifact/báo cáo?
- [ ] False positive có bằng chứng bác bỏ **giả thuyết cụ thể**, không chỉ nhãn “safe”?
- [ ] Finding bị bỏ qua/not applicable/accepted risk có owner, lý do và thời hạn xem xét?
- [ ] Finding đã sửa có **commit, test hồi quy, re-scan/re-test và người xác nhận**?
- [ ] Báo cáo có đủ thông tin để **một người khác tái kiểm tra mà không phải đoán**?
- [ ] Có chỗ nào dùng “0 alerts” làm kết luận an toàn dù scan chưa đủ scope?

**Ghi nhớ:** một kết luận bảo mật tốt không chỉ nói **“có lỗ hổng hay không”**, mà còn nêu **“đã thấy gì, chứng minh được đến đâu, tin cậy ở mức nào, còn thiếu gì và cần làm gì tiếp theo”**. Semgrep, CodeQL và ZAP cung cấp các loại bằng chứng khác nhau; người kiểm chứng phải đặt chúng vào cùng một hồ sơ có commit, nguồn–đích, điều kiện, giới hạn và phép thử đối chứng. Khi **confidence, severity và coverage được tách biệt**, nhóm có thể xử lý cảnh báo sai công bằng, tránh bỏ sót nguy cơ và đưa các kết quả SAST/DAST vào CI/CD một cách có trách nhiệm.
