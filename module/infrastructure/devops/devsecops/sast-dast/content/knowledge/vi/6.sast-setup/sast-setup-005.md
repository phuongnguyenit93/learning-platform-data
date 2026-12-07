# Phân tích dự án nhiều mô-đun và kho mã monorepo

## 1. Bài toán thiết lập SAST trên kho mã lớn

Trong dự án nhỏ, chạy SAST trên một thư mục mã nguồn thường đủ để bắt đầu. Khi ứng dụng gồm nhiều mô-đun hoặc được tổ chức thành **monorepo** (một kho Git chứa nhiều ứng dụng, thư viện và công cụ), việc chọn **phạm vi quét, cấu hình build, ngôn ngữ, quy tắc, người chịu trách nhiệm và điểm chạy CI/CD** trở thành phần quan trọng của chất lượng phát hiện.

Bài thuộc chương **Thiết lập SAST** của module **DEVSECOPS_SAST_DAST**. SAST phân tích cấu trúc và luồng dữ liệu trong mã; DAST kiểm tra ứng dụng đang chạy. **Semgrep** có thể áp dụng rule theo mẫu cú pháp và taint, còn **CodeQL** sử dụng cơ sở dữ liệu mã và truy vấn để phân tích quan hệ trong code. Cả hai hỗ trợ kiểm tra bảo mật sớm, nhưng kết quả chỉ có giá trị đối với phần mã, ngôn ngữ và luồng mà lần quét thực sự bao phủ.

Sau bài này, người học có thể:

1. Phân biệt **multi-module project**, **monorepo** và **multi-repo**, xác định ranh giới build và phụ thuộc giữa các mô-đun.
2. Lập **inventory** ngôn ngữ, framework, mã dùng chung, mã sinh tự động, chủ sở hữu và các lệnh build cần thiết cho SAST.
3. Thiết kế phạm vi **quét toàn kho**, **quét từng mô-đun** hoặc **kết hợp**, biết xử lý thay đổi trong thư viện chung.
4. Chạy Semgrep và thiết lập phân tích CodeQL cho ví dụ monorepo nhiều ngôn ngữ; đọc được giới hạn của từng kết quả.
5. Thiết kế ma trận CI/CD, báo cáo tập trung, chính sách xử lý cảnh báo trùng và gate cho vấn đề mới.
6. Kiểm tra bằng bằng chứng rằng không có mô-đun quan trọng bị bỏ sót khi thay đổi cấu hình quét.

Điều quan trọng nhất: **một job có trạng thái thành công không tương đương toàn monorepo đã được phân tích**. Job có thể thành công vì chỉ quét một thư mục, bỏ qua thư viện chung, không xây dựng được mô-đun bắt buộc hoặc áp dụng bộ rule không hỗ trợ ngôn ngữ đang dùng.

## 2. Thuật ngữ và cấu trúc cần nhận biết

| Khái niệm | Ý nghĩa | Hệ quả khi thiết lập SAST |
| --- | --- | --- |
| **Module / package** | Đơn vị mã có cấu hình, API hoặc vòng đời build riêng | Có thể cần rule, ngôn ngữ, owner và lệnh build riêng |
| **Multi-module project** | Nhiều module được quản lý bằng một cơ chế build, ví dụ Maven multi-module hoặc Gradle multi-project | Phải xác định graph phụ thuộc và module được build cùng nhau |
| **Monorepo** | Một kho phiên bản chứa nhiều ứng dụng, service, package hoặc thư viện | Scanner cần quản lý phạm vi, quy mô, ownership và báo cáo theo module |
| **Multi-repo** | Nhiều kho độc lập | Cần kiểm kê và ghép báo cáo liên kho; không thể suy ra quan hệ từ một checkout |
| **Workspace** | Tập package được quản lý chung, ví dụ npm/pnpm workspaces | Thư viện nội bộ và cấu hình root có thể ảnh hưởng nhiều ứng dụng |
| **Build graph** | Đồ thị các bước build và dependency giữa module | Có thể quyết định mã nào được đưa vào database CodeQL |
| **Dependency graph** | Quan hệ sử dụng thư viện/module | Thay đổi ở package chung có thể cần quét lại consumer |
| **Scan scope** | Tập path/file/ngôn ngữ được scanner đưa vào phân tích | Tập này phải được ghi nhận, kiểm tra và theo dõi |
| **Rule pack / query suite** | Tập quy tắc bảo mật được thực thi | Quyết định loại lỗi có khả năng được phát hiện |
| **Baseline** | Tập finding đã được biết và phân loại | Giúp tập trung sửa lỗi mới mà vẫn theo dõi nợ bảo mật |
| **SARIF** | Định dạng kết quả phân tích tĩnh có thể trao đổi giữa công cụ và hệ thống code scanning | Cần giữ thông tin tool, location, rule và fingerprint để quy chiếu |

**Multi-module không đồng nghĩa monorepo.** Một ứng dụng Java nhiều module có thể chỉ là một hệ thống build; một monorepo có thể gồm nhiều ứng dụng Java, TypeScript, Python và các script hạ tầng không cùng build. Cũng có thể có monorepo gồm nhiều project đa ngôn ngữ, mỗi project lại chia thành nhiều module.

## 3. Ví dụ xuyên suốt: monorepo cửa hàng trực tuyến

Giả sử nhóm phát triển có cấu trúc minh họa:

~~~text
shop-monorepo/
├── apps/
│   └── storefront/                 # TypeScript frontend
├── services/
│   ├── orders/                     # Java, Maven
│   ├── catalog/                    # Python
│   └── notifications/              # TypeScript
├── packages/
│   ├── common-auth/                # Java library
│   └── shared-types/               # TypeScript package
├── generated/
│   └── clients/                    # Mã sinh từ hợp đồng API
├── infra/                          # Cấu hình triển khai và CI
├── security/                       # Quy ước rule và kết quả ví dụ
└── README.md
~~~

Đây là **cây thư mục giả định để học**, không phải cấu trúc thật của kho đang chứa bài học này. Các lệnh ở phần sau cần điều chỉnh theo project thực tế.

Một yêu cầu xem đơn hàng có thể đi qua nhiều module:

~~~mermaid
flowchart LR
    A["apps/storefront"] --> B["services/orders"]
    B --> C["packages/common-auth"]
    B --> D[("Order database")]
    A --> E["packages/shared-types"]
    B --> F["services/notifications"]
    F --> G["Email / event adapter"]
~~~

Những rủi ro cần kiểm tra không nằm riêng trong một thư mục:

- **Input từ frontend** có thể được validate nhưng backend vẫn phải kiểm tra lại; dữ liệu đi vào API chưa trở nên đáng tin chỉ vì đã qua UI.
- **Authorization** có thể nằm trong thư viện **common-auth**. Một thay đổi ở đó ảnh hưởng mọi service sử dụng nó.
- **Injection** có thể xuất hiện khi controller ở module orders gọi repository hoặc helper nằm ở module khác.
- **Thông tin nhạy cảm** có thể lọt vào logging ở notifications, dù nguồn ban đầu là request HTTP đến orders.
- **Cấu hình triển khai** có thể tạo rủi ro mới chỉ xuất hiện ở runtime; SAST mã ứng dụng không thay thế kiểm tra IaC, SCA, secret scanning và DAST.

## 4. Bước 1: lập inventory trước khi chạy công cụ

Một bảng inventory tối thiểu nên gồm:

| ID | Path | Ngôn ngữ/stack | Build/test | Chủ sở hữu | Mức quan trọng |
| --- | --- | --- | --- | --- | --- |
| FE | apps/storefront | TypeScript, frontend | Workspace build | Frontend team | Giao diện xử lý dữ liệu người dùng |
| ORD | services/orders | Java, Maven | Maven root + module | Orders team | Thanh toán/đơn hàng |
| CAT | services/catalog | Python | Python test/packaging | Catalog team | Tìm kiếm và lọc dữ liệu |
| NOTI | services/notifications | TypeScript, Node.js | Workspace build | Platform team | Gửi email và sự kiện |
| AUTH | packages/common-auth | Java library | Cùng reactor với Java consumer | Security/platform | Kiểm tra quyền dùng chung |
| TYPES | packages/shared-types | TypeScript | Workspace build | Frontend/platform | Kiểu hợp đồng và client |
| GEN | generated/clients | Mã sinh tự động | Code generation | Platform team | Có thể được gọi trong runtime |
| INFRA | infra | YAML/HCL và cấu hình | IaC validation | Infrastructure team | Quyền và cấu hình triển khai |

**Inventory không chỉ là danh sách folder.** Cần ghi thêm:

1. **Module có được deploy không?** Là service chạy thật, thư viện được liên kết, script vận hành hay mã ví dụ?
2. **Ranh giới tin cậy ở đâu?** HTTP controller, RPC handler, message consumer, background worker hoặc cron job.
3. **Ai là consumer?** Thư viện chung được những module nào sử dụng? Thay đổi ở nó ảnh hưởng quy trình build nào?
4. **Đường build thật là gì?** Có cần tạo mã nguồn trước build, cần plugin annotation processor hoặc dependency offline không?
5. **Có nhiều bản sao mã không?** Source được vendor vào thư mục khác, mã sinh ra, symlink, Git submodule hoặc dependency ngoài kho?
6. **Cần kiểm tra lỗ hổng nào?** Injection, kiểm soát quyền, XSS, SSRF, secrets, cấu hình yếu; rule nào hỗ trợ stack đó?
7. **Ai triage?** Mỗi finding phải có chủ sở hữu khi xuất hiện ở mã chung và khi cùng một vấn đề ảnh hưởng nhiều service.

Thông tin này giúp quyết định scope và policy. Thiếu inventory, nhóm có thể báo số alert rất chính xác nhưng **không biết mẫu số của mức độ bao phủ**.

## 5. Bước 2: chọn chiến lược quét

### 5.1. Quét từ root của repository

**Ưu điểm:** dễ khởi tạo, cùng một commit, bao phủ nhiều path trong một lần chạy, ít nguy cơ quên module mới nếu scanner tự khám phá được ngôn ngữ. **Hạn chế:** tốn tài nguyên, nhiều rule không áp dụng cho tất cả ngôn ngữ, trùng cảnh báo và khó xác định người chịu trách nhiệm.

Quét toàn root phù hợp làm **lượt kiểm kê ban đầu**, quét định kỳ và kiểm tra độc lập xem ma trận từng module có bỏ sót phần nào. Tuy nhiên, một lượt CodeQL không thể tự suy ra mọi cách build của toàn bộ ngôn ngữ và module. Cần xác định database/bước trích xuất thích hợp.

### 5.2. Quét riêng từng module

**Ưu điểm:** cấu hình rule và build phù hợp stack, có owner rõ, phân chia tài nguyên CI, nhận phản hồi nhanh cho pull request. **Hạn chế:** có thể bỏ qua thư viện dùng chung, luồng liên module hoặc module mới chưa được đăng ký.

