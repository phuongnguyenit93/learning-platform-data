# Allowlist command, option và path

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, ứng dụng đôi khi cần gọi chương trình hệ điều hành để chuyển đổi tài liệu, tạo thumbnail, kiểm tra tệp, nén dữ liệu hoặc thực hiện tác vụ vận hành. Nếu request có thể quyết định executable, option hoặc đường dẫn đầu vào/đầu ra, dữ liệu không tin cậy có thể thay đổi hành vi process, đọc/ghi ngoài vùng cho phép hoặc làm lộ dữ liệu.

Thiết kế an toàn cần ba allowlist độc lập. **Command allowlist** quyết định chương trình nào ứng dụng được phép chạy. **Option allowlist** quyết định những cờ và giá trị tham số nào được phép cho từng tác vụ. **Path allowlist** quyết định file hoặc thư mục nào process được phép đọc/ghi. Ba lớp này bổ sung cho nhau: gọi executable cố định vẫn có thể nguy hiểm nếu argument làm chương trình tải plugin; option hợp lệ vẫn có thể trỏ tới file bí mật; path nằm trong thư mục cho phép vẫn có thể bị diễn giải thành option nếu đặt sai vị trí.

Nguyên tắc cốt lõi là request chỉ chọn một thao tác nghiệp vụ đã định nghĩa. Server ánh xạ thao tác đó sang executable, option và storage object/path do server kiểm soát. Truyền argument bằng API tạo process không dùng shell; validate path theo root được cấu hình; giới hạn môi trường, quyền, thời gian và output của process. Không ghép input vào command string và không coi escaping đơn lẻ là ranh giới bảo mật.

## 1. Phân biệt command, option, argument và path

Khi gọi chương trình, cần phân biệt các thành phần:

| Thành phần | Ý nghĩa | Nguồn an toàn |
|---|---|---|
| Executable/command | Chương trình được khởi chạy | Mapping cố định trong server configuration |
| Option/flag | Thay đổi chế độ hoặc hành vi chương trình | Danh sách cờ được duyệt cho từng operation |
| Option value | Giá trị đi kèm cờ, ví dụ định dạng đầu ra | Enum/allowlist hoặc parser chuyên biệt |
| Positional argument | Dữ liệu chương trình xử lý | Giá trị đã kiểm tra theo contract |
| Input path | File nguồn | Object ID được authorize rồi ánh xạ sang storage key/path nội bộ |
| Output path | Nơi ghi kết quả | Đường dẫn/tên tạm do server sinh trong output root |
| Working directory | Thư mục process bắt đầu | Thư mục cố định do server cấu hình |
| Environment | Biến môi trường process kế thừa | Tập biến tối thiểu do server tạo |

Không có khái niệm chung “chuỗi command đã sanitize”. Một chuỗi có thể là tên executable ở một vị trí, option ở vị trí khác hoặc path ở vị trí thứ ba. Mỗi loại cần một policy riêng.

Ví dụ, request chỉ nên yêu cầu thao tác như `createPdfPreview` với `objectId` và `format` đã định nghĩa. Request không được gửi tên chương trình, shell fragment, option tùy ý hoặc đường dẫn tuyệt đối để server thực thi.

## 2. Command allowlist: chỉ chạy chương trình đã định nghĩa

Command allowlist ánh xạ một operation key do API công bố sang executable cố định. Không nhận executable name hoặc executable path từ client.

Ví dụ mapping:

| Operation key | Executable nội bộ | Mục đích |
|---|---|---|
| `createPdfPreview` | Đường dẫn tuyệt đối tới converter đã triển khai | Tạo preview từ PDF đã kiểm tra |
| `scanDocument` | Đường dẫn tuyệt đối tới scanner đã triển khai | Quét file theo policy |
| `makeThumbnail` | Đường dẫn tuyệt đối tới image processor đã triển khai | Tạo thumbnail theo profile cố định |

Các quy tắc:

- Operation key phải là enum hoặc allowlist server-side.
- Executable path là cấu hình triển khai do administrator kiểm soát, không phải request parameter.
- Ưu tiên đường dẫn tuyệt đối tới binary đã cài đặt và được bảo vệ quyền ghi.
- Không tìm executable từ thư mục hiện tại hoặc thư mục upload.
- Không dựa vào PATH mặc định của process để chọn binary quan trọng.
- Không cho user upload executable, script, plugin hoặc config rồi chạy bằng service account.
- Không dùng command alias hoặc tên lệnh ngắn nếu có thể bị thay thế bởi executable khác trong PATH.
- Kiểm soát quyền sửa binary, thư mục cài đặt và file cấu hình.
- Ghi nhận operation key và phiên bản công cụ để audit.

Ví dụ mapping trong code:

```typescript
const COMMANDS = {
  createPdfPreview: "/usr/local/lib/app-tools/pdf-preview",
  scanDocument: "/usr/local/lib/app-tools/document-scanner"
} as const;

type Operation = keyof typeof COMMANDS;

function getExecutable(operation: Operation): string {
  const executable = COMMANDS[operation];
  if (!executable) {
    throw new Error("Unsupported operation");
  }
  return executable;
}
```

