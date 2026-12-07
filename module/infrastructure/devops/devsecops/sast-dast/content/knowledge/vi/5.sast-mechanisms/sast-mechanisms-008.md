# Độ nhạy theo đường đi, ngữ cảnh và trường dữ liệu

Khi một công cụ SAST phát hiện dữ liệu người dùng đi tới một hàm nguy hiểm, câu hỏi tiếp theo thường là: **luồng dữ liệu ấy có thực sự xảy ra không?** Câu trả lời phụ thuộc vào mức độ chính xác của mô hình phân tích tĩnh. Ba khái niệm quan trọng là **độ nhạy theo đường đi (path sensitivity)**, **độ nhạy theo ngữ cảnh gọi hàm (context sensitivity)** và **độ nhạy theo trường dữ liệu (field sensitivity)**.

Trong mô-đun **DEVSECOPS_SAST_DAST**, chúng ta học cách phân biệt SAST với DAST, lựa chọn kỹ thuật theo rủi ro, đọc bằng chứng và xử lý cảnh báo sai, rồi tích hợp Semgrep, CodeQL và OWASP ZAP vào CI/CD. Bài này thuộc chương **Cơ chế SAST**: giúp bạn hiểu vì sao một truy vấn phân tích có thể báo một đường đi không thể xảy ra hoặc bỏ sót một đường đi nguy hiểm, đồng thời biết cách xác minh bằng mã nguồn và phép thử trên ứng dụng đang chạy.

Sau bài học, bạn có thể:

- Giải thích riêng biệt ba chiều path-sensitive, context-sensitive và field-sensitive.
- Phân biệt chúng với **flow sensitivity**, **interprocedural analysis**, **taint tracking** và các đường đi hiển thị trong báo cáo CodeQL.
- Phân tích ví dụ có nhánh điều kiện, hàm được gọi từ nhiều vị trí và object chứa trường an toàn lẫn trường không đáng tin.
- Nhận diện nguyên nhân thường gây **false positive** và **false negative** từ các phép xấp xỉ phân tích.
- Đánh giá finding từ Semgrep, CodeQL, xác minh bằng test phù hợp, rồi tổ chức kiểm tra hiệu quả trong CI/CD.

## 1. Nền tảng: SAST mô hình hóa điều gì?

**SAST (Static Application Security Testing)** phân tích mã nguồn hoặc hiện vật chương trình mà không cần vận hành toàn bộ ứng dụng để quan sát phản hồi như DAST. Nhiều công cụ SAST khai thác cấu trúc cú pháp, đồ thị điều khiển, đồ thị gọi hàm và **phân tích luồng dữ liệu (data-flow analysis)** để nhận diện những hành vi có thể rủi ro.

Trong kiểm tra injection hoặc XSS, cách diễn giải phổ biến là **taint analysis**: theo dõi ảnh hưởng của nguồn dữ liệu chưa đáng tin đến một điểm tiêu thụ có thể nguy hiểm.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Source** | Nguồn dữ liệu người khác có thể kiểm soát hoặc chưa được tin cậy | Request query/body, cookie, message từ bên ngoài |
| **Propagation / flow step** | Phép gán, truyền tham số, gọi hàm, ghép chuỗi hoặc thao tác giữ/lan truyền ảnh hưởng dữ liệu | Biến a truyền sang b, trả về từ helper, ghi thuộc tính object |
| **Sink** | Thao tác có thể nguy hiểm nếu dữ liệu chưa được xử lý đúng | Tạo câu SQL, render HTML không escape, thực thi lệnh hệ thống |
| **Sanitizer / barrier** | Xử lý hoặc kiểm tra loại bỏ rủi ro **cho một loại sink và ngữ cảnh cụ thể** | Escape đầu ra HTML đúng ngữ cảnh, truy vấn SQL có tham số |
| **Guard** | Điều kiện quyết định nhánh chứa sink có thể được đi tới hay không | Kiểm giá trị, kiểm role, return sớm khi dữ liệu không hợp lệ |
| **Finding** | Cảnh báo công cụ suy ra một vi phạm quy tắc hoặc luồng đáng ngờ | Source có khả năng đi tới sink mà chưa có rào chắn được nhận diện |

Khái niệm **tainted** ở đây không đồng nghĩa dữ liệu đã chứa payload tấn công. Nó nghĩa là dữ liệu *có thể* bị một thực thể không được tin cậy điều khiển.

Ví dụ JavaScript trên server:

~~~javascript
function findUser(req, db) {
  const name = req.query.name; // Source: query parameter
  const sql = "SELECT * FROM users WHERE name = '" + name + "'";
  return db.query(sql); // Sink: câu truy vấn ghép chuỗi
}
~~~

Mã trên minh họa nguy cơ SQL injection nếu API truy vấn thực thi SQL đã ghép từ đầu vào. Biện pháp phù hợp thường là **câu truy vấn có tham số** tại driver/ORM được sử dụng, không phải tìm cách xóa một vài ký tự đặc biệt theo cảm tính.

Trong phân tích tĩnh, công cụ xây dựng một mô hình trừu tượng về các giá trị và khả năng truyền dữ liệu. Mô hình có thể cố ý bảo thủ để không bỏ sót rủi ro, nên đôi khi chấp nhận nhiều **đường đi có thể xảy ra theo mô hình nhưng không xảy ra khi chạy thật**.

### 1.1. Đồ thị luồng dữ liệu và đồ thị điều khiển

Hai loại đồ thị thường được dùng cùng nhau:

- **Control-flow graph (CFG):** diễn tả các lệnh và nhánh chương trình có thể thực thi tiếp theo.
- **Data-flow graph:** diễn tả giá trị hoặc ảnh hưởng dữ liệu có thể truyền giữa các biểu thức, biến, tham số, trường object và hàm.

~~~mermaid
flowchart LR
    S["Source: request.query"] --> A["Gán vào biến"]
    A --> B["Truyền qua helper"]
    B --> C["Ghi / đọc field"]
    C --> D{"Có nhánh dẫn tới sink?"}
    D -- "Có thể" --> E["Sink: HTML / SQL / shell"]
    D -- "Không thể" --> F["Không có luồng khai thác ở nhánh này"]
~~~

Một đồ thị có cạnh nối source đến sink **chưa tự chứng minh** rằng mọi điều kiện nhánh đều tương thích. Đó là lý do path sensitivity quan trọng.

### 1.2. Ba chiều độ nhạy là ba câu hỏi khác nhau

