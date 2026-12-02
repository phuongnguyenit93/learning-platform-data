# Trình quản lý gói, phiên bản phụ thuộc và tệp khóa phiên bản

Khi xây dựng phần mềm, lập trình viên hiếm khi viết mọi thứ từ đầu. Một ứng dụng có thể sử dụng thư viện xử lý ngày giờ, kiểm thử, kết nối cơ sở dữ liệu hoặc tạo giao diện. Việc tải các thư viện ấy về máy chỉ là bước đầu: dự án còn phải biết **cần gói nào, phiên bản nào, gói đó phụ thuộc vào những gói gì và làm sao để các máy cài đặt nhất quán**.

Ba khái niệm giúp giải quyết vấn đề này là **trình quản lý gói** (package manager), **ràng buộc phiên bản phụ thuộc** (dependency version constraint) và **tệp khóa phiên bản** (lockfile). Đây là kiến thức nền tảng khi thiết lập môi trường phát triển, làm việc nhóm, chạy kiểm thử và triển khai phần mềm.

Sau bài học, người đọc có thể:

- Phân biệt gói, phụ thuộc trực tiếp, phụ thuộc gián tiếp và đồ thị phụ thuộc.
- Đọc được khai báo phiên bản chính xác, khoảng phiên bản và cách dùng Semantic Versioning.
- Giải thích vai trò khác nhau của tệp khai báo dự án và lockfile.
- Thực hiện quy trình cài đặt, cập nhật và kiểm tra phụ thuộc phù hợp khi làm việc cá nhân, theo nhóm hoặc trên CI.
- Nhận biết những giới hạn của lockfile đối với tính tái lập và bảo mật.

## 1. Gói phần mềm và trình quản lý gói

**Gói phần mềm** (package) là một đơn vị có thể phân phối để dự án khác sử dụng. Tùy hệ sinh thái, gói có thể chứa mã nguồn, mã đã biên dịch, thông tin phiên bản, danh sách phụ thuộc, công cụ dòng lệnh hoặc tài nguyên đi kèm.

**Trình quản lý gói** là công cụ giúp ứng dụng tìm, tải, cài đặt và quản lý các gói cần thiết. Thông thường, nó đảm nhiệm nhiều bước liên quan:

1. Đọc tệp khai báo để biết dự án yêu cầu những gói nào.
2. Tìm các phiên bản thỏa mãn ràng buộc của dự án và các gói liên quan.
3. Xây dựng đồ thị phụ thuộc, tải gói từ nguồn được cấu hình và kiểm tra siêu dữ liệu liên quan.
4. Đưa gói vào môi trường cài đặt hoặc bộ nhớ đệm để chương trình có thể sử dụng.
5. Ghi hoặc đọc thông tin phiên bản đã chọn trong lockfile nếu hệ sinh thái hỗ trợ.

Một vài ví dụ phổ biến:

| Hệ sinh thái | Công cụ | Tệp khai báo thường gặp | Cách khóa phiên bản thường gặp |
| --- | --- | --- | --- |
| JavaScript / Node.js | npm | `package.json` | `package-lock.json` |
| JavaScript / Node.js | pnpm | `package.json` | `pnpm-lock.yaml` |
| JavaScript / Node.js | Yarn | `package.json` | `yarn.lock` |
| Python | uv, Poetry hoặc pip | `pyproject.toml` hoặc `requirements.txt` | `uv.lock`, `poetry.lock` hoặc danh sách phiên bản cố định |
| Rust | Cargo | `Cargo.toml` | `Cargo.lock` |
| Java | Maven, Gradle | `pom.xml` hoặc tệp cấu hình Gradle | Cơ chế cố định/khóa phụ thuộc tùy cấu hình công cụ |

Các công cụ trên cùng giải quyết bài toán quản lý phụ thuộc, nhưng **cú pháp phiên bản, thuật toán giải quyết phụ thuộc và định dạng lockfile không nhất thiết tương đương**. Khi chuyển hệ sinh thái, phải đọc quy ước của công cụ đang dùng.

### 1.1. Phụ thuộc trực tiếp và gián tiếp