Đường dẫn trong ví dụ chỉ minh họa cấu hình Linux; triển khai Windows cần cấu hình executable path tương ứng. Không suy ra path từ tên operation bằng cách nối chuỗi, vì mapping tường minh dễ review và khó bị thay thế ngoài ý muốn.

Nếu chương trình có thể được nâng cấp hoặc thay binary, pipeline triển khai cần kiểm soát owner, ACL/permissions, version và integrity của executable. Allowlist tên lệnh không đủ nếu attacker có thể ghi đè file binary tại path đã allowlist.

## 3. Không gọi shell với chuỗi được ghép từ input

Lỗi nguy hiểm thường gặp là ghép dữ liệu vào một command string rồi đưa cho shell hoặc command processor phân tích. Khi đó ký tự phân cách lệnh, redirect, pipe, quote, substitution hoặc metacharacter có thể được diễn giải thành cú pháp shell.

Mẫu không an toàn:

```javascript
const command = "pdf-preview --format " + requestedFormat + " " + uploadedPath;
exec(command);
```

Mẫu này có nhiều vấn đề: executable và option có thể bị ảnh hưởng bởi chuỗi; path có khoảng trắng hoặc ký tự đặc biệt có thể bị tách sai; shell có thể diễn giải cú pháp ngoài ý muốn; và người gọi không thể nhìn rõ ranh giới argument.

Ưu tiên API tạo process nhận executable và danh sách argument riêng, tắt shell:

```typescript
import { execFile } from "node:child_process";

const PREVIEW_EXECUTABLE = "/usr/local/lib/app-tools/pdf-preview";

function runPreview(
  format: "png" | "text",
  inputPath: string,
  outputPath: string
): Promise<void> {
  const args = [
    "--format",
    format,
    "--output",
    outputPath,
    "--",
    inputPath
  ];

  return new Promise((resolve, reject) => {
    execFile(
      PREVIEW_EXECUTABLE,
      args,
      {
        shell: false,
        cwd: "/srv/app/worker",
        windowsHide: true,
        timeout: 15000,
        maxBuffer: 1024 * 1024
      },
      (error) => {
        if (error) {
          reject(error);
          return;
        }
        resolve();
      }
    );
  });
}
```

Ví dụ giả định công cụ hỗ trợ option `--` để kết thúc phần option. Hãy kiểm tra tài liệu và phiên bản executable thực tế; không phải chương trình nào cũng hỗ trợ dấu phân cách này. Nếu không hỗ trợ, cần dùng giao diện khác hoặc cách truyền positional argument đã được công cụ xác nhận an toàn. Dù có `--`, vẫn phải validate path và option value vì chương trình có thể có semantics riêng.

API như `execFile` hoặc `spawn` tránh shell parsing khi được cấu hình đúng, nhưng không tự ngăn option injection hay path traversal. Argument vẫn được chương trình đích diễn giải. Vì vậy cần cả command, option và path allowlist.

## 4. Argument array ngăn shell parsing, không thay validation

Khi gọi process bằng argument array, mỗi phần tử được chuyển như một argument riêng theo API của runtime. Dữ liệu chứa dấu cách hoặc ký tự shell không tự động trở thành cú pháp shell nếu shell không được gọi.

Tuy nhiên, chương trình đích vẫn có thể hiểu một argument bắt đầu bằng dấu gạch ngang là option. Ví dụ một filename có dạng `--config` có thể bị công cụ coi là cờ nếu được đặt tại vị trí positional mà không có terminator phù hợp. Đây là option injection, khác với shell command injection.

Các nguyên tắc:

- Executable cố định, không lấy từ request.
- Option name là hằng số trong code hoặc cấu hình được duyệt.
- Option value được kiểm tra bằng enum/range/parser riêng.
- Positional value được kiểm tra theo schema và nghiệp vụ.
- Nếu tool hỗ trợ, đặt `--` trước positional path để báo kết thúc option parsing.
- Nếu tool không hỗ trợ `--`, dùng API khác, đổi sang working directory cố định và cách tham chiếu an toàn mà tool hỗ trợ; không tự đoán cách quoting.
- Không cho dữ liệu người dùng quyết định số lượng hoặc thứ tự option.
- Không cho user gửi mảng args tùy ý rồi chuyển thẳng vào `spawn`.

Không dùng shell escaping như một lớp bảo vệ cho argument array. Hai cơ chế có mục tiêu khác nhau. Khi không dùng shell, shell metacharacter không được diễn giải bởi shell, nhưng option parser của executable vẫn hoạt động.

## 5. Option allowlist: không nhận cờ tùy ý

Option có thể làm chương trình thay đổi file đầu ra, tải config, nạp plugin, mở network, ghi log ở nơi khác hoặc chạy chế độ tương tác. Vì vậy không nhận tên option do client gửi.