| Chiều phân tích | Câu hỏi chính | Nếu phân tích không đủ nhạy |
|---|---|---|
| **Path sensitivity** | Các điều kiện của những nhánh đi tới sink có thể đồng thời đúng không? | Ghép nhầm các nhánh loại trừ nhau thành một luồng khả thi |
| **Context sensitivity** | Giá trị này thuộc **lần gọi/call site** nào của hàm? | Trộn đầu vào và đầu ra từ các lần gọi khác nhau |
| **Field sensitivity** | Dữ liệu ảnh hưởng **trường nào** của object/record? | Coi cả object bị nhiễm khi chỉ một trường bị ảnh hưởng |

Ba chiều có thể xuất hiện độc lập hoặc phối hợp trong cùng một engine. Một công cụ có khả năng phân tích giữa các hàm **không đương nhiên** phân biệt chính xác mọi ngữ cảnh gọi, nhánh điều kiện hoặc trường object.

## 2. Độ nhạy theo đường đi (path sensitivity)

**Path-sensitive analysis** dùng thông tin điều kiện để phân biệt các đường thực thi qua các nhánh. Mục tiêu là tránh kết luận có lỗ hổng từ một chuỗi lệnh mà điều kiện thực tế khiến chuỗi ấy **không thể được thực hiện trong cùng một lần chạy**.

### 2.1. Ví dụ: hai nhánh loại trừ nhau

Xét đoạn JavaScript chạy trong trình duyệt:

~~~javascript
const params = new URLSearchParams(window.location.search);
const mode = params.get("mode");

let title;
if (mode === "fixed") {
  title = "Thông báo hệ thống"; // Giá trị hằng, đáng tin trong ví dụ
} else {
  title = params.get("title");  // Giá trị do URL điều khiển
}

if (mode === "fixed") {
  document.getElementById("headline").innerHTML = title;
}
~~~

Ở đây có hai đường đáng chú ý:

| Điều kiện | Giá trị của title | Có tới innerHTML không? | Đánh giá theo ví dụ |
|---|---|---|---|
| mode = fixed | Chuỗi hằng | Có | Không có luồng từ query title tới sink |
| mode khác fixed | Query title | Không | Dữ liệu chưa tin cậy không tới sink này |

Một phép phân tích **ít nhạy theo đường đi** có thể tính giá trị của title ở điểm hợp nhánh (join point) là “chuỗi hằng **hoặc** dữ liệu từ query”. Sau đó nó thấy **innerHTML = title** và báo một luồng XSS tiềm năng, vì không giữ được quan hệ giữa giá trị title và điều kiện **mode === "fixed"**.

Phân tích path-sensitive nhận ra:

- Nhánh gán giá trị do người dùng điều khiển yêu cầu **mode khác fixed**.
- Nhánh thực hiện sink yêu cầu **mode bằng fixed**.
- Hai điều kiện này không thể cùng đúng trong một lần thực thi thông thường.

Vì vậy, riêng đoạn code và giả định đã nêu, **không có đường từ query title tới innerHTML**; cảnh báo dựa trên phép ghép hai nhánh là ứng viên **false positive**.

**Lưu ý kỹ thuật và bảo trì:** dùng **textContent** thay **innerHTML** vẫn phù hợp hơn nếu chỉ cần hiển thị văn bản. Một thay đổi nhỏ ở điều kiện hoặc logic gán có thể biến mã vốn an toàn trong ví dụ thành rủi ro thật.

### 2.2. Biểu diễn theo điều kiện đường đi

Với chương trình ví dụ, đường đi đáng ngờ cần đồng thời:

~~~text
mode != "fixed"    // để title nhận dữ liệu từ URL
AND
mode == "fixed"    // để chạy câu lệnh innerHTML = title
~~~

Biểu thức trên **mâu thuẫn**. Một số kỹ thuật có thể dùng symbolic execution, constraint solving hoặc mô hình logic khác để bác bỏ đường đi không khả thi. Các bộ phân tích thực tế thường kết hợp nhiều phép xấp xỉ và giới hạn thời gian; **path-sensitive không có nghĩa giải được chính xác mọi điều kiện của mọi chương trình**.

### 2.3. Trường hợp nhánh tương thích: không được bỏ cảnh báo

Thay đổi điều kiện ở đoạn cuối:

~~~javascript
if (mode !== "fixed") {
  document.getElementById("headline").innerHTML = title;
}
~~~

Khi **mode khác fixed**, title lấy từ query và được đưa vào **innerHTML**. Đây là đường đi có thể xảy ra theo logic ví dụ; nếu không có bảo vệ thích hợp, cần điều tra XSS.

**Bài học:** độ nhạy theo đường đi giúp giảm cảnh báo sai khi các điều kiện không tương thích, nhưng không nên dùng để “chứng minh an toàn” nếu còn động thái qua callback, concurrency, alias, framework hoặc các nhánh chưa được mô hình hóa.

### 2.4. Guard và sanitizer không phải một

Xét hàm backend:

~~~javascript
function handle(req, res) {
  const name = req.query.name;
  if (typeof name !== "string" || name.length > 40) {
    return res.status(400).end();
  }
  res.send("<h1>" + name + "</h1>");
}
~~~

Guard kiểm **kiểu** và **độ dài** nhưng **không bảo đảm an toàn HTML**. Phân tích path-sensitive có thể chứng minh sink chỉ được đi tới khi name là chuỗi ngắn; nó **không được** coi điều đó tương đương với escape HTML đúng ngữ cảnh.

Một barrier có ý nghĩa chỉ khi nó loại bỏ nguy cơ đối với loại sink đang xét. Ví dụ SQL parameterization giúp chống SQL injection theo cách truy vấn được xây dựng, nhưng không tự biến cùng giá trị thành an toàn khi chèn vào HTML; escape HTML text cũng không phải sanitizer chung cho SQL, đường dẫn file hoặc lệnh shell.

### 2.5. Vì sao không thể giữ mọi đường đi?

Nếu một hàm có nhiều điều kiện độc lập, số đường đi lý thuyết có thể tăng rất nhanh. Với n điều kiện nhị phân độc lập, có thể có tới **2^n tổ hợp**. Các vòng lặp, đệ quy, thao tác bất đồng bộ và tương tác với thư viện khiến việc theo hết các đường đi còn tốn kém hơn.

Các engine thường dùng giới hạn độ sâu, gộp trạng thái, tóm tắt hàm hoặc xấp xỉ để giữ thời gian phân tích thực tế. Điều này là **đánh đổi hiệu năng–độ chính xác**, không phải mặc định một công cụ có thuật toán path-sensitive sẽ báo chính xác 100%.

## 3. Độ nhạy theo ngữ cảnh (context sensitivity)

Trong phân tích tĩnh, **context sensitivity** chủ yếu nói về **ngữ cảnh của một lần gọi hàm**: cùng một hàm được gọi từ đâu, với đầu vào nào, ở chuỗi lời gọi nào. Đây **không phải** “ngữ cảnh HTTP” như cookie, người dùng đang đăng nhập hoặc đường dẫn URL, dù các yếu tố HTTP có thể được mô hình hóa dưới dạng dữ liệu.