Giả sử ứng dụng `shop-app` sử dụng thư viện `web-framework`; thư viện này lại cần `http-parser` và `logger`:

~~~text
shop-app
└── web-framework@2.3.1       (phụ thuộc trực tiếp của ứng dụng)
    ├── http-parser@1.5.0     (phụ thuộc gián tiếp)
    └── logger@3.2.4          (phụ thuộc gián tiếp)
~~~

- **Phụ thuộc trực tiếp** (direct dependency): gói mà dự án khai báo mình sử dụng.
- **Phụ thuộc gián tiếp / bắc cầu** (transitive dependency): gói được yêu cầu bởi một phụ thuộc khác.
- **Đồ thị phụ thuộc** (dependency graph): tập hợp các gói và quan hệ “gói A cần gói B”.

Ngay cả dự án chỉ khai báo vài thư viện cũng có thể cài đặt hàng chục hoặc hàng trăm gói gián tiếp. Vì thế, việc chỉ ghi nhớ các thư viện mà lập trình viên tự thêm vào không đủ để khôi phục toàn bộ môi trường.

### 1.2. Phụ thuộc chạy chương trình và phụ thuộc phát triển

Trong một dự án Node.js:

- `dependencies` thường chứa những gói cần để ứng dụng vận hành.
- `devDependencies` thường chứa công cụ dùng khi phát triển, chẳng hạn trình kiểm thử, linter hoặc công cụ đóng gói.

Một số hệ sinh thái còn có **peer dependency** (gói tích hợp mong đợi ứng dụng cung cấp phiên bản tương thích) và **optional dependency** (có thể bỏ qua trong những điều kiện nhất định). Cần phân loại đúng để giảm gói cài đặt không cần thiết và tránh lỗi về phiên bản.

## 2. Tệp khai báo: dự án cần những gì?

**Tệp khai báo phụ thuộc** (manifest) ghi những yêu cầu mà người phát triển chủ động đặt ra. Nó trả lời câu hỏi: “Dự án này chấp nhận dùng những gói nào và trong khoảng phiên bản nào?”

Ví dụ một phần của `package.json`:

~~~json
{
  "name": "dependency-demo",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --test"
  },
  "dependencies": {
    "lodash": "^4.17.21"
  },
  "devDependencies": {
    "eslint": "^9.0.0"
  }
}
~~~

Ví dụ trên mô tả **yêu cầu**: ứng dụng dùng `lodash` ở nhánh phiên bản 4.x đáp ứng `^4.17.21`, còn `eslint` phục vụ phát triển. Nó chưa mô tả toàn bộ các gói gián tiếp cũng như phiên bản thực sự được chọn ở một lần cài đặt.

Tệp khai báo và mã nguồn thường được lưu trong hệ thống quản lý phiên bản như Git, để những người cùng làm việc nhìn thấy và thảo luận mọi thay đổi phụ thuộc.

## 3. Phiên bản và quy tắc chọn phiên bản

Một cách biểu diễn thông dụng là **Semantic Versioning (SemVer)**:

~~~text
MAJOR.MINOR.PATCH
  2  .  4  .  1
~~~

Theo ý nghĩa mà SemVer quy định đối với một giao diện công khai:

- **MAJOR** tăng khi có thay đổi không tương thích ngược.
- **MINOR** tăng khi thêm chức năng tương thích ngược.
- **PATCH** tăng khi sửa lỗi tương thích ngược.

Ví dụ `2.4.1` có major = 2, minor = 4, patch = 1. Đây là **quy ước công bố của nhà phát hành**, không phải bằng chứng tuyệt đối rằng một bản nâng cấp sẽ không gây lỗi. Ngoài ra còn có phiên bản tiền phát hành như `2.5.0-beta.1`.

### 3.1. Phiên bản chính xác và khoảng phiên bản

Trong cú pháp ràng buộc thường dùng với npm, có thể gặp:

| Khai báo | Ý nghĩa với phiên bản 1.x | Hệ quả |
| --- | --- | --- |
| `1.4.2` | Chỉ chấp nhận `1.4.2` | Ít biến động hơn khi giải quyết lại phụ thuộc |
| `^1.4.2` | `>=1.4.2` và `<2.0.0` | Cho phép nâng minor và patch |
| `~1.4.2` | `>=1.4.2` và `<1.5.0` | Cho phép nâng patch trong nhánh 1.4 |
| `>=1.4.2 <2.0.0` | Khoảng phiên bản được chỉ rõ | Linh hoạt, phải hiểu cả hai biên |
| `*` | Không giới hạn cụ thể | Dễ nhận phiên bản mới ngoài dự kiến |

**Lưu ý về phiên bản 0.x:** Với npm, `^0.2.3` cho phép từ `0.2.3` đến trước `0.3.0`, không có nghĩa là mọi phiên bản `0.x` đều được chấp nhận. Một số hệ sinh thái khác dùng cú pháp hoặc quy tắc khác.

Có hai quyết định riêng biệt:

1. **Ràng buộc** xác định những phiên bản *được phép* sử dụng.
2. **Bộ giải quyết phụ thuộc** (dependency resolver) chọn một phiên bản cụ thể thỏa mãn các ràng buộc của toàn đồ thị tại thời điểm giải quyết.

Chẳng hạn, `^1.4.2` có thể cho phép cả `1.4.2` lẫn `1.7.0`. Nếu hai lần giải quyết xảy ra khi các phiên bản có sẵn khác nhau, chúng có thể chọn ra kết quả khác nhau. Đây là lý do dự án thường cần thêm lockfile.

### 3.2. Xung đột phiên bản

Giả sử hai thư viện có yêu cầu:

~~~text
ứng-dụng
├── thư-viện-A
│   └── bộ-tiện-ích: ^1.0.0
└── thư-viện-B
    └── bộ-tiện-ích: ^2.0.0
~~~

Hai khoảng `^1.0.0` và `^2.0.0` không giao nhau. Tùy trình quản lý gói và mô hình nạp thư viện, công cụ có thể cài song song hai phiên bản, yêu cầu người phát triển điều chỉnh phụ thuộc hoặc báo lỗi không giải được xung đột. **Lockfile chỉ ghi lại một kết quả hợp lệ đã được giải quyết; nó không biến hai yêu cầu mâu thuẫn thành tương thích.**

## 4. Lockfile: môi trường đã chọn những gì?

Nếu manifest diễn tả “dự án chấp nhận những gì”, **lockfile** ghi “bộ giải quyết đã chọn những gì” cho một đồ thị phụ thuộc cụ thể.

Trong npm, `package-lock.json` thường ghi:

- Tên và phiên bản cụ thể của các gói trực tiếp và gián tiếp.
- Quan hệ phụ thuộc giữa các gói.
- Thông tin nguồn tải và dữ liệu kiểm tra tính toàn vẹn khi có.
- Một số siêu dữ liệu phục vụ quá trình cài đặt.

Ví dụ khái niệm:

~~~text
Manifest:
  web-framework: ^2.3.0

Lần giải quyết đã khóa:
  web-framework: 2.4.1
  ├── http-parser: 1.5.0
  └── logger: 3.2.4
~~~

Nếu sau đó `web-framework@2.5.0` được xuất bản, ràng buộc `^2.3.0` có thể chấp nhận bản mới. Tuy nhiên, khi dùng lockfile hiện có và cách cài đặt tôn trọng khóa phiên bản, môi trường vẫn lấy các phiên bản đã khóa thay vì tự ý chuyển sang `2.5.0`.

### 4.1. Vì sao cần khóa cả phụ thuộc gián tiếp?

Giả sử nhóm chỉ cố định phiên bản `web-framework`, nhưng `web-framework` cho phép `logger@^3.0.0`. Người A cài hôm thứ Hai và nhận `logger@3.1.0`; người B cài hôm thứ Sáu và nhận `logger@3.2.0`. Họ có thể chạy khác nhau dù cùng một tệp khai báo.