Không thiết kế API dạng:

```json
{
  "command": "converter",
  "args": ["--format", "png", "--config", "/some/path"]
}
```

Thay vào đó, API nhận các lựa chọn nghiệp vụ hẹp:

```json
{
  "operation": "createPdfPreview",
  "format": "png",
  "objectId": "file-123"
}
```

Server ánh xạ format sang một trong các giá trị được phép và tự tạo option. Ví dụ:

```typescript
const FORMAT_VALUES = {
  png: "png",
  text: "text"
} as const;

function getFormatOption(value: string): string {
  if (!Object.hasOwn(FORMAT_VALUES, value)) {
    throw new Error("Unsupported preview format");
  }
  return FORMAT_VALUES[value as keyof typeof FORMAT_VALUES];
}
```

Ở đây tên option `--format` là hằng số trong server code; client chỉ chọn giá trị trong tập format. Không có trường `optionName` hay `extraArgs`.

Một số option nên bị cấm trừ khi có nhu cầu rõ ràng và kiểm soát riêng:

- Option chọn config file hoặc plugin/module.
- Option thay executable behavior hoặc command mode.
- Option cho phép đọc/ghi path tùy ý.
- Option bật network, URL fetch hoặc remote input.
- Option bật script, macro, expression hoặc template execution.
- Option thay working directory, environment hoặc output directory.
- Option tắt kiểm tra, signature, sandbox hoặc giới hạn tài nguyên.
- Option bật debug/verbose output có thể chứa dữ liệu nhạy cảm.

Nếu có option boolean, map một field boolean đã validate sang flag cố định. Nếu có option value, map enum/range đã validate sang giá trị được hỗ trợ. Không nối chuỗi `--` với tên field do người dùng gửi.

## 6. Path allowlist bắt đầu từ object ID, không phải path client

Tốt nhất API nhận `objectId` hoặc một resource identifier, không nhận filesystem path. Server tra object record trong database, kiểm tra actor/tenant có quyền truy cập rồi lấy storage key/path từ metadata nội bộ.

Luồng an toàn:

1. Nhận object ID theo schema.
2. Xác thực actor.
3. Tìm object trong tenant scope phù hợp.
4. Kiểm tra quyền đọc hoặc xử lý object.
5. Kiểm tra trạng thái file (ví dụ scan đã hoàn tất).
6. Lấy storage key từ record server-side.
7. Resolve file theo storage root được cấu hình.
8. Truyền path canonical vào process hoặc dùng file handle nếu API hỗ trợ.
9. Tạo output path riêng do server sinh.

Không nhận `C:\\...`, `/etc/...`, UNC path, `../...` hoặc path bất kỳ từ request rồi chỉ kiểm tra bằng một regex. Nếu nghiệp vụ thật sự cần client chọn một file trong một tập thư mục, hãy để client chọn resource ID; server giữ mapping ID → path đã đăng ký.

## 7. Allowlist root và containment theo path component

Nếu ứng dụng xử lý nhiều vùng lưu trữ, chọn root qua key đã allowlist:

```typescript
const STORAGE_ROOTS = {
  documents: "/srv/app/private/documents",
  images: "/srv/app/private/images"
} as const;

function getStorageRoot(kind: keyof typeof STORAGE_ROOTS): string {
  return STORAGE_ROOTS[kind];
}
```

Không nhận root path từ request. Sau đó kiểm tra path canonical có nằm bên trong root được chọn không. Không dùng `startsWith(root)` đơn giản, vì `/srv/app/private-evil` có thể bắt đầu bằng `/srv/app/private`.

Ví dụ kiểm tra file hiện có bằng realpath:

```typescript
import path from "node:path";
import { realpath, stat } from "node:fs/promises";

async function resolveExistingFileWithinRoot(
  configuredRoot: string,
  candidateFromTrustedMetadata: string
): Promise<string> {
  const root = await realpath(configuredRoot);
  const candidate = await realpath(candidateFromTrustedMetadata);
  const relative = path.relative(root, candidate);

  const escapesRoot =
    relative === "" ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesRoot) {
    throw new Error("Path is outside the permitted storage root");
  }

  const info = await stat(candidate);
  if (!info.isFile()) {
    throw new Error("Expected a regular file");
  }

  return candidate;
}
```

Ví dụ chỉ dành cho file đã tồn tại và path nguồn phải đến từ metadata tin cậy. `realpath` giải quyết symlink để kiểm tra đích thực tế; `path.relative` so sánh theo component thay vì prefix chuỗi. Trên Windows, dùng implementation path của hệ điều hành chạy service và kiểm thử cả case-insensitive path, drive letter, UNC và separator. Không tự viết so sánh path bằng lowercase/startsWith.

