# Allowlist executable

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **allowlist executable**: chỉ cho ứng dụng khởi chạy một tập chương trình đã được phê duyệt, theo **mục đích nghiệp vụ**, thay vì nhận lệnh hoặc tên binary tùy ý từ người dùng.
- Phân biệt ba ranh giới: **chọn executable**, **truyền arguments**, và **môi trường/quyền thực thi**; hiểu vì sao bảo vệ một ranh giới không tự bảo vệ hai ranh giới còn lại.
- Nhận diện OS command injection do ghép dữ liệu vào shell command, rủi ro **argument/option injection** ngay cả khi không dùng shell, và nguy cơ **PATH hijacking**, executable giả mạo, symlink hoặc wrapper script.
- Thiết kế registry cho phép `action → absolute executable path + fixed arguments + argument schema` phía server; xác minh file input, quyền tenant, timeout và quota.
- Áp dụng an toàn hơn với Node.js `execFile`/`spawn`, Python `subprocess.run` và Java `ProcessBuilder`.
- Xây test xác minh lựa chọn executable không bị đổi bởi input, shell không được gọi ngầm, tùy chọn không bị chèn và mọi tác vụ luôn chạy với quyền tối thiểu.

Bài thuộc chương **OS command injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu khi dữ liệu không tin cậy bị diễn giải thành SQL/NoSQL query, lệnh hệ điều hành, LDAP/XPath, template, HTML/XSS hoặc chỉ thị cho AI. Trọng tâm tại đây là **đường đi từ yêu cầu của người dùng đến tiến trình hệ điều hành** và cách giữ executable dưới quyền kiểm soát của ứng dụng.

## 1. Allowlist executable là gì?

**Executable** là tệp chương trình, runtime hoặc script mà hệ điều hành có thể khởi chạy dưới một cách thức cụ thể. Ví dụ một dịch vụ có thể cần tính checksum cho file upload, đọc metadata ảnh hoặc xử lý tài liệu.

**Allowlist executable** là danh sách những executable **được phép** khởi chạy, cùng chính sách ai được yêu cầu, tham số nào được truyền và môi trường thực thi ra sao.

Ví dụ API nghiệp vụ không nên nhận:

~~~json
{
  "command": "any-program",
  "arguments": ["any", "arguments"]
}
~~~

Thay vào đó, API có thể chỉ nhận:

~~~json
{
  "action": "checksum_uploaded_file",
  "uploadId": "u_7yXn92"
}
~~~

Backend tự chọn executable cụ thể, dựa trên registry được quản lý bằng mã/cấu hình tin cậy:

~~~text
action = checksum_uploaded_file
    → executable cố định: /usr/bin/sha256sum
    → đối số bắt buộc: --, đường dẫn upload do server xác định
    → auth: chỉ file của tenant/người gọi
    → process: không qua shell, quyền thấp, timeout, quota
~~~

Người gọi **không** được truyền đường dẫn binary, tên shell, đoạn script, danh sách tùy chọn raw hoặc đối số được hiểu như cú pháp điều khiển chương trình.

**Cốt lõi:** Allowlist executable không đơn thuần là kiểm tra tên file có nằm trong danh sách hay không. Nó là một **hợp đồng thực thi** xác định chính xác chương trình và khả năng mà ứng dụng được phép trao cho caller.

## 2. Ba lớp phải được phân biệt

| Lớp | Câu hỏi | Biện pháp chính |
| --- | --- | --- |
| **Executable selection** | Ứng dụng được chạy **chương trình nào**? | Action enum → đường dẫn tuyệt đối đã phê duyệt; bảo vệ file binary |
| **Argument construction** | Chương trình nhận **tham số nào** và diễn giải chúng ra sao? | Argument array; fixed options; validate value; `--` nếu tool hỗ trợ |
| **Execution environment** | Chạy **ở đâu, với quyền gì, kế thừa biến môi trường nào**? | Least privilege, cwd/env kiểm soát, filesystem isolation, timeout/quota |

Ví dụ một ứng dụng chỉ cho phép `/usr/bin/sha256sum` vẫn có thể mắc lỗi nếu nó:

- Chạy chương trình thông qua `sh -c` với đường dẫn input ghép chuỗi.
- Cho người dùng chọn raw argument bắt đầu bằng `-`, khiến tool coi đó là option.
- Đọc file bên ngoài phạm vi tenant do backend chấp nhận đường dẫn tùy ý.
- Cho một actor không tin cậy thay thế chính tệp executable hoặc wrapper.
- Chạy bằng tài khoản có quyền đọc mọi dữ liệu trên máy chủ.

Do đó, một kiểm tra kiểu `allowedExecutables.includes(command)` là **bước khởi đầu**, không phải toàn bộ giải pháp.

~~~mermaid
flowchart TD
    U["Client: action, resource ID"] --> V["Validate schema và authorization"]
    V --> R["Registry action → executable cố định"]
    R --> A["Xây argument array từ template server"]
    A --> E["Cwd/env cố định + least privilege + timeout"]
    E --> P["API tạo tiến trình không qua shell"]
    P --> O["Executable đã phê duyệt"]
    U -. "Không được chọn binary/path/raw shell" .-> X["Lệnh tùy ý"]
    X -. "Bị loại bỏ bởi hợp đồng" .-> P
~~~

## 3. Vì sao ghép chuỗi vào shell nguy hiểm?

Trong hệ POSIX, shell như `sh` hoặc `bash` đọc **ngôn ngữ lệnh**: biến, phân tách từ, pipeline, redirection, substitution, toán tử điều khiển. Ký tự đặc biệt có thể thay đổi cách shell hiểu một chuỗi.

Ví dụ minh họa **cố ý không an toàn**:

~~~js
const { exec } = require("node:child_process");

// Không dùng trong sản phẩm.
function checksumUnsafe(fileName) {
  exec("sha256sum /srv/uploads/" + fileName, (err, stdout) => {
    // ...
  });
}
~~~

`exec` trên Node.js chạy chuỗi qua shell. Khi `fileName` được ghép vào lệnh, đầu vào không còn được ràng buộc như một phần tên file; nó có thể ảnh hưởng cú pháp shell. Điều này là **OS command injection**.

Một cách ghép chuỗi khác cũng rủi ro:

~~~python
# KHÔNG AN TOÀN: biến không tin cậy được đưa vào shell command.
subprocess.run(
    "sha256sum /srv/uploads/" + filename,
    shell=True
)
~~~

Việc tự thêm dấu nháy vào `filename` hoặc xóa vài ký tự như `;`, `&` không thay cho cơ chế an toàn. Shell có nhiều quy tắc quoting/expansion tùy hệ điều hành, shell và cách gọi.

**Phòng vệ ưu tiên:** Nếu có thể, **không gọi chương trình hệ điều hành** mà dùng thư viện trực tiếp. Nếu nghiệp vụ bắt buộc phải chạy tiến trình, lựa chọn executable và truyền argument qua API **không qua shell**.

## 4. Không có shell vẫn cần allowlist executable

Node.js có thể chạy một executable cụ thể mà không phân tích chuỗi như ngôn ngữ shell:

~~~js
const { execFile } = require("node:child_process");

execFile(
  "/usr/bin/sha256sum",
  ["--", "/srv/app/uploads/u_7yXn92"],
  { shell: false },
  callback
);
~~~

Trong ví dụ Linux với GNU `sha256sum`:

- Đường dẫn executable là **hằng số tuyệt đối** do server cấu hình.
- `execFile` không dùng shell theo mặc định; cấu hình `shell: false` làm rõ ý định.
- Arguments là **mảng**, không phải một chuỗi shell cần parser phân tách.
- `--` là dấu kết thúc option được tiện ích này hỗ trợ; phần sau được xem là tên file, không phải tùy chọn.

Tuy nhiên, đây mới là thiết kế gọi tiến trình. Nó **không chứng minh** đường dẫn file thuộc quyền người gọi hay filesystem an toàn. Trong sản phẩm thực, đường dẫn phải được tra từ ID do server cấp và có kiểm tra quyền/tính toàn vẹn riêng.

**Lưu ý:** Dấu `--` không phải quy ước được mọi công cụ hỗ trợ hoặc hỗ trợ ở mọi vị trí. Phải kiểm tra help/tài liệu của **chính executable và phiên bản** đang dùng.

## 5. Chọn action nghiệp vụ thay vì nhận tên executable

Cách thiết kế tốt là ánh xạ khóa công khai từ request sang **chức năng hẹp**:

| Action công khai | Executable tin cậy | Arguments do server tạo | Quyền cần |
| --- | --- | --- | --- |
| `checksum_uploaded_file` | `/usr/bin/sha256sum` | `["--", storedFilePath]` | Đọc file upload thuộc tenant |
| `inspect_media` | Đường dẫn cố định tới chương trình kiểm tra media đã phê duyệt | Chỉ option đọc metadata và một file do server tra | Đọc file đã qua policy |
| `render_thumbnail` | Công cụ xử lý ảnh/phương án thư viện đã kiểm chứng | Option cố định, output vào thư mục được kiểm soát | Đọc input, ghi output sandbox |
| `export_report` | Worker chuyên dụng hoặc thư viện nội bộ | Tham số truy vấn/format theo hợp đồng | Quyền xuất dữ liệu tương ứng |

Không cần cho client biết đường dẫn executable. Một endpoint REST như `POST /uploads/{id}/checksum` còn có thể hẹp hơn một API `POST /run-tool` với trường `action`.

### Registry phía server

~~~js
const ACTIONS = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function selectAction(rawAction) {
  if (typeof rawAction !== "string" ||
      !Object.hasOwn(ACTIONS, rawAction)) {
    throw new Error("Unsupported action");
  }

  return ACTIONS[rawAction];
}
~~~

Không dùng request như sau:

~~~js
// KHÔNG PHÙ HỢP: command vẫn do client tự chọn.
const executable = req.body.executable;
execFile(executable, req.body.args);
~~~

Kể cả command được gọi bằng `execFile` với `shell: false`, client đang được trao quyền chọn executable. Nếu client chọn một chương trình thông dịch, trình quản lý hệ thống hoặc công cụ chạy lệnh, hậu quả có thể rất rộng mà không cần dấu `;` của shell.

**Quy tắc:** Người dùng chọn một **khả năng nghiệp vụ được cấp phép**, không chọn một ngôn ngữ lệnh hoặc runtime tùy ý.

## 6. Vì sao phải dùng đường dẫn tuyệt đối đến executable?

Khi gọi một executable chỉ bằng tên như `"convert"` hoặc `"tool"`, hệ điều hành/runtime có thể tra cứu theo `PATH` hoặc một cơ chế tìm file khác. Nếu các thư mục trong quá trình tìm kiếm bị người không tin cậy kiểm soát, một binary giả có thể được chọn.

Anti-pattern:

~~~js
// Có thể phụ thuộc PATH của môi trường.
execFile("sha256sum", ["--", storedPath], callback);
~~~

Tốt hơn:

~~~js
execFile(
  "/usr/bin/sha256sum",
  ["--", storedPath],
  { shell: false },
  callback
);
~~~

Đường dẫn tuyệt đối giúp tránh phụ thuộc vào tìm kiếm tên binary, nhưng **không tự chứng minh file là đáng tin**. Nếu tệp `/usr/bin/sha256sum` hoặc một thành phần thư mục của nó có thể bị actor ngoài ý muốn thay thế, vẫn có rủi ro.

Các kiểm tra ở thời điểm build/deploy/vận hành:

1. Binary đến từ package/image/artifact nguồn tin cậy.
2. Thư mục chứa binary và bản thân binary **không cho principal chạy dịch vụ hoặc người dùng ngoài ý muốn sửa**.
3. File là executable dự kiến, không phải symlink tới đường dẫn có thể bị sửa nếu kiến trúc không kiểm soát được.
4. Đường dẫn thực tế phù hợp với máy chủ/container/OS đang triển khai.
5. Nếu dùng hash/signature/integrity verification, quy trình kiểm tra diễn ra ở nơi đáng tin và cần xử lý vấn đề thay đổi file sau bước kiểm tra.
6. Không tự fallback sang binary cùng tên ở PATH khi đường dẫn chính không tồn tại.

Trong sản phẩm chạy đa nền tảng, registry có thể được khai báo **theo môi trường triển khai được kiểm soát**. Không nhận registry path từ request và không đoán binary bằng cách quét toàn bộ filesystem rồi chọn cái “gần đúng”.

## 7. Không dùng prefix hoặc substring để xác nhận executable

Một allowlist cần so khớp **identity đã chọn**, không so khớp mơ hồ một đường dẫn string.

Ví dụ sai:

~~~js
// KHÔNG NÊN: một path bắt đầu đúng prefix chưa chắc là executable được phép.
if (command.startsWith("/usr/bin/safe")) {
  execFile(command, args);
}
~~~

Tương tự:

~~~js
// KHÔNG NÊN coi kiểm tra tên nền là danh sách thực thi an toàn.
if (command.includes("ffmpeg")) {
  execFile(command, args);
}
~~~

Lý do:

- Prefix có thể khớp thêm tên tệp khác ngoài ý định.
- Đường dẫn tương đối, segment, symlink, mount và các quy tắc case-insensitive có thể làm khác ý nghĩa.
- Hai binary cùng basename có thể đến từ nguồn hoặc phiên bản khác nhau.
- Một executable hợp lệ về tên nhưng đổi nội dung giữa thời điểm kiểm tra và thời điểm chạy là vấn đề **filesystem integrity**.

Thay vì nhận `command` rồi hỏi “đường dẫn này có trông giống allowlist?”, hãy **không nhận command từ đầu vào**. Dùng action enum để lấy ra một executable path **do ứng dụng sở hữu**.

## 8. Script interpreter và shell cũng là executable

Một đường dẫn đến `/bin/bash`, `/usr/bin/python3`, `node`, `powershell.exe` hoặc `cmd.exe` là một executable. Nếu allowlist chứa interpreter rồi cho client truyền raw script, code, `-c` hoặc `-e`, client có thể được trao quyền thực thi lệnh tùy ý.