Lockfile lưu cả lựa chọn cho `logger`, giúp tránh sự khác biệt kiểu này khi những người trong nhóm hoặc hệ thống CI cài lại dự án từ cùng một trạng thái.

### 4.2. Manifest và lockfile không thay thế nhau

| Câu hỏi | Manifest | Lockfile |
| --- | --- | --- |
| Dự án muốn dùng gói nào? | Khai báo trực tiếp | Phản ánh kết quả |
| Cho phép nâng cấp trong khoảng nào? | Quy định ràng buộc | Ghi phiên bản hiện đã chọn |
| Gói gián tiếp nào thực sự được chọn? | Thường không liệt kê hết | Thường lưu đầy đủ |
| Ai thường chủ động chỉnh sửa? | Người phát triển hoặc lệnh quản lý gói | Công cụ quản lý gói |
| Có nên quản lý trong Git? | Có | Thường có, tùy loại dự án và hệ sinh thái |

Một dự án ứng dụng thường đưa cả manifest và lockfile vào Git để mọi thành viên dùng cùng tập phiên bản đã chọn. Với một **thư viện được xuất bản để dự án khác cài đặt**, quy tắc có thể khác: lockfile của thư viện hữu ích cho kiểm thử và phát triển chính thư viện, nhưng không nhất thiết quyết định đồ thị phụ thuộc của ứng dụng tiêu thụ thư viện đó.

**Không nên sửa lockfile bằng tay** chỉ để đổi chuỗi phiên bản. Làm vậy có thể khiến đồ thị phụ thuộc, siêu dữ liệu nguồn hoặc thông tin toàn vẹn không khớp. Hãy dùng công cụ quản lý gói để tạo lại kết quả giải quyết, rồi xem phần thay đổi trong Git.

## 5. Quy trình minh họa bằng npm

Các lệnh sau là ví dụ dành cho một môi trường đã cài Node.js và npm. Không cần dùng đúng tên thư mục; điều quan trọng là hiểu mỗi thao tác thay đổi trạng thái phụ thuộc như thế nào.

### 5.1. Tạo dự án và thêm gói

~~~bash
mkdir dependency-demo
cd dependency-demo
npm init -y
npm install lodash
npm install --save-dev eslint
~~~

Sau đó, thư mục thường có cấu trúc:

~~~text
dependency-demo/
├── package.json
├── package-lock.json
└── node_modules/
~~~

- `package.json` là nơi khai báo phụ thuộc trực tiếp và thông tin dự án.
- `package-lock.json` ghi lại kết quả giải quyết phiên bản.
- `node_modules/` chứa các gói đã được cài vào môi trường cục bộ; thư mục này thường không được đưa vào Git.

Lệnh `npm install <tên-gói>` thêm hoặc cập nhật phụ thuộc và có thể thay đổi cả manifest lẫn lockfile. Tham số `--save-dev` ghi gói vào nhóm phụ thuộc phát triển.

### 5.2. Đồng bộ cài đặt trong nhóm và trên CI

Sau khi một người đã tạo và lưu `package.json` cùng `package-lock.json`, người khác nhận mã nguồn từ Git có thể chạy:

~~~bash
npm ci
~~~

Với npm, `npm ci` yêu cầu lockfile phù hợp với manifest, thực hiện cài đặt sạch theo lockfile và không tự sửa các tệp khai báo/khóa để giải quyết lại phiên bản. Lệnh này phù hợp cho CI và các bước kiểm thử cần tính nhất quán.

Ngược lại, `npm install` phù hợp khi thêm, bỏ, thay đổi hoặc đồng bộ phụ thuộc trong quá trình phát triển; trong các tình huống cần thiết, nó có thể cập nhật lockfile.

Quy trình làm việc nhóm điển hình:

~~~text
Lập trình viên thay đổi phụ thuộc
        ↓
Chạy công cụ để cập nhật manifest và lockfile
        ↓
Xem Git diff + chạy kiểm thử
        ↓
Commit cả các tệp khai báo/khóa có liên quan
        ↓
CI lấy mã nguồn và chạy npm ci
        ↓
CI chạy build, test và các bước kiểm tra của dự án
~~~