### 3.1. Ví dụ: một helper, hai lần gọi khác nhau

~~~javascript
function passthrough(value) {
  return value;
}

function handle(req, res) {
  const untrusted = passthrough(req.query.title);
  const trusted = passthrough("Thông báo hệ thống");

  // Ứng dụng chỉ dùng kết quả từ lời gọi thứ hai.
  res.send("<h1>" + trusted + "</h1>");
}
~~~

Hàm **passthrough** được gọi hai lần:

- Lần A nhận dữ liệu từ query; giá trị trả về **untrusted**.
- Lần B nhận chuỗi hằng; giá trị trả về **trusted**.

Một phân tích **context-insensitive quá thô** có thể mô tả **mọi kết quả trả về của passthrough** dưới cùng một giá trị trừu tượng. Vì từng có dữ liệu từ query đi qua hàm, nó suy ra biến **trusted** cũng có thể bị nhiễm và báo rủi ro ở **res.send**.

Một phân tích **context-sensitive** có thể giữ mối quan hệ giữa các lời gọi: kết quả trả về cho lần A tương ứng đầu vào A; kết quả cho lần B tương ứng đầu vào B. Trong ví dụ, sink chỉ dùng kết quả B nên **không có source từ query đi tới sink**.

| Ngữ cảnh gọi | Đầu vào passthrough | Đầu ra | Sink dùng? |
|---|---|---|---|
| Call site A | req.query.title | Có thể không đáng tin | Không |
| Call site B | Chuỗi hằng | Chuỗi hằng | Có |

Ngược lại, nếu đổi thành **res.send("<h1>" + untrusted + "</h1>")**, luồng đáng ngờ thực sự xuất hiện và không nên bị bỏ qua.

### 3.2. Interprocedural khác context-sensitive thế nào?

**Interprocedural analysis** có khả năng theo dõi luồng qua ranh giới các hàm. **Context-sensitive analysis** tinh chỉnh việc theo dõi đó để phân biệt các hoàn cảnh gọi khác nhau.

Một engine có thể:

1. Chỉ phân tích trong cùng một hàm (**intraprocedural**): bỏ qua hoặc xấp xỉ lời gọi helper.
2. Phân tích liên hàm nhưng **context-insensitive**: theo qua helper song có thể trộn kết quả nhiều call site.
3. Phân tích liên hàm có **context sensitivity**: giữ thông tin call site hoặc chuỗi lời gọi ở một mức độ nhất định.

**Có phân tích xuyên hàm không đồng nghĩa có context sensitivity vô hạn.** Một engine có thể phân biệt một vị trí gọi nhưng gộp sau hai hoặc ba cấp, hoặc chỉ áp dụng với các lời gọi không mang tính động.

### 3.3. Các cách giới hạn ngữ cảnh

Một vài cách tiếp cận trong nghiên cứu/phân tích chương trình:

- **Call-site sensitivity:** phân tích một hàm theo nơi được gọi.
- **Call-string sensitivity:** theo chuỗi một số lời gọi gần nhất, đôi khi biểu diễn là **k-call-site** hoặc **k-CFA** tùy mô hình.
- **Object sensitivity:** ở các hệ hướng đối tượng, phân biệt theo đối tượng nhận lời gọi hoặc ngữ cảnh cấp phát.
- **Function summary:** lưu quan hệ đầu vào–đầu ra để dùng lại ở nhiều call site, cố gắng tránh trộn những lời gọi không liên quan.

Không nên tự suy từ tên tính năng thương mại rằng một engine dùng chính xác biến thể thuật toán trên, hoặc mặc định mọi ngôn ngữ được phân tích như nhau. Cần xem tài liệu **phiên bản, engine, rule và mô hình thư viện**.

### 3.4. Callback, interface và dynamic dispatch

Trong JavaScript/TypeScript, Java, C# hoặc các hệ tương tự, tên hàm có thể không chỉ tới một triển khai cố định tại thời điểm phân tích:

~~~javascript
function transform(value, fn) {
  return fn(value);
}

const a = transform(req.query.title, value => value);
const b = transform("Hello", value => value.toUpperCase());
~~~

Để biết kết quả, phân tích cần xác định **fn thực sự trỏ đến callback nào ở mỗi call site**. Nếu gộp tất cả callback, có thể tạo luồng giả; nếu bỏ qua callback động, có thể bỏ sót luồng thật.

Lỗi tương tự xảy ra với polymorphism, reflection, dependency injection hoặc thư viện không có mã nguồn/mô hình. Vì vậy triage phải kiểm lời gọi thực tế, không chỉ nhìn thấy tên hàm trong đường đi.

## 4. Độ nhạy theo trường dữ liệu (field sensitivity)

**Field-sensitive analysis** phân biệt **các thuộc tính hoặc trường của một object, record hay cấu trúc dữ liệu**. Câu hỏi là: đầu vào không đáng tin chảy vào **record.fieldA** có làm **record.fieldB** bị coi là không đáng tin không?

### 4.1. Ví dụ: object có hai field khác nhau

~~~javascript
function renderCard(req, element) {
  const card = {
    trustedTitle: "Thông báo",
    submittedTitle: req.query.title
  };

  element.innerHTML = card.trustedTitle;
}
~~~

Dữ liệu từ request nằm ở **card.submittedTitle**, trong khi sink đọc **card.trustedTitle** là hằng số. Với mô hình **field-sensitive**, hai trường được theo dõi riêng và không có luồng từ req.query.title tới innerHTML trong ví dụ.

Một mô hình **field-insensitive** có thể gộp tất cả field vào trạng thái trừu tượng “object card có dữ liệu tainted”, rồi báo cảnh báo sai khi đọc **card.trustedTitle**.

Nếu thay thành:

~~~javascript
element.innerHTML = card.submittedTitle;
~~~

dữ liệu không đáng tin thật sự đi vào sink; **field sensitivity phải giữ được luồng này**. Biện pháp phù hợp cho nội dung chỉ hiển thị văn bản là **element.textContent = card.submittedTitle**, hoặc sử dụng cơ chế encode/sanitize đúng ngữ cảnh khi thực sự cần HTML.

### 4.2. Đường truy cập tới trường (access path)

Object có thể lồng nhiều lớp:

~~~javascript
const documentModel = {
  owner: {
    publicName: req.query.displayName,
    role: "viewer"
  },
  report: {
    template: "default"
  }
};
~~~

Một phân tích đủ chính xác có thể phân biệt các **access path**:

- **documentModel.owner.publicName** có dữ liệu chưa tin cậy.
- **documentModel.owner.role** là hằng trong ví dụ.
- **documentModel.report.template** là một trường khác, không bị ảnh hưởng bởi phép gán trên.