Ví dụ không an toàn:

~~~js
const interpreter = "/usr/bin/python3";

// Dù binary cố định, code chạy lại đến từ client.
execFile(interpreter, ["-c", req.body.pythonCode], {
  shell: false
});
~~~

Vấn đề không phải shell metacharacters, mà là **ngữ nghĩa executable**: interpreter được thiết kế để thực thi mã nhận được. `execFile` không làm đoạn code trong `python -c` trở thành dữ liệu vô hại.

Hướng thiết kế:

- Nếu cần chạy script, giữ script ở một đường dẫn **do ứng dụng quản lý, versioned, immutable**, được review và không cho client tự sửa.
- Client chỉ cung cấp những **tham số nghiệp vụ** mà script validate và sử dụng đúng như dữ liệu.
- Không nhận script path từ input, không nhận code text raw.
- Đánh giá quyền, cwd, env, hệ thống file và tác dụng của script như một thành phần được tin cậy riêng.
- Nếu sản phẩm thật sự cần chạy code do người dùng cung cấp, đó là một **bài toán sandbox thực thi mã** với cách ly, quota, quyền cực thấp và threat model riêng, không phải trường hợp “đã allowlist executable nên an toàn”.

Tương tự, allowlist một công cụ có khả năng chạy plugin, hook, subcommand hoặc tải module cũng cần kiểm soát **những chức năng bên trong** mà arguments có thể kích hoạt.

## 9. Argument injection: tách argv chưa phải kết thúc

Ngay cả khi không đi qua shell, **chương trình đích tự parse arguments của nó**. Một phần tử bắt đầu bằng `-` có thể được hiểu là **tùy chọn** thay vì dữ liệu.

Ví dụ khái niệm:

~~~js
// Binary cố định, shell không chạy.
// Nhưng userProvidedPath có thể được công cụ hiểu là option
// nếu nó bắt đầu bằng dấu gạch ngang và tool hỗ trợ cách parse đó.
execFile(
  "/usr/bin/example-tool",
  [userProvidedPath],
  { shell: false },
  callback
);
~~~

Đây là **argument/option injection**, khác với **shell command injection**. Một executable vẫn có thể nhận nhiều option gây thay đổi hành vi: thay file output, chọn config, kích hoạt plugin, điều chỉnh mạng hoặc thực thi tác vụ bổ sung.

### Cách xử lý

1. **Cố định option** theo từng tác vụ nghiệp vụ, không nhận raw argv từ client.
2. **Validate argument theo ngữ nghĩa**: một ID file, enum format, số lượng, kích thước hoặc timeout, không phải “mọi chuỗi”.
3. Dùng `--` trước tên file nếu **chương trình đích và vị trí argument thực sự hỗ trợ**.
4. Dùng **đường dẫn tuyệt đối** tới file do server sở hữu, không dùng tên file raw từ client.
5. Với tool hỗ trợ `stdin` cho dữ liệu, cân nhắc truyền dữ liệu qua luồng chuẩn thay vì để nó được parser option xem như argument.
6. Kiểm tra các option hoặc chuỗi giá trị có thể có ngữ nghĩa đặc biệt như `@response-file`, `-` biểu thị stdin/stdout, URI, glob hoặc config file — tùy tool.
7. Không dùng `--` như bảo đảm chung: một số công cụ không hỗ trợ, hoặc subcommand parser có quy tắc riêng.

**Phòng vệ theo ngữ nghĩa tool** quan trọng không kém allowlist executable. Cần đọc tài liệu của từng executable được phê duyệt, ít nhất là các cách nó nhận input và tác động tới hệ thống.

## 10. Phân biệt shell syntax, argv và ngữ nghĩa chương trình

| Trường hợp | Parser xem input như gì? | Rủi ro | Hướng bảo vệ |
| --- | --- | --- | --- |
| `exec("tool " + input)` | Shell parser | Shell command injection | Không truyền qua shell; argv array |
| `execFile(fixedExe, [input])` | Tool argument parser | Option/argument injection | Fixed options, validate, `--` nếu hỗ trợ |
| `execFile(userExe, args)` | OS process loader | Chạy executable ngoài allowlist | Action → fixed executable |
| `execFile(python, ["-c", code])` | Python parser | Thực thi code do client đưa | Không nhận raw code |
| `execFile(tool, ["--config", configPath])` | Parser/config của tool | Load cấu hình ngoài ý muốn | Config path cố định, file tin cậy |
| `execFile(tool, [storedPath])` | Filesystem + tool parser | Đọc/ghi file trái quyền | Quản lý file theo server ID, kiểm tra quyền/path |
| `execFile(tool, args, { env })` | Environment / loader / tool | Môi trường thay đổi hành vi | Env được tạo từ allowlist |

Không gọi mọi lỗi là “shell injection”. Phân biệt đúng parser giúp chọn đúng biện pháp ngăn ngừa.

## 11. Xây một command plan chỉ từ dữ liệu tin cậy

Một **command plan** mô tả chương trình và arguments đã được kiểm soát, tách khỏi việc thực thi thực tế. Cách này giúp review và unit test không cần khởi chạy tiến trình.

~~~js
const EXEC_REGISTRY = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function buildChecksumPlan(storedFilePath) {
  if (typeof storedFilePath !== "string" ||
      !storedFilePath.startsWith("/srv/app/uploads/")) {
    // Chỉ là sanity check; kiểm tra filesystem thực ở lớp file.
    throw new Error("Unexpected stored path");
  }

  const spec = EXEC_REGISTRY.checksum_uploaded_file;

  return {
    executable: spec.executable,
    args: [...spec.fixedArgs, storedFilePath],
    shell: false
  };
}
~~~

**Giới hạn của ví dụ:** `startsWith` ở đây **không đủ để kiểm soát path traversal/symlink**. Nó chỉ giúp minh họa việc plan không chọn executable theo input. Trong code thực, đường dẫn phải lấy từ record đã xác thực quyền, canonicalize/kiểm tra phạm vi và bảo vệ chống thay đổi sau khi kiểm tra. Không dùng hàm này như “trình kiểm tra đường dẫn an toàn” độc lập.

### Vì sao tách plan khỏi runner?

- Unit test có thể quan sát `executable` và `args` mà không chạy binary.
- Một nơi duy nhất chịu trách nhiệm quyết định binary và option.
- Các endpoint không phải tự build command string rải rác.
- Có thể áp thêm giới hạn thời gian, output, cwd, env và quyền ở runner.
- Dễ tìm code path nào cố ý dùng shell và đưa ra quyết định loại bỏ nó.

## 12. Ví dụ Node.js hoàn chỉnh: checksum file đã lưu

Đây là một mô hình Linux minh họa với **GNU sha256sum**. Sản phẩm thực cần điều chỉnh thư mục, quyền, kho upload và timeout theo môi trường.

### 12.1. Đường đi đầu vào

~~~text
POST /uploads/:uploadId/checksum
        ↓
Kiểm tra authentication + permission uploads:read
        ↓
Truy vấn metadata file theo ID do server quản lý
        ↓
Kiểm tra ownership/tenant, file status, kích thước
        ↓