Nếu chỉ commit `package.json` mà bỏ quên lockfile đã thay đổi, máy khác hoặc CI có thể lỗi do hai tệp không đồng bộ, hoặc không nhận đúng tập phiên bản mà người phát triển vừa kiểm thử.

### 5.3. Cập nhật phụ thuộc có kiểm soát

Một số lệnh thường dùng:

~~~bash
npm ls --depth=0
npm outdated
npm update
npm audit
~~~

- `npm ls --depth=0` hiển thị các gói cấp cao đang được cài đặt.
- `npm outdated` giúp nhận biết gói có phiên bản mới hơn theo thông tin registry.
- `npm update` cập nhật các gói phù hợp với ràng buộc đang khai báo; cần xem thay đổi thực tế trong manifest/lockfile.
- `npm audit` kiểm tra cảnh báo lỗ hổng đã biết dựa trên dữ liệu mà npm có thể truy cập; kết quả cần được đánh giá, không phải mọi cảnh báo đều có cùng mức ảnh hưởng.

Một cách cập nhật thận trọng là chọn gói cần nâng, xem ghi chú phát hành, dùng trình quản lý gói cập nhật, đọc Git diff của lockfile, chạy kiểm thử và kiểm tra ứng dụng hoạt động đúng ở những luồng quan trọng. Đối với thay đổi major, thường phải xem xét sửa mã nguồn.

## 6. Tại sao dùng cùng lockfile vẫn có thể cho kết quả khác?

Lockfile **giúp cải thiện tính tái lập** (reproducibility) nhưng không một mình bảo đảm hai môi trường hoạt động giống hệt nhau. Kết quả còn phụ thuộc vào các yếu tố khác:

| Yếu tố khác biệt | Ví dụ ảnh hưởng | Cách giảm rủi ro |
| --- | --- | --- |
| Phiên bản runtime và công cụ | Hai phiên bản Node.js hoặc npm xử lý một tình huống khác nhau | Quy định và đồng bộ phiên bản công cụ |
| Hệ điều hành và kiến trúc CPU | Gói có mã native hoặc phụ thuộc tùy nền tảng | Kiểm thử trên nền tảng đích, dùng image phù hợp |
| Biến môi trường và cấu hình | Thiếu biến môi trường, khác cấu hình mạng hoặc registry | Quản lý cấu hình rõ ràng, kiểm tra trong CI |
| Tập lệnh cài đặt và build | Script tải hoặc tạo thêm tệp khi cài | Kiểm soát script, công cụ build và nguồn tải |
| Nguồn gói thay đổi hoặc không truy cập được | Registry, artifact hoặc mirror bị lỗi | Dùng nguồn đáng tin cậy, bộ nhớ đệm phù hợp |

Ngoài ra, lockfile khác nhau về mức độ bảo đảm. Một số hệ sinh thái lưu thông tin kiểm tra toàn vẹn của artifact; một số cần cơ chế bổ sung để khóa hash, nguồn tải hoặc môi trường thực thi. Muốn đạt mức tái lập cao hơn, cần **khóa phiên bản runtime/công cụ, quy định môi trường build và kiểm soát đầu vào bên ngoài**.

Đặc biệt, **khóa phiên bản không đồng nghĩa với an toàn bảo mật**. Một phiên bản được khóa có thể chứa lỗ hổng chưa được phát hiện hoặc mới được công bố. Không nên “đóng băng mãi mãi”; phải có lịch đánh giá và cập nhật phụ thuộc.

## 7. Liên hệ với Python, Rust và Java

Cùng một nguyên tắc quản lý phụ thuộc có những biểu hiện khác nhau:

**Python.** Dự án có thể khai báo các phụ thuộc trong `pyproject.toml`; công cụ như uv hoặc Poetry có lockfile riêng. Với pip, `requirements.txt` có thể chứa phiên bản được cố định, chẳng hạn `requests==2.32.3`. Tuy nhiên, một danh sách do `pip freeze` tạo ra chỉ ghi trạng thái gói đang cài trong môi trường hiện tại; nó không tự động thể hiện toàn bộ ý định khai báo, nguồn tải hay bảo đảm khóa hash. Không nên coi mọi tệp `requirements.txt` đều tương đương một lockfile đầy đủ.