Nếu phân tích taint từ **source ở controller** đến **sink trong thư viện được gọi**, một lần quét chỉ chứa controller có thể không thấy đường đi đầy đủ. Kết quả phụ thuộc khả năng phân tích liên hàm/liên file, thông tin kiểu và source của thư viện có được đưa vào cùng phạm vi phân tích hay không. Không phải cứ quét hai module độc lập rồi cộng báo cáo là thu được một trace liên module.

### 5.3. Kết hợp hai chế độ

Với monorepo phức tạp, lựa chọn thường hữu ích là:

| Lớp quét | Phạm vi | Khi chạy | Mục đích |
| --- | --- | --- | --- |
| **PR nhanh** | Module thay đổi và thư viện/consumer liên quan | Mỗi pull request | Phản hồi nhanh về vấn đề mới |
| **Quét theo ngôn ngữ/build graph** | Các module liên quan cần đặt trong cùng phạm vi phân tích | Theo PR hoặc main tùy chi phí | Giữ ngữ cảnh cho phân tích taint và truy vấn sâu |
| **Quét toàn kho** | Tất cả module/code được hỗ trợ theo inventory | Theo lịch hoặc trước mốc quan trọng | Phát hiện lỗ hổng bị bỏ sót bởi path filter |
| **Kiểm tra chuyên biệt** | IaC, dependency, secrets và runtime | Theo chính sách riêng | Bổ sung những loại rủi ro ngoài phạm vi SAST mã ứng dụng |

Chế độ kết hợp chỉ tốt khi **quét toàn kho thật sự có khả năng bắt được module bị bỏ sót** và kết quả được theo dõi. Không dùng một cron job “định kỳ” không ai xem báo cáo để biện minh cho việc bỏ qua mã mới trong PR.

## 6. Bước 3: xác định include, exclude và mã dùng chung

### 6.1. Những phần thường cần kiểm tra

- **Mã chạy thật:** controller, handler, service, repository, middleware, parser, worker và script vận hành có quyền cao.
- **Thư viện nội bộ:** authentication, authorization, serialization, database helper, HTTP client, logging và mã được nhiều ứng dụng dùng.
- **Mã kiểm thử có ý nghĩa bảo mật:** fixture hoặc test helper có chứa secret giả và API không an toàn; tùy chính sách có thể kiểm tra riêng để tránh trộn cảnh báo production với test code.
- **Cấu hình chạy và triển khai:** file cấu hình ứng dụng, container, CI và hạ tầng có thể cần bộ quy tắc riêng tương ứng.
- **Code generation templates:** nếu template do nhóm kiểm soát sinh mã runtime, lỗi trong template có thể lặp ở nhiều nơi.

### 6.2. Những phần có thể loại trừ có điều kiện

Các thư mục như **node_modules**, cache build, binary artifact, file log, thư viện tải về không chỉnh sửa và source sinh tự động thường tạo nhiễu hoặc chi phí lớn. Tuy nhiên:

- Chỉ loại trừ khi xác định **chúng được sinh ra từ nguồn nào**, có được deploy không và có cơ chế kiểm soát khác hay không.
- **Mã sinh tự động** vẫn có thể chứa vấn đề bảo mật. Nếu kiểm tra template/generator không đủ, có thể cần một lượt kiểm tra code sinh ra, đặc biệt ở chỗ code được tùy biến thủ công.
- **Thư viện bên thứ ba** cần kiểm tra bằng SCA và chính sách phụ thuộc; bỏ qua bản sao vendor trong SAST không có nghĩa rủi ro phụ thuộc biến mất.
- Tệp **test**, **script** và **deployment config** đôi khi chứa credential hoặc logic nguy hiểm; không nên loại trừ máy móc bằng tiền tố folder.

**Đừng tin rằng ignore file của Git luôn được tất cả scanner áp dụng như nhau.** Semgrep, CodeQL, CI path filter và các công cụ khác có cơ chế ignore/include riêng. Cần kiểm tra tài liệu đúng phiên bản và xác minh **danh sách file thực tế được phân tích**.

### 6.3. Ví dụ scope có chủ đích

Giả sử chỉ muốn chạy nhanh Semgrep trên Java orders và thư viện auth:

~~~bash
semgrep scan --config auto services/orders packages/common-auth
~~~

Lượt quét này **không thể dùng để kết luận đã quét toàn monorepo**. Nếu đang kiểm tra luồng dữ liệu liên module, cần xác minh cả khả năng Semgrep theo dõi luồng qua lời gọi và file với phiên bản/engine đang sử dụng. Thêm path vào lệnh chỉ làm mã **có mặt trong scope**, không bảo đảm tất cả luồng được nối lại trong mô hình phân tích.

Khi chạy toàn kho:

~~~bash
semgrep scan --config auto .
~~~

**auto** có thể cần tải rule qua mạng; bộ rule và hành vi scanner có thể thay đổi theo thời điểm. Trong CI nên dùng bộ rule đã được chọn, kiểm thử và chốt phiên bản. Với kết quả JSON:

~~~bash
semgrep scan --config auto --json --output semgrep-results.json .
~~~

Đây là lệnh minh họa, không phải chính sách đầy đủ cho production. Đọc **file bị bỏ qua, file không hỗ trợ và lỗi phân tích** nếu công cụ phát ra; không chỉ đọc số finding.

## 7. Bước 4: thiết lập CodeQL cho dự án nhiều mô-đun

### 7.1. Vì sao build quyết định độ bao phủ?