Xác định đường dẫn thực trong thư mục upload được kiểm soát
        ↓
execFile("/usr/bin/sha256sum", ["--", trustedPath], fixed options)
        ↓
Parse output có giới hạn và trả checksum
~~~

### 12.2. Code minh họa

~~~js
const { execFile } = require("node:child_process");
const { promisify } = require("node:util");
const fs = require("node:fs/promises");
const path = require("node:path");

const execFileAsync = promisify(execFile);
const UPLOAD_ROOT = "/srv/app/uploads";

const COMMANDS = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function withinDirectory(parent, candidate) {
  const relative = path.relative(parent, candidate);
  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

async function checksumUploadedFile(principal, uploadId, uploadsRepo) {
  if (typeof uploadId !== "string" ||
      !/^u_[A-Za-z0-9_-]{1,64}$/.test(uploadId)) {
    throw new Error("Invalid uploadId");
  }

  if (!principal.permissions.includes("uploads:read")) {
    throw new Error("Forbidden");
  }

  const upload = await uploadsRepo.findById(uploadId);
  if (!upload || upload.tenantId !== principal.tenantId ||
      upload.status !== "READY") {
    // Không lộ thông tin file ngoài tenant cho client.
    throw new Error("Not found");
  }

  // upload.storagePath phải do server tạo khi nhận upload,
  // không được ghi nguyên request.filePath vào database.
  const root = await fs.realpath(UPLOAD_ROOT);
  const storedPath = await fs.realpath(upload.storagePath);

  if (!withinDirectory(root, storedPath)) {
    throw new Error("Stored file path outside upload root");
  }

  const command = COMMANDS.checksum_uploaded_file;

  const { stdout } = await execFileAsync(
    command.executable,
    [...command.fixedArgs, storedPath],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LC_ALL: "C"
      },
      timeout: 5000,
      maxBuffer: 8192
    }
  );

  // GNU sha256sum in ra SHA-256 dạng hex trước hai ký tự phân cách.
  const match = /^([a-fA-F0-9]{64})[ \t]/.exec(stdout);
  if (!match) {
    throw new Error("Unexpected checksum output");
  }

  return match[1].toLowerCase();
}
~~~

Trong ví dụ:

1. Client chỉ gửi **upload ID** có format hẹp, không gửi command, binary path hoặc file path.
2. Upload record được tra từ repository và kiểm tra **tenant + permission + trạng thái**.
3. Đường dẫn thực phải nằm trong root do server kiểm soát.
4. Registry chứa executable **cố định** và fixed arguments.
5. `execFile` chạy không qua shell và có `timeout`, `maxBuffer`, `cwd`, `env` cố định.
6. Output được parse theo hợp đồng hẹp thay vì trả nguyên stdout/stderr tùy ý.
7. Không tự rơi về một công cụ khác nếu executable bị thiếu.

### Những giới hạn vẫn cần xử lý trong production

- **TOCTOU/race:** `realpath` và kiểm tra phạm vi diễn ra trước khi tool mở file. Nếu actor không tin cậy có thể sửa/đổi symlink trong thư mục ở giữa hai thời điểm, vẫn có nguy cơ. Cần bảo vệ thư mục lưu trữ, dùng file immutable hoặc mô hình file descriptor/worker phù hợp khi threat model yêu cầu.
- **Hardlink/mount và quyền đọc:** Chỉ kiểm tra string/path không bảo đảm một nội dung file được phép đọc. Hệ thống lưu trữ và quyền Unix/container phải bảo vệ nguồn thực tế.
- **Kích thước file:** Tính checksum có thể tốn I/O; áp giới hạn dung lượng upload, tần suất và concurrency.
- **Timeout:** Khi tool spawn child/grandchild, cơ chế timeout của một API không nhất thiết hủy sạch toàn bộ process tree; cần policy kill process group/worker isolation nếu công cụ có thể tạo tiến trình con.
- **Executable integrity:** File `/usr/bin/sha256sum` và thư mục cha không được writable bởi principal dịch vụ hay người không tin cậy.
- **Response privacy:** Không trả nguyên đường dẫn nội bộ, environment hoặc stderr nếu không cần; xử lý mã lỗi và theo dõi audit phù hợp.

Mục đích của code là minh họa **tập hợp các lớp phòng vệ**. Nó chưa chạy trên môi trường dự án và không phải thư viện bảo mật độc lập có thể copy nguyên xi cho mọi filesystem.

## 13. Python subprocess: truyền argument list và executable cố định

Trong Python, tránh `shell=True` cho các tác vụ có dữ liệu bên ngoài. Dùng một danh sách arguments và đường dẫn executable tuyệt đối:

~~~python
import os
import re
import subprocess
from pathlib import Path

EXECUTABLE = "/usr/bin/sha256sum"
UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)

def checksum_file(storage_path: str) -> str:
    # storage_path đến từ lookup đã xác minh quyền, không từ raw HTTP.
    candidate = Path(storage_path).resolve(strict=True)

    if candidate == UPLOAD_ROOT or UPLOAD_ROOT not in candidate.parents:
        raise ValueError("File outside allowed root")

    completed = subprocess.run(
        [EXECUTABLE, "--", str(candidate)],
        shell=False,
        cwd="/srv/app/work",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        capture_output=True,
        text=True,
        timeout=5,
        check=True
    )

    token = completed.stdout.split(maxsplit=1)[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise ValueError("Unexpected checksum output")
    return token.lower()
~~~

Điểm giống Node.js:

- Command là một **list**, không phải string cho shell parser.
- Executable tuyệt đối được xác định từ mã/registry server.
- File path là **dữ liệu đã được tra và kiểm quyền**, không phải một lệnh.
- Env/cwd và timeout có giới hạn.
- Stdout được kiểm tra định dạng.

**Lưu ý:** `subprocess.run(..., shell=False)` không ngăn một tool tự diễn giải arguments như mã hoặc tùy chọn. Cơ chế `resolve` và kiểm tra parent cũng không loại bỏ mọi rủi ro race trên filesystem có actor không tin cậy. Cần thêm giới hạn về size, quyền và ownership của file.

### Khi nào nên dùng stdin?

Nếu tiện ích có API nhận bytes qua standard input và không cần file path, có thể giảm bề mặt xử lý tên file. Nhưng phải:

- Xác định tool sẽ đọc dữ liệu qua stdin theo **cú pháp cố định**.
- Giới hạn bytes truyền và thời gian chờ.
- Không chuyển raw dữ liệu thành script/commands cho interpreter.
- Tránh deadlock khi đồng thời đọc stdout/stderr.
- Kiểm soát đầu ra như dữ liệu không tin cậy.

Truyền qua stdin **không tự biến một interpreter nhận script thành an toàn**. Ngữ nghĩa của executable vẫn quyết định điều gì được thực thi.

## 14. Java ProcessBuilder: chọn binary và args tách biệt

Java có `ProcessBuilder` cho phép truyền executable và từng argument như một danh sách.

~~~java
import java.io.File;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public final class FileChecksumRunner {
    private static final String EXEC = "/usr/bin/sha256sum";

    public static void run(Path trustedPath) throws Exception {
        // trustedPath phải đến từ lookup và authorization đã hoàn tất.
        ProcessBuilder pb = new ProcessBuilder(
            EXEC,
            "--",
            trustedPath.toString()
        );

        pb.directory(new File("/srv/app/work"));
        pb.environment().clear();
        pb.environment().put("PATH", "/usr/bin:/bin");
        pb.environment().put("LC_ALL", "C");

        // Ví dụ bỏ output để tránh pipe bị đầy khi không cần đọc kết quả.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = pb.start();
        boolean finished = process.waitFor(5, TimeUnit.SECONDS);

        if (!finished) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Tool timeout");
        }

        if (process.exitValue() != 0) {
            throw new IllegalStateException("Tool failed");
        }
    }
}
~~~