**Rust.** `Cargo.toml` khai báo phụ thuộc và ràng buộc phiên bản; `Cargo.lock` lưu các phiên bản đã được Cargo giải quyết. Ứng dụng thường lưu `Cargo.lock` trong Git để tái lập quá trình build; cách quản lý lockfile của thư viện cần xét mục đích phát hành và hướng dẫn Cargo.

**Java.** Maven dùng `pom.xml` để mô tả dự án và phụ thuộc; Gradle dùng các tệp cấu hình build và hỗ trợ cơ chế khóa phụ thuộc khi được bật. Không nên suy luận rằng mọi dự án Maven hoặc Gradle mặc định đều có một lockfile tương đương `package-lock.json`.

Do đó, khi tiếp nhận dự án lạ, hãy tìm ba thông tin: **manifest nằm ở đâu, công cụ nào giải quyết phụ thuộc và dự án dùng cách gì để cố định phiên bản thực tế**.

## 8. Những lỗi thường gặp và cách xử lý

### 8.1. “Máy tôi chạy được, máy bạn lại lỗi”

**Triệu chứng:** Hai người cùng lấy mã nguồn nhưng test hoặc build cho kết quả khác nhau.

**Kiểm tra:** Cả hai có cùng commit? Có cùng manifest và lockfile? Có dùng cùng runtime, công cụ quản lý gói và hệ điều hành đích? Có ai dùng lệnh cập nhật phụ thuộc khác với quy trình nhóm?

**Hướng xử lý:** Đồng bộ commit, dùng cách cài đặt theo lockfile, kiểm tra phiên bản công cụ và so sánh môi trường. Không vội kết luận lỗi nằm ở mã nguồn ứng dụng.

### 8.2. “npm ci báo lockfile không khớp”

**Nguyên nhân thường gặp:** Ai đó sửa `package.json` nhưng không cập nhật `package-lock.json` tương ứng, hoặc dùng cấu hình cài đặt khác với lúc tạo lockfile.

**Hướng xử lý:** Trong môi trường phát triển phù hợp, chạy `npm install` với cấu hình đúng để đồng bộ, xem lại thay đổi lockfile, chạy kiểm thử rồi commit các tệp cần thiết. Không sửa số phiên bản trong lockfile thủ công để né thông báo.

### 8.3. “Tôi đã sửa manifest nhưng máy vẫn dùng bản cũ”

**Nguyên nhân có thể:** Thư mục cài đặt hoặc lockfile vẫn giữ phiên bản trước; lệnh cài đặt đã dùng không thực hiện giải quyết lại theo cách người phát triển kỳ vọng.

**Hướng xử lý:** Kiểm tra phiên bản thực tế bằng `npm ls`, kiểm tra phiên bản được khóa và chủ động thực hiện thao tác cập nhật thích hợp. Nên phân biệt “được phép dùng bản mới” với “đã chuyển sang bản mới”.

### 8.4. “Merge Git làm xung đột lockfile”

**Nguyên nhân:** Hai nhánh thay đổi đồ thị phụ thuộc, nên các vùng trong lockfile cùng bị cập nhật.

**Hướng xử lý:** Hợp nhất ý định khai báo trong manifest, dùng cùng phiên bản trình quản lý gói để tạo lại lockfile hợp lệ, kiểm tra thay đổi và chạy test. Chỉ chọn bừa một phía của xung đột có thể làm mất phụ thuộc mà nhánh còn lại cần.

### 8.5. “Có lockfile rồi thì không cần cập nhật bảo mật”

Đây là hiểu nhầm. Khóa phiên bản giúp **biết ứng dụng đang sử dụng những phiên bản nào**, nhờ đó dễ truy vết và đánh giá lỗ hổng. Nhóm vẫn phải kiểm tra thông báo bảo mật, cân nhắc tác động thực tế, cập nhật và kiểm thử theo chu kỳ.