Kiểm tra containment không thay thế filesystem permission và bảo vệ khỏi thay đổi path đồng thời. Nếu một process khác có thể thay symlink sau bước `realpath` nhưng trước khi mở file, vẫn có TOCTOU. Với threat model có attacker ghi được vào thư mục liên quan, dùng thư mục không cho attacker sửa, API handle-relative/no-follow phù hợp hệ điều hành, mở file rồi xác minh file handle và metadata. Không coi đoạn code minh họa là biện pháp đầy đủ trước race trong thư mục có thể bị sửa đồng thời.

## 8. Canonicalization của path và khác biệt hệ điều hành

Path có nhiều biểu diễn và quy tắc theo nền tảng. Một policy chỉ chạy trên Linux có thể bỏ sót trường hợp khi triển khai Windows hoặc xử lý file do client Windows upload.

Các dạng cần nhận diện theo contract:

- Separator `/` và `\\`; thư viện hoặc công cụ có thể chấp nhận cả hai.
- Relative path, absolute path, drive-qualified path và UNC path.
- Segment `.` và `..`.
- Nhiều separator liên tiếp và separator hỗn hợp.
- Dấu chấm hoặc khoảng trắng cuối tên trên một số hệ điều hành.
- Reserved device names và tên đặc biệt của hệ thống.
- Case sensitivity/case folding khác nhau giữa filesystem.
- Unicode normalization và ký tự nhìn giống nhau.
- Alternate data stream hoặc cú pháp path đặc thù trên Windows.
- Symlink, junction, reparse point và mount point.

Canonicalization phải theo parser/path library của hệ điều hành đích và theo đúng boundary. Không tự decode URL percent-encoding nhiều lần trước khi resolve path. Không thay `\\` thành `/` rồi cho rằng mọi traversal đã được loại bỏ. Không chỉ xóa chuỗi `../`; separator, encoding và platform semantics có thể khác.

Nếu field là filename segment hiển thị, có thể từ chối mọi separator và control character theo contract. Nếu field là object ID, validate đúng grammar ID. Nếu field là path nội bộ, chỉ storage service được tạo và canonicalize nó. Không dùng một validator chung cho cả ba.

## 9. Symlink, junction và TOCTOU

Path có thể nằm dưới storage root về mặt chuỗi nhưng trỏ ra ngoài qua symlink hoặc junction. Một thư mục con do người dùng có quyền ghi có thể chứa link tới vị trí khác. Vì vậy, containment phải xét filesystem object thật, không chỉ chuỗi path đã normalize.

Các kiểm soát:

- Storage root và thư mục cha chỉ cho service tin cậy ghi.
- Không cho user tạo symlink/reparse point trong vùng được process đọc.
- Resolve canonical path cho object đã tồn tại và xác minh containment.
- Với file creation, tạo file độc quyền trong directory đã được kiểm soát; không ghi đè file có sẵn.
- Dùng no-follow/handle-relative APIs khi nền tảng hỗ trợ và threat model yêu cầu.
- Mở file rồi làm việc qua file handle thay vì kiểm tra path rồi mở lại bằng tên.
- Kiểm tra loại file, owner, permission và file identity theo khả năng nền tảng.
- Tránh dùng thư mục tạm chung có quyền ghi rộng.
- Không chạy process với quyền cao hơn cần thiết chỉ để đọc file.

TOCTOU là khoảng thời gian giữa kiểm tra và sử dụng. Một path an toàn lúc kiểm tra có thể bị thay đổi trước khi process mở file. Cách xử lý mạnh nhất là giảm quyền ghi của attacker lên các thư mục liên quan và dùng handle an toàn. Nếu executable chỉ nhận path string, cần cô lập storage directory và worker để giảm khả năng thay đổi path trong thời gian chạy.

## 10. Input path và output path phải có policy riêng

Input path thường trỏ tới object đã tồn tại; output path thường cần được tạo mới. Không áp dụng cùng một hàm resolve cho cả hai.

**Input path:**

- Được tra từ object record sau authorization.
- File phải tồn tại và ở trạng thái được phép xử lý.
- Canonical target phải nằm dưới input root đã allowlist.
- Chỉ cho loại file đã kiểm tra.
- Có giới hạn size và resource để tool xử lý.

**Output path:**

- Tạo trong output root riêng, không phải input root.
- Tên tạm do server sinh, không dùng display name hoặc original filename.
- Tạo mới theo chế độ exclusive/no-overwrite.
- Không cho client chỉ định thư mục hoặc filename tuyệt đối.
- Kiểm tra output sau khi process hoàn tất: file tồn tại, regular file, size trong giới hạn, loại nội dung hợp lệ.
- Chỉ publish/move output vào storage chính thức sau khi scan/validation.
- Dọn file tạm khi process thất bại hoặc timeout.

Tách input/output roots giảm nguy cơ công cụ ghi đè file nguồn, file cấu hình hoặc dữ liệu khác. Nếu tool hỗ trợ `--output`, giá trị phải là output path đã được server tạo và xác minh; option name là hằng số, không lấy từ request.

## 11. Không để path trở thành option