Ví dụ này **không trả checksum** vì intentionally bỏ stdout/stderr; nó chỉ minh họa cách khởi chạy bằng mảng argv và kiểm soát timeout. Nếu ứng dụng cần đọc output, phải tiêu thụ các luồng đúng cách, có giới hạn kích thước và tránh tình trạng process chờ do pipe đầy.

Đối với phiên bản Java hoặc môi trường cụ thể, kiểm tra hỗ trợ của `ProcessBuilder.Redirect.DISCARD` và các cơ chế quản lý tiến trình con. Trên Windows, đường dẫn executable, extension và quy tắc tạo process khác Linux; không copy nguyên đường dẫn POSIX.

## 15. Windows: tránh nhầm Process API với shell/batch

OS command injection có sự khác biệt đáng kể giữa POSIX và Windows.

Trên Windows:

- `cmd.exe /c` và PowerShell `-Command` nhận **ngôn ngữ lệnh**; không an toàn nếu nhận raw text từ client.
- Batch file `.bat`, `.cmd` và một số wrapper có thể được thực thi thông qua cơ chế shell/cmd; không nên suy rằng “không tự đặt `shell: true`” sẽ đảm bảo dữ liệu không bao giờ đi qua một interpreter.
- Quy tắc quoting và phân tách command line của Windows khác POSIX, đồng thời từng chương trình có thể tự parse `argv` theo quy tắc riêng.
- Đường dẫn chương trình và thư mục làm việc cần được kiểm soát; không gọi tên chương trình mà để môi trường tự tìm trong các vị trí có thể ghi.
- Biến môi trường và cách loader tìm thư viện/plugin cũng có thể làm thay đổi executable được chạy hoặc hành vi chương trình.

Hướng bảo vệ:

1. Ưu tiên **native executable đã phê duyệt** với đường dẫn tuyệt đối và API tạo process được hỗ trợ trên Windows.
2. Không dùng raw `cmd /c` hoặc PowerShell command string từ user input.
3. Nếu chương trình buộc đi qua wrapper/batch, review **toàn bộ wrapper và quoting**, đồng thời cân nhắc thay bằng native binary hoặc API thư viện.
4. Kiểm thử đúng phiên bản OS, runtime và tool thực tế; không lấy kết quả test Linux làm chứng cứ cho Windows.

Đối với mọi nền tảng, bài toán thiết kế vẫn là: **chọn executable theo action phía server, truyền dữ liệu ở kênh được định nghĩa, không trao điều khiển mã/cú pháp tùy ý**.

## 16. PATH, cwd và environment: nguồn điều khiển gián tiếp

Allowlist chỉ đúng executable path chưa đủ nếu môi trường cho phép phần mềm chạy với hành vi khác ngoài ý định.

### 16.1. PATH và current working directory

Các công cụ có thể gọi tiếp chương trình con bằng basename. Khi đó, dù tiến trình đầu tiên được gọi bằng đường dẫn tuyệt đối, **tiến trình con** có thể vẫn dùng `PATH`. Một cwd writable có thể làm chương trình đọc config/relative files ngoài ý muốn.

Hướng xử lý:

- Chọn cwd **cố định và có quyền phù hợp**, tránh thư mục upload do client ghi.
- Tạo environment **theo allowlist** thay vì nhận `env` từ client.
- Nếu executable cần chạy công cụ con, review cách nó tìm binary phụ thuộc và fixed child-tool paths khi có thể.
- Không tin biến `PATH` do request, shell profile hoặc container image không được quản lý truyền vào.

### 16.2. Các biến môi trường có thể ảnh hưởng hành vi