Một số thư viện phân tích đặt **giới hạn độ dài access path** để cân bằng hiệu năng. Ví dụ với object lồng sâu, engine có thể phải gộp bớt những trường ở các mức xa. Không nên kỳ vọng phân tích tự giữ mọi thuộc tính của mọi object không giới hạn.

### 4.3. Field, phần tử mảng và khóa map là những vấn đề liên quan nhưng khác nhau

~~~javascript
const values = ["ready", req.query.payload];
const first = values[0];
const second = values[1];
~~~

Muốn phân biệt **values[0]** và **values[1]**, engine cần độ chính xác về **phần tử/index**. Đây không hoàn toàn đồng nghĩa với field sensitivity cho object có thuộc tính tên cố định.

Với **Map**, **dictionary**, array index động hoặc computed property, việc xác định key có thể phụ thuộc runtime:

~~~javascript
const key = req.query.key;
const selected = record[key];
~~~

Nếu key không xác định tĩnh, phân tích có thể phải giả định nhiều trường đều có khả năng được đọc. Suy đoán quá rộng gây false positive; suy đoán thiếu trường gây false negative.

### 4.4. Alias và mutation: cùng object, nhiều tên

~~~javascript
const card = { trustedTitle: "Welcome", submittedTitle: "x" };
const alias = card;
alias.submittedTitle = req.query.title;

element.innerHTML = card.submittedTitle;
~~~

**alias** và **card** trỏ tới cùng object. Dù tên biến khác nhau, phép gán thông qua alias ảnh hưởng tới field được đọc từ card. Phân tích phải mô hình hóa **alias/heap mutation** để không bỏ sót luồng.

Field sensitivity không tự bảo đảm mô hình alias chính xác. Một công cụ có thể:

- Phân biệt field nhưng bỏ sót sự lan truyền qua alias động.
- Gộp object từ nhiều vị trí cấp phát, tạo false positive.
- Bỏ qua side effect của thư viện bên ngoài nếu chưa có summary phù hợp.

### 4.5. “Trường dữ liệu” không đồng nghĩa tên cột trong cơ sở dữ liệu

Field sensitivity ở đây chủ yếu nói tới **trường object/record trong mô hình bộ nhớ của chương trình**. Một mô hình tinh vi có thể mở rộng tới phần tử collection hoặc dữ liệu tuần tự hóa, nhưng việc một bảng SQL có cột **role** và **name** không tự chứng minh SAST phân biệt mọi ảnh hưởng tới từng cột ở runtime. SQL, ORM, serializer và data mapper cần mô hình riêng.

## 5. Phân biệt thêm: flow sensitivity, alias sensitivity và điểm bắt đầu–điểm kết thúc

Ba chiều nêu trên thường bị nhầm với các khái niệm khác.

### 5.1. Flow sensitivity: xem đúng thứ tự câu lệnh

~~~javascript
let value = req.query.title;
value = "Tĩnh";
element.innerHTML = value;
~~~

**Flow-sensitive analysis** biết phép gán thứ hai ghi đè giá trị trước khi đến sink, nên giá trị tại dòng cuối là hằng trong ví dụ.

**Flow-insensitive analysis** có thể thấy biến value được gán dữ liệu từ query ở đâu đó trong hàm và vẫn coi nó tainted tại sink. Trường hợp này chủ yếu liên quan đến **thứ tự gán**, không cần nhánh điều kiện mâu thuẫn, call-site hay field.

### 5.2. Bảng đối chiếu các chiều độ chính xác

| Thuật ngữ | Phân biệt điều gì? | Ví dụ vấn đề |
|---|---|---|
| **Flow-sensitive** | Thứ tự câu lệnh và lần ghi đè giá trị | Giá trị đã được thay bằng hằng trước sink |
| **Path-sensitive** | Điều kiện trên đường đi qua các nhánh | Sink và gán tainted ở hai nhánh không tương thích |
| **Context-sensitive** | Các lần gọi cùng một hàm | Hàm identity gọi một lần với input, lần khác với hằng |
| **Field-sensitive** | Các thuộc tính khác nhau của cùng object | object.raw bị tainted, object.title là hằng |
| **Index-sensitive** | Các phần tử mảng/collection khác nhau | arr[0] sạch, arr[1] tainted |
| **Alias/heap analysis** | Biến nào trỏ tới cùng object, mutation qua tham chiếu | a và b cùng trỏ tới object được sửa |
| **Interprocedural** | Luồng có thể đi qua ranh giới hàm không? | Source trong controller, sink trong service |

**Điều cốt lõi:** đây là các đặc tính có liên quan nhưng **không thay thế nhau**. Một phân tích theo thứ tự câu lệnh có thể vẫn gộp sai nhánh. Một phân tích xuyên hàm có thể vẫn gộp sai các lần gọi. Một phân tích phân biệt field có thể vẫn bỏ sót alias.

## 6. Ví dụ tổng hợp: ba chiều cùng xuất hiện trong một endpoint

Giả sử API Node.js nhận tiêu đề hiển thị. Đoạn mã mang tính giảng dạy, cố ý có một nhánh render HTML thiếu bảo vệ:

~~~javascript
function wrapTitle(value) {
  return {
    fixedText: "Xin chào",
    submittedText: value
  };
}

function renderFragment(text) {
  return "<h2>" + text + "</h2>";
}

function route(req, res) {
  const mode = req.query.mode;
  const unsafeCard = wrapTitle(req.query.title);
  const safeCard = wrapTitle("Thông báo");

  if (mode === "preview") {
    res.send(renderFragment(safeCard.fixedText));
    return;
  }

  if (mode === "submit") {
    res.send(renderFragment(unsafeCard.submittedText));
    return;
  }

  res.status(400).send("Unsupported mode");
}
~~~

**Diễn giải theo ba chiều:**

1. **Path sensitivity:** chỉ các request có **mode = submit** chạy nhánh gửi **unsafeCard.submittedText** vào HTML. Nhánh **mode = preview** không dùng dữ liệu title không đáng tin.
2. **Context sensitivity:** **wrapTitle** có hai call site, một với **req.query.title** và một với hằng **"Thông báo"**. Phân tích nên phân biệt hai kết quả, không suy rằng **safeCard** cũng tainted.
3. **Field sensitivity:** trong **unsafeCard**, **submittedText** chứa query; **fixedText** là hằng. Phải phân biệt field để nhận đúng nơi có dữ liệu chưa tin cậy.

**Rủi ro thật theo ví dụ:** khi **mode = submit**, dữ liệu từ query có thể tạo HTML qua **renderFragment** và **res.send**, không có encoding phù hợp. Tùy ngữ cảnh hiển thị và phản hồi ứng dụng, đây là điểm cần kiểm tra XSS. Việc dùng string interpolation để tạo HTML từ input chưa tin cậy là thiết kế nên sửa.