CodeQL tạo **database mã** rồi chạy query. Cách tạo database khác nhau theo ngôn ngữ và công cụ build; đối với nhiều dự án biên dịch, cách build ảnh hưởng trực tiếp tới nguồn được trích xuất và mối quan hệ kiểu/lời gọi. Nếu build chỉ thực hiện một module trong khi finding nằm ở module khác, kết quả có thể không chứa ngữ cảnh mong đợi.

Với monorepo nhiều ngôn ngữ, cần xác định:

- Ngôn ngữ nào được CodeQL hỗ trợ và chế độ build/extraction cần áp dụng.
- Các module có cùng hệ build hay phải tạo database hoặc job riêng?
- Câu lệnh build có kéo theo dependent module và generated sources không?
- Có môi trường cần JDK/SDK/compiler đặc biệt, private dependency hay generated code?
- Database có thực sự chứa các package dự kiến, hay build chỉ thành công một phần?

**Một repository không nhất thiết tương ứng với một database CodeQL duy nhất.** Trong thực hành, tổ chức database và job theo **ngôn ngữ, lệnh build và phạm vi module** phù hợp; duy trì danh mục những module được mỗi database bao phủ.

### 7.2. Ví dụ Java multi-module bằng Maven

Giả sử các module Java có thể được build từ root Maven. Khi CLI và query pack CodeQL thích hợp đã được cài, trong shell tương thích có thể chạy:

~~~bash
codeql database create codeql-db-java \
  --language=java \
  --source-root=. \
  --command="mvn -pl services/orders -am -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-java.sarif
~~~

Ở đây:

- **--source-root=.** chọn repository root làm gốc nguồn cho quá trình tạo database.
- **-pl services/orders** yêu cầu Maven chọn module orders, còn **-am** yêu cầu build thêm những module cần thiết theo dependency/reactor trong phạm vi cấu hình Maven.
- **--command** xác định lệnh build mà CodeQL quan sát/trích xuất. Lệnh ví dụ chỉ đúng khi monorepo có Maven reactor được cấu hình phù hợp và build chạy được từ root.
- **codeql/java-queries** là tên query pack minh họa cho phân tích Java; phiên bản và cách cung cấp pack phải phù hợp với bản CodeQL CLI đang dùng.

Điểm cần kiểm chứng: **những module nào đã được Maven thực sự build?** Nếu packages/common-auth không nằm trong reactor hoặc dependency chỉ lấy từ artifact đã biên dịch ngoài kho, database có thể thiếu source của thư viện. Việc dùng **-am** không tự động kéo mọi source bên ngoài project hiện có.

Nếu toàn monorepo có **nhiều hệ build Java** độc lập, cần lệnh build/job phù hợp cho từng nhóm và đối chiếu với inventory. Tránh chỉ chạy một build mặc định rồi ghi “Java coverage: 100%”.

### 7.3. Các ngôn ngữ khác

Với một phần TypeScript/JavaScript, ví dụ khái quát:

~~~bash
codeql database create codeql-db-js \
  --language=javascript-typescript \
  --source-root=.

codeql database analyze codeql-db-js codeql/javascript-queries \
  --format=sarif-latest \
  --output=codeql-js.sarif
~~~

Không phải ngôn ngữ nào cũng cần cùng một chế độ build; quy trình tạo database, build mode và tính năng được hỗ trợ có thể thay đổi theo phiên bản CodeQL. Các lệnh trên là ví dụ cho project hỗ trợ và môi trường đã thiết lập CodeQL, **không thay thế kiểm tra tài liệu phiên bản của ngôn ngữ đang sử dụng**.

Trong ví dụ monorepo có Python, cần một cấu hình/job phân tích Python phù hợp bên cạnh Java và TypeScript. Nếu chỉ tạo database Java + JavaScript thì **services/catalog (Python) chưa được phân tích bằng CodeQL**, dù cả hai job đều thành công.

### 7.4. Khi database build thành công nhưng thiếu nội dung

Kiểm tra tổng thể:

1. **Build log:** có build module dự kiến? Có skip do profile, cache hoặc điều kiện môi trường?
2. **Database content:** có source file/ngôn ngữ mong đợi và các loại entity cần query?
3. **Query coverage:** query pack có chứa quy tắc tương ứng với framework/rủi ro?
4. **Dependencies:** mã thư viện nội bộ có nằm trong phạm vi trích xuất, hay chỉ có binary artifact?
5. **Generated code:** có sinh ra trước/trong build và được trích xuất không?
6. **Warnings/errors:** có lỗi extraction hoặc query không? Không chuyển lỗi công cụ thành kết luận “không có lỗ hổng”.

Lưu ý: **CodeQL database là sản phẩm của một lần trích xuất**, không phải tự động cập nhật theo mỗi commit. Phải tạo/cập nhật đúng quy trình với source version mới khi cần phân tích thay đổi.

## 8. Phân tích đường dữ liệu đi qua nhiều module

Ví dụ minh họa Python:

~~~python
# services/catalog/api.py
from flask import request
from packages.query_helpers import build_query

@app.get("/products")
def products():
    name = request.args.get("name", "")  # HTTP source
    sql = build_query(name)              # gọi sang thư viện nội bộ
    return jsonify(db.execute(sql).fetchall())
~~~

~~~python
# packages/query_helpers.py
def build_query(name):
    return "SELECT * FROM products WHERE name = '" + name + "'"
~~~

Đường nguy hiểm vượt qua biên giới file/module:

~~~text
request.args["name"]
  -> services/catalog/api.py : name
  -> packages/query_helpers.py : build_query(name)
  -> chuỗi SQL bị nối từ name
  -> services/catalog/api.py : db.execute(sql)