Tùy chương trình và nền tảng, những biến như `PATH`, `HOME`, `TMPDIR`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS` hoặc biến cấu hình riêng của tool có thể ảnh hưởng tìm module, load thư viện, đọc cấu hình hoặc đường dẫn lưu tệp.

Không phải biến nào cũng có hiệu lực với mọi executable, nhưng nguyên tắc review là:

- **Không truyền nguyên `process.env` cộng thêm trường env do client cung cấp** cho tiến trình cần cô lập.
- Tạo tập biến môi trường tối thiểu mà executable thực sự cần, theo tài liệu của nó.
- Không để secret của dịch vụ không liên quan thừa hưởng sang child process.
- Kiểm soát thư mục tạm, HOME/config và quyền ghi của executable.
- Xác minh tool không tự đọc thêm cấu hình từ các vị trí writable ngoài ý muốn.

### 16.3. Symlink và thay thế executable

Ngay cả đường dẫn tuyệt đối có thể trỏ qua symlink. Nếu actor không tin cậy có thể đổi target hoặc binary file sau thời điểm kiểm tra, allowlist theo string không bảo đảm đúng code sẽ chạy.

Bảo vệ bằng quyền filesystem, image immutable, quản lý package/version và cơ chế khởi chạy phù hợp. Không dùng một lệnh `realpath` đơn lẻ như bằng chứng tuyệt đối để ngăn race nếu cây thư mục có thể bị thay đổi đồng thời.

## 17. File path và dữ liệu đầu vào: allowlist executable chưa giải quyết hết

Một executable hợp lệ có thể đọc/ghi mọi file mà tài khoản chạy nó được phép truy cập. Nếu người dùng được chọn raw path, ứng dụng có thể bị **path traversal**, đọc nhầm dữ liệu hoặc ghi đè file.

Anti-pattern:

~~~json
{
  "action": "checksum_uploaded_file",
  "path": "../../config/secrets.txt"
}
~~~

Ngay cả khi executable là `/usr/bin/sha256sum` và argv được truyền riêng, đường dẫn này **không thuộc hợp đồng của chức năng checksum upload**.

Hướng tốt hơn:

1. Client chỉ gửi **ID tài nguyên**.
2. Ứng dụng tìm metadata file từ storage/database do server quản lý.
3. Kiểm tra owner/tenant, quyền và trạng thái tài nguyên.
4. Lấy đường dẫn lưu trữ do server tạo, không dùng tên file client làm đường dẫn nội bộ.
5. Kiểm tra file nằm trong phạm vi storage được cho phép; bảo vệ chống symlink/hardlink, race và mount theo threat model.
6. Chạy tool bằng tài khoản chỉ đọc dữ liệu cần thiết; không cho quyền đọc credential, khóa hoặc file hệ thống không liên quan.

Đừng coi `path.normalize`, `basename`, `startsWith(uploadDir)` hoặc regex tên file là **cơ chế phân quyền**. Chúng có thể là bước hỗ trợ, nhưng quyền được xác định dựa trên chủ thể, tài nguyên và cấu trúc lưu trữ thực tế.

## 18. Allowlist tên file và allowlist executable là hai việc khác nhau

Các khái niệm dễ bị lẫn:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Executable allowlist** | Chương trình nào được khởi chạy? | Chỉ `/usr/bin/sha256sum` |
| **Action allowlist** | Tính năng nào được gọi? | `checksum_uploaded_file` |
| **Argument allowlist** | Chế độ/option nào được phép? | Chỉ `--` và một path server |
| **Filename policy** | Tên file nào được chấp nhận để lưu/hiển thị? | ID lưu trữ do server cấp |
| **Path authorization** | File nào người gọi được quyền đọc? | Upload thuộc tenant hiện tại |
| **Filesystem integrity** | Path có thực sự chỉ tới file được kiểm soát? | Bảo vệ symlink, directory, permissions |

Chỉ cần sai một lớp là có thể phát sinh rủi ro ngoài ý muốn. Ví dụ một user có thể bị từ chối chọn binary lạ nhưng vẫn khai thác một option nguy hiểm của binary hợp lệ; hoặc không thể chèn option nhưng có thể đọc file của người khác qua đường dẫn.

## 19. Không cho client truyền argv nguyên vẹn

Một API nhận `args` là mảng có thể trông an toàn hơn `command` là chuỗi, nhưng vẫn trao quyền điều khiển cách chương trình hoạt động.

~~~js
// KHÔNG PHÙ HỢP CHO API NGHIỆP VỤ HẸP.
execFile("/usr/bin/some-tool", req.body.args, { shell: false });
~~~

Client có thể chọn:

- Tùy chọn bật tính năng không được phép.
- Đường dẫn output ngoài phạm vi.
- Cấu hình hoặc plugin được load.
- Số worker, kích thước bộ nhớ hoặc số lần retry rất lớn.
- Địa chỉ mạng, endpoint hoặc chế độ đọc/ghi không thuộc nhiệm vụ.
- Argument đặc biệt được tool hiểu như stdin, response-file hoặc subcommand.

Thiết kế thay thế:

~~~json
{
  "action": "render_thumbnail",
  "uploadId": "u_7yXn92",
  "preset": "small"
}
~~~

Server map `small` sang danh sách option cố định:

~~~js
const PRESETS = Object.freeze({
  small: Object.freeze(["--width", "320", "--height", "320"]),
  medium: Object.freeze(["--width", "640", "--height", "640"])
});
~~~

Đây là **mã khái niệm** về allowlist option, không phải khẳng định một tool cụ thể hỗ trợ những flag ấy. Với tool thực, hãy dùng chính các option được tài liệu hỗ trợ, và kiểm tra cả giới hạn đầu vào lẫn tác dụng phụ của chúng.

## 20. Least privilege: giảm hậu quả khi một lớp sai

Cho dù allowlist executable được cấu hình đúng, nên giả định vẫn có thể tồn tại lỗi trong:

- Parser của file đầu vào.
- Thư viện do executable sử dụng.
- Một flag có side effect ngoài dự kiến.
- Trình quản lý plugin hoặc config.
- Logic chọn file và phân quyền.

Để giảm tác động, triển khai child process với:

- **Tài khoản OS có quyền tối thiểu**, tách khỏi account quản trị hoặc dịch vụ chứa secrets không liên quan.
- Quyền đọc/ghi đúng thư mục input/output; các đường dẫn còn lại không cần thiết thì không cấp quyền.
- Container/sandbox nếu phù hợp, với mount read-only, giới hạn capabilities và không mount socket đặc quyền.
- Giới hạn CPU, RAM, thời gian chạy, số process, file descriptor, dung lượng output và mạng theo threat model.
- Giới hạn request concurrency, rate quota theo user/tenant.
- Logging/audit đầy đủ nhưng tránh ghi credential, secret hoặc nội dung file cá nhân không cần thiết.
- Cơ chế dừng và dọn dẹp tiến trình khi timeout, cancellation hoặc lỗi bất thường.

**Không dùng sandbox làm cái cớ** để tiếp tục nhận raw executable/raw arguments. Phòng vệ theo lớp: **giảm bề mặt điều khiển trước**, rồi cô lập khi thực thi.

## 21. Kiểm thử allowlist executable

Nên chia test theo **hợp đồng**, **kế hoạch command**, **runner**, **quyền** và **vận hành**. Đừng cần phải gọi OS thật cho mọi unit test.

### 21.1. Ma trận kiểm thử

| Nhóm | Đầu vào/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Action hợp lệ | `checksum_uploaded_file` | Chọn đúng executable cố định |
| Action lạ | `run_shell`, `unknown_action` | Từ chối |
| Action sai kiểu | `null`, array, object, số | Từ chối |
| Executable raw | Request có `command`/`executable` dư | Từ chối theo schema |
| Argument raw | Request có `args`, `options` dư | Không được chuyển vào runner |
| Tên binary giả | Chuỗi giống một phần basename trong allowlist | Không được chấp nhận |
| Relative path | Client gửi `../tool` hoặc path ngoài quyền | Không ảnh hưởng executable; resource bị từ chối |
| PATH bất thường | Env hệ thống hoặc request cố đổi PATH | Vẫn gọi absolute executable được kiểm soát |
| Option injection | Resource/input trông như `--some-option` | Không trở thành argv option |
| Shell syntax | Input chứa khoảng trắng, ký tự shell đặc biệt | Không đổi command structure; xử lý theo contract |
| Interpreter | Client thử yêu cầu script/code raw | Không có action tương ứng |
| Symlink | File/symlink hướng ra ngoài root | Không đọc file ngoài phạm vi |
| Race/thay file | File bị sửa trong lúc xử lý nếu threat model cho phép | Cần policy ngăn/ghi nhận; không coi realpath là đủ |
| Cross-tenant | User A gửi upload ID của B | Không truy cập file |
| No permission | Principal thiếu `uploads:read` | Từ chối trước khi spawn |
| Tool thiếu | Executable không tồn tại ở path cố định | Fail closed; không fallback PATH |
| Tool lỗi | Exit code khác 0 | Trả lỗi kiểm soát, không lộ stderr nhạy cảm |
| Timeout | Tool chạy vượt ngân sách | Dừng/cleanup theo policy |
| Output lớn | Stdout/stderr vượt giới hạn | Không chiếm bộ nhớ không giới hạn |
| Concurrency | Nhiều yêu cầu hợp lệ đồng thời | Giới hạn quota và số tiến trình |
| Child process | Tool gọi thêm process | Kiểm tra quyền/timeout/process tree |
| Windows wrapper | Binary thực tế là `.bat/.cmd` | Không giả định không qua shell |
| Nguồn đã lưu | File/tool config từ database/queue | Không được nâng thành command raw |
| AI-generated action | Model đề xuất command ngoài danh sách | Từ chối theo hợp đồng |

### 21.2. Unit test command plan, không khởi chạy OS

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const REGISTRY = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"])
  })
});

function createCommandPlan(action, trustedStoredPath) {
  if (typeof action !== "string" ||
      !Object.hasOwn(REGISTRY, action)) {
    throw new Error("Unsupported action");
  }

  // trustedStoredPath được xác định và kiểm tra bởi lớp storage/auth.
  return {
    executable: REGISTRY[action].executable,
    args: [...REGISTRY[action].fixedArgs, trustedStoredPath],
    shell: false
  };
}

test("action chỉ chọn được executable cố định", () => {
  const plan = createCommandPlan(
    "checksum_uploaded_file",
    "/srv/app/uploads/u_123"
  );
  assert.equal(plan.executable, "/usr/bin/sha256sum");
  assert.deepEqual(plan.args, ["--", "/srv/app/uploads/u_123"]);
  assert.equal(plan.shell, false);
});

test("không có action để chạy shell hoặc binary tùy ý", () => {
  assert.throws(
    () => createCommandPlan("run_shell", "/srv/app/uploads/u_123"),
    /Unsupported action/
  );
  assert.throws(
    () => createCommandPlan("/bin/sh", "/srv/app/uploads/u_123"),
    /Unsupported action/
  );
});

test("dữ liệu không thay đổi executable hoặc mảnh option cố định", () => {
  const input = "value with spaces; and symbols";
  const plan = createCommandPlan("checksum_uploaded_file", input);

  assert.equal(plan.executable, "/usr/bin/sha256sum");
  assert.equal(plan.args[0], "--");
  assert.equal(plan.args[1], input);
});
~~~

Test thứ ba kiểm tra **sự tách biệt cấu trúc command và một argument**. Nó **không cấp quyền** cho một đường dẫn file thực tế có nội dung như vậy; validation/path authorization phải được kiểm thử ở lớp khác.

### 21.3. Integration test runner trong sandbox

Trong môi trường được phép, chạy binary thực được phê duyệt để kiểm tra:

1. Runner không dùng shell và không tự thay executable.
2. Arguments được truyền đúng số phần tử, thứ tự và ngữ nghĩa.
3. Option injection bị ngăn theo khả năng của tool.
4. Tool không dùng `PATH`/cwd/env ngoài thiết kế.
5. Exit code, timeout, stdout/stderr và huỷ tác vụ được xử lý đúng.
6. Không thể đọc/ghi file của tenant khác, file nhạy cảm hoặc path ngoài scope.
7. Trong trường hợp lỗi, worker không giữ tiến trình mồ côi hoặc giữ tài nguyên vô hạn.

Với tool xử lý file không đáng tin, nên dùng **fixture giả lập** có kiểm soát, không thử trực tiếp trên hệ thống vận hành hoặc dữ liệu người dùng thật.

## 22. Static review: tìm những dấu hiệu bỏ qua allowlist

Dưới đây là bảng kiểm để review source:

| Dấu hiệu | Vì sao đáng chú ý? |
| --- | --- |
| `exec(req.body.command)` | Raw shell command từ client |
| `spawn(req.body.command, ...)` | Chọn executable ngoài allowlist |
| `execFile(commandFromDb, args)` | Dữ liệu đã lưu vẫn có thể không đáng tin |
| `spawn("sh", ["-c", dynamicText])` | Đưa chuỗi vào shell parser |
| `execFile("/bin/bash", ["-c", input])` | Allowlist shell nhưng vẫn thực thi code tùy ý |
| `execFile(fixedExe, req.body.args)` | Raw argv có thể kích hoạt option nguy hiểm |
| `command.startsWith("/usr/bin")` | Kiểm tra prefix không định danh binary đáng tin |
| `PATH = req.body.path` | Điều khiển tìm executable/phụ thuộc qua môi trường |
| `cwd = uploadDirectory` writable | Tool có thể đọc config hoặc file tương đối do client kiểm soát |
| `filePath = req.body.file` | Path traversal/đọc file ngoài quyền |
| `shell: true` | Mở thêm parser shell; phải review kỹ |
| Dùng `.bat/.cmd` như native executable | Có thể đi qua shell/wrapper trên Windows |
| Cho client chọn plugin/script/config | Có thể gián tiếp thực thi code khác |
| Trả nguyên stdout/stderr | Có thể lộ path, secret hoặc thông tin nội bộ |
| Không timeout/giới hạn output | Rủi ro tiêu thụ tài nguyên |
| Tool chạy bằng root/admin | Hậu quả lỗ hổng tăng mạnh |

Mục tiêu review không phải **cấm mọi child process**. Mục tiêu là chứng minh chức năng thực thi được **giới hạn rõ**, có thể kiểm tra và khớp nhu cầu nghiệp vụ.

## 23. Những lỗi thiết kế phổ biến

1. **Chỉ blacklist tên shell:** Không ngăn client chạy interpreter hoặc binary khác có khả năng nguy hiểm.
2. **Dùng prefix directory thay vì registry chính xác:** File hoặc symlink ngoài ý định có thể vượt kiểm tra.
3. **Cho client nhập command rồi normalize path:** Việc normalize không cấp phép command.
4. **Cho phép raw arguments vì đã có execFile:** Dữ liệu vẫn có thể được tool parse thành option hoặc script.
5. **Coi `shell: false` là tuyệt đối trên mọi OS/wrapper:** Cần kiểm tra hành vi runtime và executable thực tế.
6. **Tự quote dữ liệu để dùng shell:** Mọi lỗi quoting/encoding có thể làm thay đổi cú pháp; nên bỏ shell.
7. **Allowlist interpreter nhưng nhận code raw:** Quyền thực thi mã tùy ý vẫn tồn tại.
8. **Tin `--` có tác dụng với mọi công cụ:** Một số chương trình không hỗ trợ hoặc có option parser phức tạp.
9. **Dùng PATH để tìm tool trong môi trường không kiểm soát:** Có nguy cơ chọn nhầm executable.
10. **Không kiểm tra quyền file:** Có thể lộ dữ liệu dù không có command injection.
11. **Tin realpath một lần là đủ:** Có nguy cơ race nếu file/symlink có thể bị actor khác thay đổi.
12. **Kế thừa mọi environment variables:** Secret, loader config hoặc module path có thể lọt sang child process.
13. **Không giới hạn tài nguyên:** Tool hợp lệ bị lạm dụng để tiêu tốn CPU, I/O hoặc tạo quá nhiều process.
14. **Cho phép fallback sang shell khi command lỗi:** Tự mở đường thực thi mới, khó kiểm soát.
15. **Tin dữ liệu từ DB/AI/admin:** Nguồn dữ liệu không làm đổi bản chất ranh giới dữ liệu và mã.

## 24. Những tình huống tự kiểm tra

**Tình huống A — Binary cố định nhưng dùng exec.** API luôn chạy `sha256sum` nhưng tạo string `"sha256sum " + input` và gọi `exec`. Đã đáp ứng allowlist executable chưa?

**Phân tích:** Tên binary có vẻ cố định nhưng shell parser vẫn xử lý phần input đã nối. Cần dùng executable path tuyệt đối với `execFile/spawn`, truyền file như argument riêng và kiểm tra quyền file.

**Tình huống B — Không qua shell nhưng nhận tên binary.** Backend gọi `spawn(req.body.tool, args, {shell:false})`. Có ngăn OS command injection không?

**Phân tích:** Không đủ. Client có quyền chọn executable, có thể chọn chương trình thực thi script hoặc thao tác hệ thống. Dùng action enum → absolute path do server quản lý.

**Tình huống C — Registry chứa Python.** Registry chỉ cho phép `/usr/bin/python3`, nhưng người dùng được gửi `-c code`. Có an toàn không?

**Phân tích:** Không. Interpreter thực thi code từ input. Registry phải giới hạn tác vụ, script được server sở hữu và arguments không được tạo thành mã tùy ý.

**Tình huống D — Dùng ký hiệu --.** Ứng dụng đặt `--` trước tên file. Có thể kết luận mọi argument injection đều được ngăn?

**Phân tích:** Không. Chỉ một số chương trình hỗ trợ `--` ở vị trí đó; công cụ có thể có subcommand, response-file, URI hoặc cú pháp khác. Cần kiểm soát theo tài liệu của executable cụ thể.

**Tình huống E — Path đã nằm dưới uploads bằng startsWith.** API nhận `/srv/app/uploads/../config/secret`, kiểm tra prefix thành công rồi chạy checksum.

**Phân tích:** Kiểm tra string prefix không đủ. Hãy dùng ID tài nguyên, storage mapping, authorization, canonical path/realpath và filesystem integrity; tránh thay đổi symlink/race giữa kiểm tra và dùng.

**Tình huống F — Program path là tuyệt đối nhưng binary writable.** App gọi `/opt/tools/media-tool`, song thư mục `/opt/tools` do tài khoản upload có quyền ghi. Có đúng allowlist không?

**Phân tích:** Chưa. Đường dẫn tuyệt đối không bảo vệ integrity của executable. Cần bảo vệ tệp và thư mục, nguồn phát hành, quyền ghi và quản lý phiên bản.

**Tình huống G — Request hợp lệ nhưng file ngoài tenant.** User A gửi ID upload của B; app chạy đúng binary đã allowlist và hash file B. Đây có phải command injection?

**Phân tích:** Không nhất thiết. Đây là **authorization failure** hoặc lộ dữ liệu theo tài nguyên. Phải kiểm tra quyền upload/tenant riêng với command safety.

**Tình huống H — Tool là chương trình phụ trợ hợp lệ nhưng tốn CPU.** Một user liên tục yêu cầu xử lý file lớn, gây nghẽn server. Đây có phải command injection?

**Phân tích:** Không cần có injection. Đây là lạm dụng tài nguyên; cần giới hạn size, timeout, concurrency, quota và sandbox phù hợp.

**Tình huống I — AI đề xuất lệnh lạ.** Trợ lý AI trả về `{"tool":"/bin/sh","args":["-c","..."]}`. Backend có nên thi hành vì output là JSON hợp lệ?

**Phân tích:** Không. JSON do mô hình sinh là dữ liệu không tin cậy. Backend phải áp action allowlist, schema, quyền tài nguyên và giới hạn side effect trước khi chạy bất cứ tác vụ nào.

**Tình huống J — Windows batch wrapper.** Service gọi `deploy.cmd` bằng một API mà nhóm phát triển cho là “không qua shell”. Có cần review thêm?

**Phân tích:** Có. Batch file có thể được thực thi qua cmd/command interpreter tùy cách gọi và nền tảng. Cần kiểm tra runtime thực tế, tránh raw input và ưu tiên native executable hoặc API chức năng hẹp.

## 25. Checklist cuối bài

- [ ] Mỗi yêu cầu khởi chạy tiến trình chỉ tương ứng với **action nghiệp vụ có tên rõ**, không nhận raw command.
- [ ] Action được tra trong **registry allowlist của server**; giá trị lạ bị từ chối.
- [ ] Mỗi action ánh xạ tới **absolute executable path** cố định, không chọn từ PATH hoặc path do client cung cấp.
- [ ] Binary, thư mục cha, wrapper, plugin và file script có **ownership/permissions/integrity** phù hợp.
- [ ] Không dùng shell để ghép input; ưu tiên `execFile/spawn`, `subprocess.run(shell=False)` hoặc `ProcessBuilder` với argument list.
- [ ] Không có `sh -c`, `bash -c`, `python -c`, `cmd /c`, PowerShell command text hoặc interpreter tương tự nhận raw input.
- [ ] Fixed arguments và mode/preset do server chọn; client không truyền nguyên `argv`.
- [ ] Các input arguments có **kiểu, chiều dài, enum, range và ngữ nghĩa** được validate.
- [ ] Đã review **argument/option injection**, including `--` chỉ khi chương trình hỗ trợ.
- [ ] Không tin raw filename, file path, URI, config path hoặc response-file từ client.
- [ ] File input được tra theo **resource ID** và kiểm tra tenant/owner/quyền trước khi khởi chạy.
- [ ] Path được canonicalize/giới hạn phù hợp và có kế hoạch chống symlink/race theo threat model.
- [ ] Cwd, env và PATH tối thiểu do server kiểm soát; không chuyển thừa secrets cho tiến trình.
- [ ] Process chạy dưới account có quyền tối thiểu, filesystem/mạng/quota được giới hạn khi phù hợp.
- [ ] Có timeout, giới hạn stdout/stderr, concurrency và cơ chế cleanup child/process tree.
- [ ] Lỗi không làm fallback sang shell hoặc tool lạ; log không lộ secret, path nhạy cảm.
- [ ] Test unit kiểm tra executable và argv cố định, test tích hợp kiểm tra hành vi tool thực.
- [ ] Test đặc biệt có tenant khác, tool lỗi, path bất thường, option injection, môi trường bị đổi và tác vụ vượt thời gian.
- [ ] Dữ liệu từ DB, file, admin, đối tác, queue và AI vẫn phải qua registry/schema/authorization khi trở thành yêu cầu chạy process.

## 26. Ghi nhớ

- **Allowlist executable** nghĩa là ứng dụng tự chọn **chương trình được phê duyệt**, tốt nhất qua action nghiệp vụ → đường dẫn tuyệt đối cố định, không cho người dùng nhập command/path tùy ý.
- **Không qua shell** ngăn một nhóm lỗi shell command injection, nhưng vẫn phải xử lý **argument/option injection** và hành vi riêng của executable.
- **Đường dẫn tuyệt đối** giảm nguy cơ tìm nhầm binary qua PATH, nhưng quyền file, symlink, môi trường và khả năng thay executable vẫn cần được bảo vệ.
- **Executable được allowlist không đồng nghĩa arguments an toàn**: interpreter, plugin/config, output path và subcommand có thể mở thêm quyền thực thi.
- **Input validation, file authorization, least privilege, resource limits và sandboxing** là các lớp phòng vệ độc lập, cần phối hợp với executable allowlist.
- Kiểm thử đúng phải chứng minh **binary không đổi, argv/cấu trúc do server quyết định, tài nguyên có quyền, môi trường kiểm soát và side effect được giới hạn**.