**Hướng sửa:** dùng template auto-escaping/escape HTML đúng ngữ cảnh hoặc thay thiết kế để truyền nội dung dưới dạng text; xác minh response thật và bổ sung test cả nhánh preview và submit.

### 6.1. Đường đi cần xác minh

~~~mermaid
flowchart TB
    I["req.query.title (source)"] --> W["wrapTitle: call site A"]
    C["'Thông báo' (hằng)"] --> W2["wrapTitle: call site B"]
    W --> R["unsafeCard.submittedText (field)"]
    W2 --> R2["safeCard.fixedText (field)"]
    M{"mode?"}
    M -- "preview" --> P["renderFragment(safeCard.fixedText)"]
    M -- "submit" --> S["renderFragment(unsafeCard.submittedText)"]
    R --> S
    R2 --> P
    S --> X["res.send(HTML) — sink cần xem xét"]
    P --> Y["res.send(HTML hằng)"]
~~~

Cùng tên hàm **renderFragment** xuất hiện trong hai ngữ cảnh. Nếu một báo cáo chỉ nêu **renderFragment → res.send** mà không chỉ ra dữ liệu từ đâu, đang ở nhánh nào và field nào được truyền, người review chưa có đủ cơ sở để xác nhận cảnh báo.

### 6.2. Ma trận test suy luận

| Input | Nhánh chạy | Nguồn dữ liệu gửi vào HTML | Dự kiến |
|---|---|---|---|
| mode=preview, title=chuỗi bất kỳ | Preview | Hằng safeCard.fixedText | Không có source title tới HTML |
| mode=submit, title=chuỗi thường | Submit | unsafeCard.submittedText | Có luồng từ người dùng; cần encode |
| mode=submit, title chứa ký tự markup ở dữ liệu giả | Submit | unsafeCard.submittedText | Kiểm output encoding và cách trình duyệt xử lý |
| mode=unknown | Trả lỗi 400 | Hằng error message | Không dùng title ở sink này |

Khi xác minh thực tế, chỉ gửi request tới **staging được cấp phép** với tài khoản và dữ liệu kiểm thử. Kết quả DAST trên một nhánh không đại diện cho tất cả nhánh còn lại.

## 7. Tác động tới false positive và false negative

### 7.1. False positive: mô hình báo đường đi nhưng thực tế không thể xảy ra

Một cảnh báo có thể là **false positive** khi SAST:

- Gộp hai nhánh loại trừ nhau do **thiếu path sensitivity**.
- Gộp giá trị trả về từ hai lời gọi helper do **thiếu context sensitivity**.
- Gộp trường sạch và trường tainted của một object do **thiếu field sensitivity**.
- Không hiểu một phép ghi đè do **thiếu flow sensitivity**.
- Không nhận diện sanitizer hoặc guard hợp lệ, hoặc mô hình thư viện không chính xác.

Tuy nhiên, **không nên đóng finding chỉ vì công cụ có khả năng tạo false positive**. Phải chỉ rõ tại sao đường đi đó không khả thi: điều kiện nào mâu thuẫn, lời gọi nào là khác biệt, trường nào thực sự được đọc, và bằng chứng test nào hỗ trợ.

### 7.2. False negative: đường nguy hiểm thật bị bỏ sót

Tăng độ nhạy thường giảm một số cảnh báo sai, nhưng có thể có **false negative** vì các nguyên nhân khác:

- **Source chưa được mô hình hóa:** dữ liệu từ message queue, WebSocket, GraphQL, custom request wrapper.
- **Sink chưa được mô hình hóa:** helper tự xây dựng HTML/SQL, ORM hoặc bridge tới thư viện native.
- **Propagation bị thiếu:** thư viện trả về dữ liệu phụ thuộc đầu vào mà engine giả định an toàn.
- **Aliasing/mutation không được nhận diện:** source đi qua một object khác tên hoặc field động.
- **Phân tích bị giới hạn:** độ sâu lời gọi, access-path length, thời gian hoặc dữ liệu quá lớn.
- **Sanitizer/guard bị mô hình hóa quá rộng:** engine tin rằng dữ liệu đã an toàn cho mọi loại sink, gây bỏ sót lỗ hổng.
- **Dynamic dispatch/reflection/callback:** engine không xác định được lời gọi hoặc endpoint thực.

Cần tách **thiếu độ nhạy** với **thiếu mô hình source/sink/flow**. Đây là các nguyên nhân khác nhau và có cách khắc phục khác nhau.

### 7.3. Không thể quy toàn bộ chất lượng scanner vào “độ nhạy cao”

Hai engine có cùng nhãn “path-sensitive” vẫn có thể khác nhau ở giới hạn và rule. Một quy tắc chất lượng thấp có thể báo sai dù engine mạnh; ngược lại, một quy tắc hẹp có thể rất chính xác nhưng bỏ sót biến thể thật.

Đánh giá thực tế phải xét **đúng ngôn ngữ, rule/query, scope, cấu hình, mô hình thư viện, thời gian và loại lỗ hổng**.

## 8. Đọc một finding Semgrep/CodeQL theo ba chiều

Khi gặp cảnh báo, làm rõ **luồng nào đã được công cụ suy ra**, và **điều kiện nào cần có để luồng đó diễn ra**.

### 8.1. Bản ghi review tối thiểu

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Source là đâu? | Biểu thức nhận dữ liệu, khả năng ai kiểm soát dữ liệu |
| Sink là đâu? | Hàm thực thi hoặc điểm render và ngữ cảnh sử dụng |
| Có sanitizer thích hợp không? | Xử lý dữ liệu nằm **trên đúng đường đi**, hiệu quả với đúng sink |
| Có nhánh rẽ nào ảnh hưởng reachability? | Điều kiện if/else, return, throw, feature flag |
| Những lời gọi helper nào xuất hiện? | Vị trí gọi, đối số cụ thể, giá trị trả về |
| Field nào được ghi, đọc? | Tên trường, object identity, alias, mutation |
| Có đường qua thư viện ngoài? | Mô hình thư viện, callback, dynamic dispatch |
| App thực sự chạy được luồng đó? | Test, request/response, dữ liệu giả và môi trường |
| Công cụ đã bao phủ đoạn code này chưa? | Commit, rule/query, ngôn ngữ, cấu hình và lỗi phân tích |

### 8.2. Đọc đường đi CodeQL đúng ý nghĩa

CodeQL có các **path query** cho phép biểu diễn một đường từ source đến sink trong **đồ thị data flow**. Điều này rất hữu ích khi xem taint đi qua bao nhiêu lời gọi và biểu thức.