Một path hợp lệ vẫn có thể bắt đầu bằng ký tự mà executable coi là option. Đây là lý do cần xử lý option parsing bên cạnh path containment.

- Nếu công cụ hỗ trợ `--`, đặt nó trước positional path.
- Không giả định mọi executable hỗ trợ `--`; kiểm tra tài liệu và version.
- Nếu không hỗ trợ, dùng API/library thay process CLI hoặc cách truyền file handle/input stream mà tool hỗ trợ.
- Không chỉ thêm prefix `./` nếu path semantics của tool hoặc OS chưa được xác minh.
- Không cho client điều khiển vị trí path trong argument array.
- Với option nhận path, chỉ truyền path do server tạo và đã được kiểm tra.
- Không cho user gửi option name hoặc extra argument list.

Path validation và option handling là hai policy khác nhau. Path nằm trong root allowlist nhưng được đặt ở vị trí option vẫn có thể thay đổi hành vi công cụ.

## 12. Working directory và environment cũng là input của process

Executable và args có thể cố định nhưng process vẫn bị ảnh hưởng bởi working directory và environment.

**Working directory:**

- Chọn một thư mục cố định, có quyền truy cập tối thiểu.
- Không đặt `cwd` từ request hoặc filename.
- Tránh thư mục upload hoặc thư mục mà user có thể tạo file thực thi/config.
- Không dựa vào current working directory của web server.
- Tạo workspace tạm riêng cho từng job nếu tool cần file phụ trợ.

**Environment:**

- Tạo environment allowlist; chỉ truyền biến thật sự cần.
- Đặt PATH tối thiểu hoặc dùng executable absolute path.
- Không kế thừa biến do user kiểm soát.
- Xem xét các biến có thể thay đổi module/config/plugin lookup như PATH, HOME, TMPDIR/TEMP, LD_PRELOAD, DYLD_* và runtime-specific variables.
- Không đưa secret vào environment nếu tool không cần; nếu cần, giới hạn process lifetime và không log env.
- Locale/timezone nên được đặt rõ nếu output parser phụ thuộc chúng.
- Tắt tương tác hoặc prompt nếu worker chạy không có người giám sát.

Environment khác nhau giữa Linux, macOS và Windows; danh sách trên là ví dụ các nhóm cần đánh giá, không phải một danh sách thay thế kiểm tra runtime cụ thể. Process nên nhận môi trường tối thiểu phù hợp với binary.

## 13. Giới hạn quyền và cô lập process

Ngay cả khi command, option và path đã allowlist, chương trình được gọi có thể có lỗi hoặc parser vulnerability. Hãy giới hạn hậu quả:

- Chạy dưới service account không có quyền administrator/root.
- Chỉ cấp read access input root và write access output/temp root.
- Không cấp quyền đọc secrets, source code, SSH keys hoặc thư mục cấu hình không cần thiết.
- Giới hạn network egress; tắt network nếu tool không cần.
- Giới hạn CPU, memory, process count, file descriptors và disk usage.
- Đặt timeout cho toàn bộ job; xử lý process tree khi timeout.
- Tách worker khỏi web process; giao job qua queue có schema và authorization.
- Dùng sandbox/container/OS isolation phù hợp với mức rủi ro của công cụ.
- Cập nhật binary và thư viện; theo dõi lỗ hổng parser của file format.
- Dùng workspace riêng cho từng job để tránh đọc/ghi chéo.

Không coi container mặc định là sandbox hoàn hảo. Cần cấu hình user namespace, filesystem mounts, capabilities, seccomp/AppArmor hoặc cơ chế tương đương theo nền tảng, network policy và resource limits. Tránh mount host filesystem hoặc Docker socket vào worker không cần thiết.

## 14. Ví dụ thiết kế end-to-end

Giả sử người dùng yêu cầu tạo preview từ một tài liệu đã upload. API nhận:

```json
{
  "operation": "createPdfPreview",
  "objectId": "file-123",
  "format": "png"
}
```

Server xử lý theo các bước:

1. Parse request và validate schema: operation thuộc enum, objectId đúng grammar, format thuộc `png` hoặc `text`.
2. Xác thực người gọi và kiểm tra quyền đọc object trong tenant.
3. Kiểm tra object ở trạng thái CLEAN và loại nội dung đã phát hiện là PDF.
4. Lấy storage key từ metadata, resolve input file trong input root.
5. Sinh output filename ngẫu nhiên trong output root riêng.
6. Chọn executable cố định từ command allowlist.
7. Tạo args array với option cố định `--format`, giá trị format đã allowlist, option output cố định và path đã resolve.
8. Gọi process API với shell disabled, cwd/environment tối thiểu, timeout và output cap.
9. Kiểm tra exit code, output file, size, content type và scan result.
10. Lưu output bằng storage key mới do server sinh, tạo object record và trả object ID/display metadata.
11. Audit operation, actor, object ID và kết quả; không ghi path vật lý hoặc payload nhạy cảm.