## 9. Ví dụ suy luận từng bước

Giả sử manifest của ứng dụng có khai báo:

~~~json
{
  "dependencies": {
    "example-lib": "^1.4.2"
  }
}
~~~

Giả định đây là gói minh họa và registry lần lượt có các phiên bản `1.4.2`, `1.5.0`, rồi `2.0.0`.

1. Ngày thứ nhất, bộ giải quyết chọn `1.4.2` và lockfile ghi nhận lựa chọn này.
2. Ngày thứ hai, nhà phát hành thêm `1.5.0`. Khoảng `^1.4.2` cho phép `1.5.0`, nhưng một lượt cài đặt dùng lockfile hiện tại vẫn theo `1.4.2`.
3. Ngày thứ ba, nhà phát hành thêm `2.0.0`. Phiên bản này **không** nằm trong khoảng `^1.4.2`.
4. Khi nhóm muốn chuyển sang `1.5.0`, họ thực hiện thao tác cập nhật phù hợp, ghi nhận lockfile mới và chạy kiểm thử.
5. Khi muốn chuyển sang `2.0.0`, họ cần đổi ràng buộc cho phép major 2 và đánh giá các thay đổi không tương thích.

Bài toán cần nhớ: **manifest xác định miền phiên bản hợp lệ; resolver chọn một nghiệm; lockfile ghi lại nghiệm đã chọn; kiểm thử xác nhận nghiệm đó phù hợp với ứng dụng.**

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Nếu ứng dụng chỉ khai báo ba gói trực tiếp, tại sao khi cài có thể xuất hiện nhiều gói hơn?

*Gợi ý trả lời:* Mỗi gói trực tiếp có thể cần thêm các phụ thuộc gián tiếp; quá trình giải quyết phải xét toàn bộ đồ thị.

**Câu 2.** Vì sao hai máy cùng `package.json` vẫn có thể nhận phiên bản thư viện khác nhau?

*Gợi ý trả lời:* Manifest có thể khai báo khoảng phiên bản; khi giải quyết tại thời điểm khác nhau, công cụ có thể chọn các phiên bản khác nhau nếu không dùng chung một trạng thái khóa phù hợp.

**Câu 3.** Sau khi thay đổi phụ thuộc, vì sao cần đưa lockfile vào phần review?

*Gợi ý trả lời:* Lockfile cho thấy toàn bộ lựa chọn phiên bản, kể cả các gói gián tiếp đã thay đổi; đây là đầu vào quan trọng của build và kiểm thử.

**Câu 4.** Có `Cargo.lock` hoặc `package-lock.json` thì có bảo đảm chạy giống nhau trên mọi hệ điều hành không?

*Gợi ý trả lời:* Không. Runtime, kiến trúc CPU, gói native, script cài đặt và cấu hình môi trường vẫn có thể tạo khác biệt.

**Câu 5.** Nếu một thư viện bị phát hiện có lỗ hổng, xóa lockfile có phải giải pháp tốt không?

*Gợi ý trả lời:* Không. Cần xác định gói/phiên bản bị ảnh hưởng, chọn bản sửa phù hợp, giải quyết lại phụ thuộc bằng công cụ, kiểm tra thay đổi và chạy thử. Xóa lockfile tùy tiện có thể khiến hàng loạt gói đổi phiên bản ngoài kế hoạch.

## Ghi nhớ

- **Trình quản lý gói** giúp tìm, giải quyết và cài đặt đồ thị phụ thuộc.
- **Manifest** thể hiện gói và khoảng phiên bản dự án chấp nhận; **lockfile** ghi kết quả phiên bản đã giải quyết, bao gồm phụ thuộc gián tiếp khi công cụ hỗ trợ.
- **Cài đặt theo lockfile**, quản lý những thay đổi phụ thuộc bằng Git và chạy kiểm thử giúp nhóm giảm sai lệch giữa các môi trường.
- **Lockfile là một phần của kiểm soát môi trường**, cần kết hợp quản lý runtime, nền tảng, nguồn gói và cập nhật bảo mật để phát triển phần mềm ổn định.