**Nhưng “path query” không đồng nghĩa “path-sensitive analysis” theo nghĩa chứng minh các ràng buộc điều kiện của CFG hoàn toàn khả thi.** Một sơ đồ source→sink do công cụ hiển thị là bằng chứng về luồng *theo mô hình truy vấn*; để xác minh lỗ hổng, vẫn cần đọc guard, caller, field và runtime.

CodeQL phân biệt luồng dữ liệu cục bộ và toàn cục. **Local data flow** hoạt động trong một hàm; **global data flow** có thể theo qua hàm và thuộc tính object tùy ngôn ngữ và thư viện được cấu hình. Tài liệu CodeQL cũng mô tả **access path** và cơ chế **flow state** để lưu thêm thông tin về phần nào của dữ liệu bị ảnh hưởng. Đây là những khả năng giúp nâng độ chính xác, không phải cam kết mọi truy vấn tự biết mọi chính sách nghiệp vụ.

### 8.3. Đọc finding Semgrep đúng phạm vi

Semgrep có chế độ tìm mẫu cú pháp và **taint mode** với source, sink, sanitizer và quy tắc propagation. Khả năng phân tích liên hàm/liên tệp phụ thuộc **engine, gói sản phẩm, ngôn ngữ, rule và phiên bản**. Vì vậy không nên viết một nhận định tuyệt đối như “mọi lần chạy Semgrep đều context-sensitive” hoặc “Semgrep không bao giờ nhìn qua hàm”.

Khi xem một alert Semgrep, hãy:

1. Đọc **rule ID, message, severity** và vị trí khớp.
2. Kiểm **source/sink** mà rule thực sự nhận diện; xem sanitizer/propagator nếu là taint rule.
3. Xem **call site** cụ thể, nhánh điều kiện và các field trên đường đi.
4. Kiểm xem rule có đang coi một helper là sanitizer quá rộng hoặc không biết tác dụng của helper không.
5. Xem kết quả có khác khi chạy cấu hình/engine hỗ trợ phân tích sâu hơn không, nếu điều đó nằm trong quyền và tài nguyên của nhóm.
6. Đối chiếu với test có thể tái hiện thay vì chỉ dựa vào tên rule.

### 8.4. Phân loại với bằng chứng

| Kết luận | Khi nào dùng | Hành động |
|---|---|---|
| **Confirmed / true positive** | Có đường thực sự khả thi và tác động rủi ro phù hợp | Sửa code, thêm test, quét lại |
| **False positive** | Chứng minh đường phân tích là bất khả thi hoặc không có rủi ro theo ngữ cảnh | Ghi rõ điều kiện/call site/field; cân nhắc tinh chỉnh rule |
| **Needs investigation** | Thiếu source code, mô hình thư viện hoặc dữ liệu xác minh | Giữ finding mở, bổ sung test/mô hình |
| **Not applicable** | Rule không áp dụng cho kiểu ứng dụng hoặc ngữ cảnh triển khai | Ghi lý do và phạm vi |
| **Accepted risk** | Rủi ro xác nhận được nhưng có quyết định ngoại lệ có thời hạn | Ghi người chịu trách nhiệm và điều kiện đánh giá lại |

Một finding ở trạng thái **false positive** nên có **lập luận cụ thể** chứ không chỉ dòng ghi chú “code này chạy bình thường”. Trường hợp test runtime không tái hiện được chưa chắc đủ đóng; có thể thiếu trạng thái, quyền hay input cần thiết.

## 9. Thực hành đọc mã: dự đoán cảnh báo và lý do

Các ví dụ dưới đây mang tính học thuật, không phụ thuộc một phiên bản scanner cụ thể. Không chạy code có tác động bên ngoài; hãy đánh giá đường dữ liệu trên giấy hoặc trong test đơn vị cô lập.

### Bài A — Path sensitivity

~~~javascript
function demoA(req, res) {
  const mode = req.query.mode;
  let value;
  if (mode === "fixed") value = "safe";
  else value = req.query.input;

  if (mode === "fixed") {
    res.send("<p>" + value + "</p>");
  }
}
~~~

**Câu hỏi:** dữ liệu từ **req.query.input** có thể đi tới **res.send** không?

**Phân tích:** không, vì nhánh gán input yêu cầu **mode khác fixed**, còn sink yêu cầu **mode bằng fixed**. Một analyzer gộp trạng thái ở điểm join có thể báo sai. Dù vậy code vẫn cần giữ thiết kế output encoding an toàn nếu thay đổi logic.

### Bài B — Context sensitivity

~~~javascript
function id(v) { return v; }

function demoB(req, res) {
  id(req.query.input);
  const answer = id("constant");
  res.send("<p>" + answer + "</p>");
}
~~~

**Câu hỏi:** cùng một helper có nhận tainted input ở lần gọi đầu, vậy **answer** có tự động tainted không?

**Phân tích:** không, nếu hai lần gọi độc lập như code. Context-sensitive analysis có thể phân biệt kết quả theo call site. Một tóm tắt hàm quá thô có thể trộn hai lần gọi.

### Bài C — Field sensitivity

~~~javascript
function demoC(req, res) {
  const item = { safe: "fixed", raw: req.query.input };
  res.send("<p>" + item.safe + "</p>");
}
~~~

**Câu hỏi:** item chứa field raw không đáng tin có khiến field safe cũng không đáng tin?

**Phân tích:** không. Field-sensitive analysis phân biệt **item.safe** và **item.raw**. Nếu đổi thành **item.raw**, luồng tới sink là thật và cần xử lý phù hợp.

### Bài D — Flow sensitivity và alias

~~~javascript
function demoD(req, res) {
  const obj = { raw: "constant" };
  const alias = obj;
  alias.raw = req.query.input;
  let text = obj.raw;
  text = "safe";
  res.send("<p>" + text + "</p>");
}
~~~

**Câu hỏi:** tại thời điểm sink, text còn phụ thuộc request không?

**Phân tích:** không trong ví dụ vì text được ghi đè bằng hằng trước sink. Tuy nhiên **obj.raw** thực sự nhận dữ liệu từ request thông qua alias. Nếu bỏ dòng gán **text = "safe"**, cần nhận diện mutation/alias để theo được source đến sink.

### Tự đánh giá sau thực hành

| Nếu đổi code | Rủi ro hoặc độ nhạy cần xem lại |
|---|---|
| Bỏ guard mode trong Bài A | Có thể tạo đường source→sink thực |
| Dùng kết quả lần gọi id(req.query.input) ở sink | Luồng tainted thực qua helper |
| Đọc item.raw thay item.safe | Luồng theo field bị ảnh hưởng |
| Bỏ phép ghi đè text ở Bài D | Cần theo mutation qua alias |
| Đưa escape HTML sau phép ghép ở ngữ cảnh SQL | Không tự giải quyết SQL injection |
| Thêm nhiều callback/thư viện không có mã | Cần xem mô hình liên hàm và khả năng bỏ sót |