Client không gửi command string, option name, input path, output path, cwd hoặc environment. Mỗi quyết định có ảnh hưởng tới process đều do server thực hiện theo policy.

## 15. Ví dụ code: command/option allowlist và path boundary

Đoạn TypeScript sau minh họa cấu trúc điều phối. Các hàm storage/authorization phải được triển khai bằng adapter đã kiểm chứng theo hệ điều hành; không dùng trực tiếp input request làm path.

```typescript
type PreviewFormat = "png" | "text";

const COMMANDS = {
  createPdfPreview: "/usr/local/lib/app-tools/pdf-preview"
} as const;

const FORMAT_VALUES: Record<PreviewFormat, string> = {
  png: "png",
  text: "text"
};

async function createPreview(
  actor: AuthenticatedActor,
  request: {
    objectId: string;
    format: PreviewFormat;
  }
): Promise<CreatedObject> {
  const object = await objectRepository.findInTenant(
    actor.tenantId,
    request.objectId
  );

  if (!object || !canRead(actor, object)) {
    throw new NotFoundError();
  }

  if (object.scanStatus !== "CLEAN" ||
      object.detectedContentType !== "application/pdf") {
    throw new UnsupportedFileError();
  }

  const inputPath = await storage.resolveExistingInput(object.storageKey);
  const outputPath = await storage.createExclusiveOutputPath();

  const executable = COMMANDS.createPdfPreview;
  const args = [
    "--format",
    FORMAT_VALUES[request.format],
    "--output",
    outputPath,
    "--",
    inputPath
  ];

  await processRunner.run(executable, args, {
    shell: false,
    cwd: "/srv/app/worker",
    timeoutMs: 15000,
    maxStdoutBytes: 65536,
    maxStderrBytes: 65536
  });

  await outputValidator.verifyPreview(outputPath, request.format);
  return storage.publishGeneratedOutput(actor, outputPath);
}
```

Đây là pseudocode có chủ ý: `storage.resolveExistingInput` phải enforce root containment và xử lý symlink/handle theo nền tảng; `createExclusiveOutputPath` phải tạo tên server-side không ghi đè; `processRunner` phải giới hạn process tree và environment; `outputValidator` phải kiểm tra file thực tế. Nếu executable không hỗ trợ `--`, bỏ giả định đó và thiết kế lại cách truyền positional path sau khi kiểm tra tool.

Kiểu TypeScript giúp giới hạn một số lựa chọn trong code, nhưng request mạng vẫn là unknown cho tới khi runtime schema validation thành công. Không dùng type assertion để bỏ qua validation.

## 16. Windows, POSIX và shell đặc thù

Cách runtime tạo process khác nhau theo hệ điều hành. Trên POSIX, process API thường truyền executable và argv trực tiếp. Trên Windows, CreateProcess nhận command-line string và runtime/library phải serialize argument theo quy tắc Windows; thư viện tốt sẽ xử lý quoting, nhưng ứng dụng vẫn cần dùng API đúng và kiểm thử trên Windows.

Các lưu ý:

- Không tự nối command line Windows bằng dấu cách và quote thủ công.
- Dùng API runtime nhận executable/args tách biệt và `shell: false` khi phù hợp.
- Tránh `.bat`/`.cmd` nếu có thể; chúng cần command processor và có semantics khác executable native.
- Không gọi `cmd.exe /c`, `sh -c` hoặc `powershell -Command` với chuỗi có input.
- Với PowerShell, tránh `Invoke-Expression` và chuỗi script được ghép từ request; dùng API process/native parameter binding hoặc script cố định với tham số đã validate.
- Kiểm tra drive-qualified path, UNC path, device path, separator và reserved names.
- Kiểm tra option prefix của công cụ trên từng nền tảng.
- Kiểm thử Unicode, dấu cách, dấu nháy và ký tự đặc biệt trên hệ điều hành thực tế.

Không giả định cùng một quy tắc escaping áp dụng cho Bash, PowerShell, cmd.exe và argument parser của executable. Mục tiêu là không dùng shell; nếu bắt buộc dùng shell, command template phải cố định và dữ liệu truyền qua cơ chế tham số an toàn được shell/runtime hỗ trợ. Không có một hàm quote tổng quát an toàn cho mọi shell và mọi vị trí.

## 17. Nếu bắt buộc phải dùng shell

Có hệ thống cũ hoặc công cụ chỉ có thể chạy qua shell. Đây là ngoại lệ cần threat model và review riêng.

- Command template phải là hằng số do server kiểm soát.
- Không nối trực tiếp dữ liệu request vào script/command text.
- Chỉ truyền giá trị qua positional parameters hoặc API argument binding đã được shell hỗ trợ và kiểm thử.
- Mỗi giá trị vẫn cần schema, enum/range và path validation.
- Không cho người dùng cung cấp shell fragment, expression, variable name hoặc redirection.
- Không dùng eval, Invoke-Expression, command substitution hoặc dynamic script generation.
- Executable và shell binary phải là absolute path đã allowlist.
- Cwd/environment/permissions/timeouts/output limits vẫn phải được kiểm soát.
- Test trên đúng shell/version và platform triển khai.