~~~

Nếu chỉ scan **services/catalog** trong khi mã thư viện **packages/query_helpers.py** không nằm trong scope, engine có thể không nối đủ đường taint. Tuy nhiên, ngay cả khi cả hai file được đưa vào scope, việc phát hiện còn phụ thuộc khả năng phân tích liên file, liên hàm, độ chính xác call graph và rule có mô hình đúng source/sink hay không.

Sửa an toàn là **tách dữ liệu khỏi cú pháp SQL**:

~~~python
# Thay vì build chuỗi SQL từ dữ liệu client:
sql = "SELECT * FROM products WHERE name = ?"
rows = db.execute(sql, (name,)).fetchall()
~~~

SAST nên chỉ ra vị trí gây lỗi trong thư viện hoặc caller tùy rule; quy trình triage phải xác định **module sở hữu nguyên nhân gốc**, không quy mọi lỗi cho module mà URL hiện ra.

### 8.1. Điều gì vẫn nằm ngoài khả năng suy luận tĩnh?

Một monorepo có thể chứa REST/GraphQL/gRPC service giao tiếp qua mạng. SAST phân tích ở một repository không tự nối mọi đường đi dữ liệu **qua HTTP, message queue hoặc database**. Cần kết hợp:

- Kiểm tra hợp đồng API và ranh giới tin cậy giữa service.
- Mô hình source/sink cho thư viện/framework và các wrapper tùy chỉnh.
- Integration test hoặc DAST có kiểm soát để xác minh hành vi khi thực thi.
- Code review cho quyền đối tượng, business logic và các luồng không được model hóa.

**SAST** không thay thế cho **DAST**; DAST với OWASP ZAP cũng không tự kiểm tra toàn bộ monorepo chỉ vì đã quét một vài endpoint HTTP. Mỗi kết quả phải gắn với phạm vi thực sự.

## 9. Bước 5: thiết kế bộ rule và cấu hình theo module

Một chiến lược hiệu quả gồm **lõi chung** cho các lỗi phổ biến và **rule chuyên biệt** cho từng ngôn ngữ/framework:

| Tầng cấu hình | Phạm vi | Ví dụ ưu tiên |
| --- | --- | --- |
| Chính sách chung | Toàn repository nơi hỗ trợ | Secrets, hardcoded credentials, API nguy hiểm theo ngôn ngữ |
| Java/backend | services/orders và common-auth | SQL injection, deserialization, file I/O, quyền trong controller/service |
| Python/backend | services/catalog | Flask request source đến SQL/file/HTTP sink |
| TypeScript frontend | apps/storefront | DOM XSS, xử lý dữ liệu không đáng tin, rò rỉ dữ liệu |
| TypeScript backend | services/notifications | SSRF, command injection, logging, input validation |
| IaC/config | infra | Quyền cloud, cấu hình container, exposed services qua công cụ phù hợp |

Những lưu ý thiết lập:

1. **Rule ID ổn định:** giúp theo dõi alert giữa các lần quét.
2. **Version pinning:** chốt scanner và rule/query pack đã kiểm thử trước khi áp dụng gate.
3. **Tối ưu false positive:** mô hình đúng wrapper, sanitizer và framework; suppress ở phạm vi hẹp có lý do, không tắt rule toàn kho vì một module báo nhiễu.
4. **Giữ nguồn gốc finding:** mã có thể nằm ở thư viện chung nhưng chỉ có rủi ro trong một đường gọi cụ thể; báo cáo cần ghi module phát hiện và module bị ảnh hưởng.
5. **Quản lý ngoại lệ:** có người chịu trách nhiệm, bằng chứng kỹ thuật, ngày xem xét lại và phạm vi path/rule cụ thể.

Ví dụ một rule SQL injection dùng source cụ thể của Flask không tự hiểu nguồn từ Spring controller. Dù cùng một tên lỗ hổng, **rule taint phải mô hình hóa các API của framework/ngôn ngữ tương ứng**.

## 10. Bước 6: tổ chức CI/CD bằng ma trận

### 10.1. Ma trận công việc

~~~mermaid
flowchart TD
    PR["Pull request"] --> C["Phân loại module thay đổi + phụ thuộc"]
    C --> S["Semgrep theo path/rule"]
    C --> J["CodeQL Java build graph"]
    C --> T["CodeQL TypeScript"]
    C --> P["CodeQL Python nếu có"]
    S --> R["Gộp kết quả và kiểm tra scan coverage"]
    J --> R
    T --> R
    P --> R
    R --> G{"Gate theo chính sách"}
    G -->|Có finding cần xử lý| F["Triage + sửa + quét lại"]
    F --> PR
    G -->|Đạt| M["Merge / deploy theo quy trình"]
~~~

**Sự thay đổi ở thư viện chung phải kích hoạt consumer có liên quan**. Ví dụ:

| File/đường dẫn thay đổi | Ít nhất cần xem xét chạy |
| --- | --- |
| services/orders/** | Scan orders và luồng Java liên quan |
| packages/common-auth/** | Scan auth và **mọi service tiêu thụ** thư viện |
| apps/storefront/** | Scan frontend và các rule TypeScript phù hợp |
| packages/shared-types/** | Scan package và consumer frontend/backend liên quan |
| File root build, lockfile, CI hoặc cấu hình security | Xem xét quét lại các module phụ thuộc và kiểm tra cấu hình |
| Thêm folder module mới | Cập nhật inventory và ma trận, bổ sung job cho stack mới |

Các mẫu đường dẫn chỉ là ví dụ mô tả quy tắc lựa chọn công việc. **Không được dựa hoàn toàn vào changed-files filter** nếu chưa chứng minh graph phụ thuộc chính xác; thay đổi cấu hình root, generator, code dùng chung hoặc cách build có thể ảnh hưởng phần mã không đổi trực tiếp.

### 10.2. Ví dụ GitHub Actions: phân tách Semgrep theo module

Workflow minh họa sau chạy ba job Semgrep qua ma trận khi có pull request. Tất cả module được định nghĩa tường minh, báo cáo JSON có tên khác nhau, và các job không hủy lẫn nhau khi một job thất bại:

~~~yaml
name: monorepo-sast
on:
  pull_request:

jobs:
  semgrep:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      fail-fast: false
      matrix:
        include:
          - id: orders
            path: services/orders
          - id: catalog
            path: services/catalog
          - id: common-auth
            path: packages/common-auth
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan selected module
        run: semgrep scan --config auto --error --severity ERROR --json --output semgrep-${{ matrix.id }}.json ${{ matrix.path }}
      - name: Store result for triage
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-${{ matrix.id }}
          path: semgrep-${{ matrix.id }}.json
          if-no-files-found: warn
~~~

**Giải thích giới hạn của ví dụ:**

- Workflow minh họa **chưa gồm tất cả module** của cây ví dụ; phải bổ sung jobs và cấu hình CodeQL cho các stack còn lại trước khi tuyên bố đủ bao phủ.
- **--error** làm job báo lỗi nếu có finding khớp chính sách quét; **--severity ERROR** lọc mức severity do Semgrep rule khai báo. Đây là gate đơn giản; production nên dựa trên finding mới, độ tin cậy và ngoại lệ được phê duyệt.
- **auto** và lệnh cài công cụ không pin phiên bản; trong CI production cần chốt phiên bản Semgrep, các action bằng release/commit tin cậy và bộ rule đã kiểm thử. Quản lý kết nối mạng và secrets cho job theo chính sách.
- Ba job quét riêng có thể phát hiện các pattern cục bộ, **không đảm bảo taint flow liên module** giữa orders và common-auth được nối. Phân tích sâu phải chạy trong phạm vi liên module phù hợp.
- Artifact có thể không được sinh nếu scanner lỗi trước bước xuất báo cáo. **Không có artifact** không phải “không có cảnh báo”; cần phân biệt scanner failure với kết quả scan hợp lệ.
- Tùy phiên bản Semgrep, cấu hình ignore và khả năng tải rule ảnh hưởng số file được kiểm tra. Cần ghi lại **file count và skipped reasons** khi tổng hợp.

### 10.3. CodeQL trong CI và build graph

Có thể dùng tích hợp CodeQL phù hợp nền tảng hoặc CodeQL CLI để tạo database cho từng nhóm ngôn ngữ/build. Với Java multi-module, job cần chuẩn bị JDK và dependency, sau đó build những module liên quan cùng thư viện chung. Với TypeScript, chuẩn bị môi trường workspace và lệnh phân tích phù hợp; với Python, có job riêng cho ngôn ngữ.

**Không chạy đồng thời những job cùng ghi vào một thư mục database hoặc artifact**. Mỗi job nên có output path riêng, định danh commit và thông tin phạm vi. Khi merge báo cáo, giữ nguyên rule và location gốc; không đổi tất cả file thành path tương đối theo các module khác nhau gây khó đối chiếu.

## 11. Tổng hợp báo cáo và xử lý finding trùng lặp

Một vấn đề có thể xuất hiện:

- Trong **thư viện chung** và trong nhiều service sử dụng thư viện đó.
- Trong **mã sinh ra** lẫn template dùng để sinh.
- Trong **Semgrep và CodeQL** với rule khác nhau cho cùng một nguyên nhân.
- Ở nhiều module do quá trình quét chồng lấn scope.

**Không xóa mù quáng các finding có cùng tên rule hoặc cùng dòng.** Hai cảnh báo cùng vị trí có thể mang đường đi dữ liệu hoặc điều kiện khai thác khác nhau. Nên giữ:

| Trường | Mục đích |
| --- | --- |
| Tool + rule/query ID | Xác định phân tích và phạm vi mô hình |
| Repo + commit + đường dẫn chuẩn hóa | Truy lại đúng phiên bản và vị trí |
| Module build và module chịu ảnh hưởng | Giao cho owner đúng, theo dõi phạm vi tác động |
| Source/sink/trace hoặc request context | Phân biệt những đường đi gây lỗi |
| Fingerprint do công cụ cung cấp | Hỗ trợ theo dõi một finding qua thay đổi |
| Severity, confidence và kết luận triage | Ưu tiên theo ngữ cảnh thay vì chỉ theo tên rule |
| Trạng thái remediation/ngoại lệ | Xác định finding mới, đã sửa hay đang được chấp nhận |

**SARIF** hỗ trợ trao đổi kết quả, nhưng mỗi công cụ có cách tính fingerprint và ánh xạ vị trí khác nhau; không thể tự đồng nhất hai vấn đề bằng cách nối **rule ID + file + line**. Có thể nhóm chúng thành một vấn đề để sửa chung, nhưng giữ liên kết tới **từng finding gốc** để bảo toàn bằng chứng.

Khi xử lý cảnh báo ở shared library, ưu tiên sửa **nguyên nhân gốc** trong thư viện, chạy lại test/scan với các consumer cần thiết và lưu bằng chứng tương ứng. Một suppression tạm thời chỉ ở consumer A không được phép âm thầm che lỗi còn ảnh hưởng consumer B.

## 12. Đánh giá coverage và phát hiện module bị bỏ sót

Để công bố **SAST coverage**, cần báo cáo cùng lúc **phạm vi nguồn** và **khả năng phân tích**, không chỉ tổng số file:

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| Module inventory | Bao nhiêu module đang tồn tại và có owner? |
| Module được quét | Module nào có job scan hợp lệ với commit hiện tại? |
| File/language coverage | Những file/ngôn ngữ nào scanner thực sự đọc và hỗ trợ? |
| Build/extraction coverage | Những module được build/trích xuất vào CodeQL database? |
| Rule coverage | Nhóm CWE/rủi ro chính của stack có rule/query phù hợp không? |
| Scan health | Có lỗi tải rule, lỗi parser, timeout hoặc extraction failure không? |
| Cross-module coverage | Shared code và consumer có được phân tích trong cùng ngữ cảnh cần thiết không? |
| Triage/remediation | Finding mới, FP đã chứng minh, lỗi sửa xong và ngoại lệ còn hạn là bao nhiêu? |

Ví dụ cách ghi nhận trung thực:

~~~text
Commit: abc123 (minh họa)
Inventory: 7 module mã ứng dụng/thư viện
Semgrep:
  - 6/7 module có scan thành công
  - 1 module thiếu do mới thêm; phải cập nhật matrix
CodeQL:
  - Java database: orders + common-auth (đã xác minh build log)
  - TypeScript database: storefront + shared-types
  - Python catalog: chưa cấu hình
Kết luận:
  - Chưa đủ coverage; không dùng nhãn "monorepo SAST passed"
~~~

Các tỷ lệ trên chỉ là ví dụ minh họa, **không phải số liệu từ repository thực**.

Nếu scanner bỏ qua một module vì ngôn ngữ không được hỗ trợ, trạng thái nên là **không được phân tích bằng công cụ đó**, sau đó chọn rule/tool khác hoặc đánh giá thủ công. Nếu scanner bị lỗi kết nối, thiếu dependency hoặc crash trước khi hoàn thành, ghi **scan failure**; không ghi là “zero findings”.

## 13. Triage false positive và false negative theo phạm vi monorepo

| Trường hợp | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Finding tại helper chung nhưng không có đường gọi từ production | Rule thiếu thông tin reachability hoặc code chỉ dùng trong test | Tìm consumer và đường chạy; đánh giá các môi trường khác |
| Nhiều finding giống nhau ở code sinh | Một template gây lỗi lặp lại | Kiểm tra template, nguồn sinh và mọi bản được deploy |
| Quét service đơn lẻ không thấy lỗi nhưng quét root lại thấy | Thiếu thư viện chung hoặc khác biệt rule/scope | So file list, source/sink trace, phiên bản scanner |
| CodeQL build thành công nhưng không có finding như mong đợi | Sai graph build, DB thiếu source hoặc query không phù hợp | Kiểm tra build log, database, query và source models |
| SAST báo flow qua wrapper nhưng thực tế wrapper parameterize SQL | Engine chưa mô hình sanitizer đúng ngữ cảnh | Đọc implementation và contract, kiểm thử mẫu an toàn |
| Quét root tạo quá nhiều alert từ vendor code | Scope chưa được phân loại | Tách first-party/vendor, áp dụng SCA và policy rõ ràng |
| PR đổi shared package nhưng pipeline chỉ quét package đó | Changed-path filter bỏ sót consumer | Cập nhật dependency graph trigger và full scan định kỳ |

**False positive (FP)** phải được xác minh bằng bằng chứng kỹ thuật; “ở folder chung nên không quan trọng” không phải lý do hợp lệ. **False negative (FN)** có thể xuất hiện vì scanner không nhìn thấy mã, rule thiếu source/sink, khả năng taint analysis hạn chế hoặc build graph bị cắt. Cần thử **mẫu code có lỗi đã biết** để đánh giá rule và phạm vi, rồi đối chiếu với DAST/integration test trong môi trường an toàn.

## 14. Quy trình triển khai từ zero đến vận hành

### Pha A — Khởi tạo

1. Lập inventory và dependency graph từ cấu trúc dự án, manifest/build config và người phụ trách. Đánh dấu module được deploy, mã dùng chung và mã sinh.
2. Chọn Semgrep/CodeQL theo stack, xác định rule/query suite và phiên bản. Kiểm tra license/capability thực tế của môi trường công cụ.
3. Chạy quét toàn root để quan sát file coverage, skipped files, warning và baseline; xây lệnh build CodeQL cho từng nhóm module.
4. Xác minh hai mẫu nhỏ: **một lỗi đã biết** và **một đoạn code đã xử lý an toàn** để đánh giá nhiễu và giới hạn của rule.

### Pha B — Tích hợp pull request

1. Thêm job SAST với report và trạng thái scan rõ ràng.
2. Tạo matrix theo module/stack, có quy tắc kích hoạt consumer nếu thư viện chung hoặc root config đổi.
3. Bổ sung scan chuyên biệt cho CodeQL và các ngôn ngữ chưa có coverage.
4. Thiết lập quy trình triage finding mới, bổ sung owner và suppression có hạn.
5. Thử chủ động thêm module mới trong nhánh lab: pipeline phải **phát hiện inventory chưa cập nhật** hoặc quy tắc tự đăng ký module phải đủ chắc chắn.

### Pha C — Vận hành

1. Chạy full scan theo lịch/mốc phát hành và so sánh coverage với inventory mới nhất.
2. Theo dõi failed scan, thời gian chạy, skipped files, trùng cảnh báo, FP/FN có bằng chứng và thời gian sửa.
3. Cập nhật rule/query pack theo quy trình có kiểm thử, không tự động đổi bộ rule ở mọi PR mà không biết ảnh hưởng.
4. Khi thêm ngôn ngữ, framework hoặc build system, bổ sung người chịu trách nhiệm và job SAST trước khi tuyên bố coverage đạt.
5. Liên hệ phát hiện mã nguồn với **DAST** (ví dụ OWASP ZAP trên staging được cấp quyền) để xác minh hành vi runtime, không dùng DAST để thay thế phần mã chưa scan.

## 15. Bài thực hành tự đánh giá

Giả sử nhóm có monorepo **shop-monorepo** ở mục 3. Một pull request thay đổi:

~~~text
packages/common-auth/src/PermissionService.java
services/orders/src/main/java/OrderController.java
packages/shared-types/src/order.ts
~~~

Hãy thực hiện trên **repository lab/fixture tự kiểm soát**:

1. Điền bảng inventory, đánh dấu owners, ngôn ngữ và dependency giữa orders, common-auth, storefront và notifications.
2. Chọn các module bắt buộc phải quét vì PR thay đổi **common-auth** và **shared-types**; giải thích vì sao quét chính ba file changed chưa chắc đủ.
3. Xây lệnh Semgrep quét orders và common-auth; chạy thêm một lần từ root để so số file và finding, ghi skipped paths.
4. Chuẩn bị lệnh CodeQL Java phù hợp Maven reactor; kiểm tra build log để chứng minh orders và common-auth đều được trích xuất theo phạm vi mong muốn.
5. Với frontend TypeScript, tạo database/job phù hợp và đánh dấu các phần chưa được quét (ví dụ Python catalog).
6. Chọn một finding có source ở controller và sink trong thư viện; đọc trace, xác định nguyên nhân, sửa và quét lại.
7. Thiết kế ma trận CI bảo đảm thay đổi shared package kích hoạt consumer; xuất báo cáo riêng và tổng hợp.
8. Viết kết luận coverage nêu **module đã quét, module chưa quét và giới hạn phân tích liên module**, không chỉ viết “SAST pass”.

**Mẫu phiếu nghiệm thu:**

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Inventory hợp lệ | Danh sách module, ngôn ngữ, owners và graph phụ thuộc |
| Scope đúng | Danh sách tệp/module được Semgrep và CodeQL bao phủ |
| Build đúng | Build/extraction log và query outcome của CodeQL |
| Rule có giá trị | Một mẫu lỗi thật + một mẫu an toàn để thử độ chính xác |
| Kết quả đọc được | Finding có rule, source, sink, owner và kết luận triage |
| CI không bỏ sót mã chung | Ma trận trigger được kiểm thử với thay đổi shared package |
| Report trung thực | Phần chưa scan và scanner failure được ghi rõ |

## 16. Câu hỏi ôn tập và đáp án gợi ý

**Câu 1.** Vì sao quét **services/orders** bằng Semgrep có thể chưa thấy luồng taint đi qua **packages/common-auth** hoặc một helper khác?

**Câu 2.** Một job CodeQL Java chạy thành công khi build đúng module orders nhưng không trích xuất module auth. Có thể ghi toàn bộ Java monorepo đã được bao phủ không?

**Câu 3.** PR chỉ đổi **packages/shared-types** nhưng ứng dụng frontend và backend cùng sử dụng. Có nên bỏ qua scan consumer chỉ vì không có file changed trong consumer?

**Câu 4.** Khi quét toàn root phát hiện nhiều lỗi trong thư viện third-party đã vendor, nên xóa toàn bộ cảnh báo và bỏ qua dependency không?

**Câu 5.** Khi hai công cụ báo cùng file/dòng, có thể tự động xóa một cảnh báo chỉ dựa vào file/dòng không?

**Câu 6.** Một job scan chạy nhưng không đọc được rule qua mạng, vẫn trả artifact rỗng. Kết luận là không có finding hay scan failure?

**Đáp án gợi ý:**

1. Luồng có thể vượt khỏi phạm vi mã được đưa vào quét; kể cả khi có cả hai file, khả năng theo dõi liên hàm/liên file còn phụ thuộc engine và mô hình rule.
2. Không. Phải xác minh module nào được build/trích xuất; database thiếu auth không chứng minh auth an toàn.
3. Không nên mặc định bỏ qua. Thay đổi hợp đồng dùng chung có thể ảnh hưởng consumer; phải dựa vào dependency graph và chính sách trigger đã kiểm chứng.
4. Không. Cần phân loại nguồn, dùng SCA để kiểm tra dependency, và duy trì kiểm soát đối với code vendor được triển khai.
5. Không. Phải xem tool, rule, source/sink, đường dữ liệu và điều kiện khai thác; giữ liên kết với các finding gốc.
6. Scan failure. Artifact rỗng không là bằng chứng kết quả quét hợp lệ.

**Ghi nhớ:** SAST cho monorepo cần **inventory → xác định build/dependency graph → đặt scope và rule đúng stack → chạy Semgrep/CodeQL với phạm vi đã kiểm chứng → tổng hợp báo cáo có nguồn gốc → triage và gate theo finding mới → so sánh coverage định kỳ**. Thành công đo bằng khả năng phát hiện và xử lý lỗ hổng trong **mọi module quan trọng**, cùng việc chỉ rõ các vùng chưa được phân tích.