## 10. Cân bằng độ chính xác với hiệu năng

Tăng độ nhạy có thể giúp giảm false positive trong nhiều trường hợp, nhưng làm tăng số trạng thái phải theo dõi và tài nguyên tính toán.

| Mức chi tiết | Lợi ích điển hình | Chi phí/giới hạn |
|---|---|---|
| Flow-sensitive | Loại các luồng bị ghi đè trước sink | Cần mô hình thứ tự và CFG |
| Path-sensitive | Loại nhánh có điều kiện mâu thuẫn | Có thể bùng nổ số đường đi, cần xấp xỉ |
| Context-sensitive | Tránh trộn các lần gọi khác nhau | Tăng số ngữ cảnh và summary |
| Field-sensitive | Tránh coi mọi thuộc tính cùng bị ảnh hưởng | Tăng thông tin heap/access path cần lưu |
| Interprocedural/global | Bắt luồng xuyên controller, service, helper | Tốn thời gian/bộ nhớ, phụ thuộc mô hình thư viện |

Cách chọn thường hợp lý trong thực tế:

- **Scan nhanh ở pull request:** các rule chất lượng cao, phạm vi thay đổi và những phép kiểm tra chạy ổn định.
- **Scan sâu cho release hoặc đợt định kỳ:** phân tích global/cross-file, nhiều query/rule hơn, giới hạn tài nguyên rõ ràng.
- **Review finding ưu tiên:** xác minh từng trường hợp có tác động lớn, đặc biệt khi đường đi dài hoặc phụ thuộc nhiều điều kiện.
- **Học từ false positive:** bổ sung summary/sanitizer phù hợp hoặc rule hẹp hơn, không tắt tất cả cảnh báo chỉ vì một ví dụ sai.
- **Học từ false negative:** bổ sung source/sink/propagator và test regression cho kiểu lỗ hổng đã thấy.

“Chạy sâu hơn” không luôn là “đúng hơn trong mọi tình huống”: nếu mô hình sanitizer sai hoặc rule không có sink cần thiết, độ nhạy cao vẫn có thể cho kết quả thiếu chính xác.

## 11. Áp dụng Semgrep, CodeQL và ZAP vào CI/CD

### 11.1. SAST tại pull request

Các phép kiểm tra nhanh của Semgrep và CodeQL có thể được cấu hình theo ngôn ngữ của repository. Khi có finding:

- Giữ **rule/query ID, commit, file, dòng, đường đi dữ liệu** và cấu hình engine.
- Phân loại cảnh báo có thể do branch merge, call-site merge, field merge hay model thiếu.
- Ưu tiên sửa lỗ hổng đã xác minh và thêm test hồi quy.
- Không coi kết quả từ một engine là bằng chứng duy nhất rằng mọi nhánh đã an toàn.

Ví dụ lệnh Semgrep khi repository **đã có thư mục security-rules hợp lệ** và CLI được cài sẵn:

~~~bash
semgrep scan --config ./security-rules --json \
  --output semgrep-results.json .
~~~

Tệp JSON có thể lưu làm artifact. Trong CI, chính sách fail job, ngưỡng severity, phạm vi rule và quyền sử dụng engine phải được cấu hình riêng. **Không** mặc định một alert từ rule chưa triage luôn phải chặn mọi release, nhưng cũng không bỏ qua finding nghiêm trọng đã xác minh.

Với CodeQL, cần bảo đảm database extraction/build thành công, chọn query suite và ngôn ngữ phù hợp, rồi lưu kết quả code scanning. Khi review một **path query**, kiểm lại source, sink, từng lời gọi, các trường object và điều kiện branch. Nếu CodeQL không phân tích được một thành phần, ghi **coverage gap** thay vì coi là “không tìm thấy lỗ hổng”.

### 11.2. DAST trên staging để xác minh giả thuyết

ZAP hoặc test HTTP/trình duyệt có thể xác minh hành vi **khi ứng dụng chạy**, nhất là những lỗi liên quan tới phản hồi HTML, quyền và cấu hình. Quy trình mẫu:

1. Tạo hoặc deploy bản ứng viên lên staging cô lập và được cấp phép.
2. Thiết lập **host, path, tài khoản và giới hạn** cho DAST, tránh vượt scope.
3. Với alert SAST, thiết kế một request hợp lệ để đi tới đúng nhánh, đúng call site và đúng input.
4. Quan sát response, status, hiệu ứng DOM và dữ liệu bị ảnh hưởng; lưu bằng chứng đã che secret.
5. Nếu kết quả không tái hiện, xem lại điều kiện và độ phủ của test trước khi kết luận false positive.
6. Sửa nguyên nhân tại code, thêm test đơn vị/tích hợp và chạy lại SAST/DAST.

ZAP **không tự chứng minh** mọi path-sensitive finding là đúng hoặc sai. Scanner có thể không đi tới route cần đăng nhập, không biết dữ liệu tiền đề, hoặc không tự khám phá điều kiện hiếm. DAST là nguồn bằng chứng bổ sung cho mô hình SAST.

### 11.3. Pipeline minh họa

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build, unit tests"]
    B --> C["Semgrep + CodeQL"]
    C --> D["Phân tích finding và mức độ ưu tiên"]
    D --> E{"Có lỗi nghiêm trọng đã xác minh?"}
    E -- "Có" --> X["Sửa nguyên nhân + regression test"]
    X --> A
    E -- "Không" --> F["Deploy staging được cấp phép"]
    F --> G["ZAP / test hành vi theo nhánh, tài khoản"]
    G --> H["Đối chiếu source, branch, call site, field"]
    H --> I{"Kết quả phù hợp chính sách?"}
    I -- "Chưa" --> X
    I -- "Đạt" --> J["Lưu artifact, trạng thái triage và coverage"]
    J --> K["Quality gate phát hành"]
~~~

| Giai đoạn | Cần lưu | Vấn đề cần ngăn |
|---|---|---|
| PR SAST | Commit, rule/query, đường dữ liệu, exit status | Cảnh báo không có ngữ cảnh, quét lỗi nhưng coi PASS |
| Triage | Source/sink, branch conditions, caller, field, sanitizer | Đóng finding vì đoán false positive |
| Unit/integration tests | Ca dương tính và âm tính cho từng nhánh/caller/field | Lỗi lặp lại sau refactor |
| Staging DAST | Request/response, account, route, phạm vi | Quét ngoài scope, thiếu phiên hoặc chỉ thấy login |
| Gate release | Finding đã xác minh, ngoại lệ, coverage gap | “Không có alert” bị hiểu sai là “an toàn tuyệt đối” |