Nếu không thể chứng minh việc truyền tham số an toàn, không thực hiện tác vụ với input đó. Tìm API library hoặc executable mode không cần shell. Việc shell command “đã quote” bằng một hàm không rõ semantics không đủ để phê duyệt.

## 18. Output từ process cũng là dữ liệu không tin cậy

stdout, stderr, file output và exit code đến từ chương trình bên ngoài. Binary có thể lỗi, bị thay thế, bị compromise hoặc tạo output bất thường từ input file.

Kiểm soát:

- Giới hạn bytes đọc từ stdout/stderr; không buffer vô hạn.
- Không hiển thị stderr nguyên văn cho client.
- Log mã lỗi, operation key, exit code và correlation ID; redact path/token.
- Xử lý output như dữ liệu không tin cậy nếu hiển thị trên HTML hoặc đưa vào JSON/log.
- Xác minh file output tồn tại, đúng regular file, size trong range và content type được phát hiện.
- Quét/parse output trước khi publish.
- Không tin exit code 0 là bằng chứng file an toàn hoặc hợp lệ.
- Xử lý file output một phần khi process timeout/crash.
- Dọn workspace và temp file theo lifecycle.
- Không trả đường dẫn vật lý của worker cho client.

Nếu process có thể tạo nhiều file hoặc symlink, chỉ publish đúng output object được dự kiến. Không duyệt toàn bộ output directory rồi publish mọi file mà tool tạo.

## 19. Timeout, process tree và resource limits

Timeout của request HTTP không luôn dừng process con. Một process có thể spawn child rồi tiếp tục chạy sau khi parent bị kill. Cần quản lý lifecycle theo job:

- Đặt deadline tổng thể cho tác vụ.
- Kill process tree/process group khi deadline hết.
- Trên Windows, cân nhắc Job Object để giới hạn và kết thúc cả process tree.
- Trên Linux, dùng process group/cgroup hoặc worker container phù hợp.
- Giới hạn CPU, memory, process count, open files và disk.
- Giới hạn số job đồng thời và queue depth.
- Không để client mở nhiều tác vụ tốn tài nguyên không có quota/rate limit.
- Dùng idempotency/job ID để tránh retry tạo nhiều process trùng.
- Khi cancel, dừng process và cleanup file tạm.
- Theo dõi thời gian chạy và tỷ lệ timeout theo operation key.

Không chỉ đặt timeout ở reverse proxy. Worker cần deadline độc lập vì process có thể tiếp tục sau khi kết nối client đóng. Nếu công cụ hỗ trợ timeout riêng, vẫn nên có watchdog ở tầng supervisor.

## 20. Logging và audit process invocation

Audit nên trả lời ai yêu cầu thao tác nào, với object nào và kết quả ra sao. Không cần ghi toàn bộ command line hoặc dữ liệu file.

Field log phù hợp:

- operation key đã allowlist.
- actor ID/tenant ID theo policy.
- object ID và output object ID.
- tool name/version từ cấu hình.
- exit code, duration, timeout flag.
- correlation/job ID.
- result category (success, validation rejected, process failed).

Tránh log:

- Secret, token, signed URL, cookie hoặc environment chứa credential.
- Toàn bộ file path vật lý nếu có thể tiết lộ cấu trúc host.
- Nội dung file hoặc payload đầy đủ.
- stdout/stderr không giới hạn.
- Command string đã ghép từ input.
- Tên file thô có thể chứa dữ liệu cá nhân hoặc CR/LF.

Dùng structured logging. Nếu hiển thị operation, filename hoặc process message trên dashboard HTML, encode theo HTML context. Nếu log được chuyển qua JSON, serializer chỉ bảo vệ JSON syntax; dashboard vẫn cần output encoding. Giới hạn và redact trước khi ghi.

## 21. Kiểm thử command, option và path allowlist

Test phải chứng minh request không thể mở rộng tập command, option hoặc path được phép.

### Command tests

- Operation hợp lệ ánh xạ tới đúng executable absolute path.
- Operation không biết bị từ chối trước khi tạo process.
- Request không thể truyền executable path hoặc tên command tùy ý.
- PATH/CWD không làm thay đổi binary được gọi.
- Binary/config directory không thể bị user không tin cậy ghi đè.
- Thay đổi version binary cần được review và kiểm thử lại.

### Option tests

- Chỉ format/mode trong enum được chấp nhận.
- Option name luôn là hằng số do server tạo.
- Field args, extraOptions, flags tùy ý không được nhận hoặc không được sử dụng.
- Giá trị bắt đầu bằng dấu gạch ngang không bị diễn giải thành option ngoài ý muốn.
- `--` chỉ được dựa vào nếu tool/version hỗ trợ và có test.
- Không thể bật config, plugin, network, shell, macro hoặc debug mode trái policy.
- Argument count và tổng chiều dài bị giới hạn.