### 11.4. Regression corpus theo ba chiều

Để cải thiện chất lượng rule, nên lưu những trường hợp nhỏ có đáp án đã biết:

- **Path:** một ca có nhánh loại trừ nhau, một ca có nhánh thật sự cho source tới sink.
- **Context:** hai lần gọi helper độc lập, một với input không đáng tin, một với hằng; thêm ca sink nhận đầu ra không đáng tin.
- **Field:** object có một field tainted và một field sạch; thêm ca đọc đúng field tainted.
- **Alias/flow:** mutate qua tham chiếu rồi đọc; thêm ca gán đè bằng hằng trước sink.
- **Sanitizer:** ca xử lý đúng ngữ cảnh và ca xử lý sai ngữ cảnh.

Kiểm kỳ vọng **rule có báo đúng ca dương tính và không báo sai ca âm tính không**. Không cần viết test giả lập toàn bộ logic engine; tập trung vào những quyết định thực sự có khả năng hồi quy khi đổi rule hoặc nâng phiên bản.

## 12. Những nhầm lẫn phổ biến

| Nhận định | Cách hiểu chính xác |
|---|---|
| “Có data-flow path là chứng minh có đường chạy khai thác.” | Data-flow path là luồng theo mô hình; cần kiểm điều kiện khả thi và tác động thực tế. |
| “Path query của CodeQL chắc chắn là path-sensitive.” | Path query hiển thị đường trong đồ thị luồng dữ liệu, không tự bảo đảm mọi ràng buộc nhánh khả thi. |
| “Context sensitivity là hiểu user role/HTTP context.” | Trong phân tích tĩnh, chủ yếu là ngữ cảnh lời gọi hàm; role/HTTP là dữ liệu nghiệp vụ có thể được phân tích thêm. |
| “Interprocedural nghĩa là context-sensitive.” | Liên hàm là đi qua hàm; context sensitivity là phân biệt các lần gọi/chuỗi gọi. |
| “Field sensitivity có nghĩa scanner hiểu mọi cột database.” | Trọng tâm là trường object/record trong mô hình dữ liệu; SQL/ORM cần mô hình bổ sung. |
| “Nếu một field tainted thì mọi field của object đều nguy hiểm.” | Tùy luồng; field-sensitive analysis có thể phân biệt. |
| “Validation là sanitizer cho mọi sink.” | Bảo vệ phải phù hợp với ngữ cảnh sử dụng cụ thể. |
| “Công cụ thông minh hơn sẽ không có false positive.” | Mọi công cụ có giới hạn mô hình, thời gian, ngôn ngữ và rule. |
| “DAST không tái hiện được tức SAST báo sai.” | Có thể DAST chưa tới đúng endpoint, nhánh, state hoặc quyền. |
| “Đã bật một tính năng phân tích nâng cao là đủ.” | Phải kiểm độ phủ source/sink, thư viện, rule, branch và cách ứng dụng thực sự chạy. |

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Một biến được gán input người dùng trong nhánh **mode = edit**, nhưng sink chỉ chạy trong nhánh **mode = view**. Độ nhạy nào giúp tránh kết luận sai?

**Đáp án:** **Path sensitivity**, vì phải xét hai điều kiện có thể cùng đúng hay không.

**Câu 2.** Cùng hàm **identity** được gọi với input từ request và một chuỗi hằng; sink chỉ dùng đầu ra của lần gọi thứ hai. Độ nhạy nào cần chú ý?

**Đáp án:** **Context sensitivity** theo call site; interprocedural analysis mà gộp các lần gọi có thể sinh false positive.

**Câu 3.** Object có **body.raw** từ request và **body.safe** từ hằng; sink đọc **body.safe**. Phân tích nào giúp phân biệt?

**Đáp án:** **Field sensitivity**. Nếu cấu trúc lồng sâu, cần xét access path; nếu object có alias, cần xét cả heap/alias analysis.

**Câu 4.** Biến tainted được gán lại bằng một hằng trước khi tới sink. Đây chủ yếu là vấn đề path sensitivity hay flow sensitivity?

**Đáp án:** **Flow sensitivity**, vì cần theo thứ tự các phép gán.

**Câu 5.** CodeQL hiển thị đường source→sink. Có thể tuyên bố chắc chắn lỗ hổng đã khai thác được không?

**Đáp án:** **Chưa.** Kiểm điều kiện nhánh, ngữ cảnh gọi, field, sanitizer/guard và hành vi runtime; một data-flow path không phải bằng chứng khai thác.

**Câu 6.** Rule SAST không cảnh báo một helper tự viết xử lý dữ liệu input nhưng ZAP cho thấy phản hồi HTML không được escape. Đây có thể là gì?

**Đáp án:** **False negative** hoặc khoảng trống mô hình source/sink/propagation. Cần đánh giá rule và helper, xác minh bằng test, bổ sung coverage rồi quét lại.

**Câu 7.** Vì sao tăng path/context/field sensitivity có thể khiến scan chậm?

**Đáp án:** Công cụ phải giữ nhiều trạng thái đường đi, nhiều ngữ cảnh lời gọi và thông tin trường/heap hơn; trạng thái tăng theo độ phức tạp chương trình, nên thường cần giới hạn hoặc xấp xỉ.

## Tài liệu tham khảo

- [CodeQL — About data flow analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — data-flow graph, local/global data flow và taint tracking.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — cấu hình source/sink và mô hình luồng liên hàm.
- [CodeQL — Using flow state for precise data flow analysis](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — lưu thông tin chi tiết về một phần dữ liệu bị ảnh hưởng.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — ví dụ access path và giới hạn độ dài.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — source, sink, sanitizer và propagation trong taint rules.
- [Semgrep — Pro Engine](https://semgrep.dev/products/pro-engine/) — khả năng phân tích chuyên sâu, liên hàm/liên tệp tùy edition và ngôn ngữ.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — xác minh hành vi web/API bằng kiểm thử động.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — lập kế hoạch kiểm tra và đánh giá bằng chứng về lỗ hổng ứng dụng web.

**Ghi nhớ:** **path sensitivity** phân biệt *nhánh nào có thể đi cùng nhau*, **context sensitivity** phân biệt *lần gọi hàm nào*, còn **field sensitivity** phân biệt *thuộc tính nào của dữ liệu*. Ba chiều giúp giải thích nhiều cảnh báo sai trong SAST, nhưng không thay thế hiểu biết về source/sink, sanitizer, alias, mô hình thư viện và xác minh ứng dụng đang chạy. Khi phân tích finding Semgrep hoặc CodeQL, hãy tìm bằng chứng về **đường đi khả thi, đúng call site và đúng field** trước khi kết luận và quyết định quality gate trong CI/CD.