### Path tests

- Object ID không tồn tại hoặc ngoài tenant bị từ chối.
- Client không thể gửi absolute path, UNC, drive path hoặc storage key tùy ý.
- Traversal marker và separator bất thường không làm path thoát root.
- Symlink/junction/reparse point không cho đọc/ghi ra ngoài root.
- Prefix sibling path không bị coi là nằm trong root.
- Path có Unicode/case/separator được xử lý đúng trên OS hỗ trợ.
- Input/output root tách biệt; output không ghi đè file có sẵn.
- Race test/permission test phù hợp với threat model.

### Process lifecycle và output tests

- Process chạy với shell disabled, cwd/environment đã kiểm soát.
- Timeout dừng process tree và cleanup temp files.
- stdout/stderr bị giới hạn.
- Process lỗi hoặc output sai format không được publish.
- Worker không có quyền đọc secrets hoặc ghi vùng ngoài workspace.
- Log không chứa token, signed URL, raw payload hoặc path nhạy cảm.
- Job retry không tạo side effect trùng ngoài dự kiến.

Test nên xác minh process invocation qua fake executable hoặc process runner mock, đồng thời có integration test trên từng OS thực sự hỗ trợ. Không chỉ kiểm tra command string cuối cùng; cần assert executable, từng argument, cwd, environment, timeout và output policy.

## 22. Lỗi thiết kế thường gặp

- Ghép command string từ operation, option và path do client gửi.
- Dùng exec hoặc shell command với input không tin cậy.
- Allowlist tên executable nhưng tìm binary qua PATH không kiểm soát.
- Cho client gửi args array tùy ý rồi gọi spawn.
- Tin shell:false là đủ để chống option injection.
- Không xác minh chương trình hỗ trợ -- nhưng dựa vào terminator này.
- Dùng regex xóa ../ hoặc ..\ thay path parser/canonicalization.
- So sánh path bằng startsWith(root) mà không kiểm tra component boundary.
- Chỉ gọi path.normalize rồi coi path an toàn, bỏ qua symlink/TOCTOU.
- Cho client chỉ định cwd, env, config path, plugin hoặc output directory.
- Dùng original filename/display name làm path hoặc tên output.
- Cho process chạy với quyền root/administrator hoặc network access không cần thiết.
- Không giới hạn timeout, process tree, memory, output và concurrency.
- Trả stderr/stack trace/path vật lý cho client.
- Tin exit code 0 hoặc extension file là đủ để publish output.
- Không test khác biệt Windows/POSIX và shell-specific behavior.

## 23. Checklist triển khai

- [ ] API nhận operation key và resource ID; không nhận command string, executable path hoặc argument list tùy ý.
- [ ] Command allowlist ánh xạ operation sang executable absolute path do server quản lý.
- [ ] Binary và thư mục cấu hình được bảo vệ khỏi quyền ghi của user không tin cậy.
- [ ] Process API dùng executable/argument array riêng và tắt shell.
- [ ] Option name là hằng số; option value là enum/range đã validate.
- [ ] Positional argument được kiểm tra theo contract; `--` chỉ dùng khi executable hỗ trợ.
- [ ] Path được lấy từ object record sau authorization, không lấy trực tiếp từ request.
- [ ] Root directory được chọn từ allowlist cấu hình server; path containment dùng canonical path và component-aware comparison.
- [ ] Symlink, junction, reparse point, hardlink và TOCTOU được đánh giá theo OS/threat model.
- [ ] Input root và output root tách biệt; output name do server sinh và tạo exclusive.
- [ ] Cwd cố định; environment tối thiểu; PATH và runtime variables được kiểm soát.
- [ ] Process chạy với least privilege, sandbox/network/resource policy phù hợp.
- [ ] Có timeout, kill process tree, concurrency limit và cleanup.
- [ ] stdout/stderr/file output được giới hạn, xác minh và xử lý như dữ liệu không tin cậy.
- [ ] Log structured, có correlation ID, redact secret và không ghi path/payload nhạy cảm.
- [ ] Test command/option/path allowlist, option injection, traversal, symlink, cross-tenant access và OS differences.
- [ ] Không publish output trước khi kiểm tra loại, kích thước, trạng thái scan và quyền truy cập.

Allowlist command, option và path tạo thành ba ranh giới riêng khi ứng dụng gọi chương trình hệ điều hành. Chọn executable từ mapping cố định; tạo option từ enum và hằng số server-side; lấy file qua object ID đã authorize rồi resolve bên trong root được phép. Gọi process bằng argument array không dùng shell, đồng thời kiểm soát cwd, environment, quyền, timeout và output. Path canonicalization phải xét symlink, khác biệt hệ điều hành và TOCTOU. Kiểm thử cả executable thực tế lẫn từng argument và filesystem boundary để request không thể biến một thao tác nghiệp vụ thành lệnh hoặc truy cập tùy ý.
