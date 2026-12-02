# Đọc workspace tạm và thao tác đường dẫn an toàn

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Custom actions  
> **Mục tiêu:** Xây dựng custom Scaffolder action có thể đọc, tạo, cập nhật và xóa file trong workspace của một lần chạy template mà không cho phép đường dẫn thoát khỏi thư mục được cấp. Bài học áp dụng vào các workflow tự phục vụ của Backstage, nơi Software Templates tạo repository, catalog descriptor, cấu hình CI/CD và tài liệu TechDocs.

## 1. Vì sao custom action cần hiểu workspace?

Custom action mở rộng khả năng của Backstage Scaffolder bằng logic riêng của tổ chức. Một action có thể tạo file cấu hình, đọc metadata đã sinh, chuyển đổi nội dung, kiểm tra cấu trúc repository hoặc chuẩn bị artifact cho bước publish tiếp theo.

Trong một portal kết hợp Software Catalog, Software Templates và TechDocs, các file trung gian thường được tạo trong cùng một lần chạy:

- Template fetch skeleton vào workspace.
- Custom action bổ sung file CI/CD hoặc policy.
- Action khác kiểm tra catalog-info.yaml và README.
- Publish action đẩy kết quả lên Git.
- Một bước tiếp theo có thể dùng file được tạo để đăng ký entity hoặc build tài liệu.

Nếu custom action ghi file vào thư mục không đúng, bước publish có thể lấy nhầm dữ liệu. Nếu action nhận tên file từ người dùng rồi ghép trực tiếp với workspace path, người dùng có thể thử đường dẫn như ../../outside.txt để ghi ra ngoài vùng làm việc. Đây là lỗi path traversal và có thể ảnh hưởng tới file khác trên máy chạy Backstage.

Cần hiểu ba nguyên tắc:

1. Workspace là vùng làm việc của một task Scaffolder.
2. Mọi đường dẫn xuất phát từ input cần được giới hạn bên trong workspace hoặc thư mục tạm mà action sở hữu.
3. Không coi tên file, thư mục hoặc nội dung archive do người dùng cung cấp là dữ liệu đáng tin cậy.

## 2. ctx.workspacePath là gì?

Khi Scaffolder gọi handler của custom action, context có thuộc tính `ctx.workspacePath` chứa đường dẫn tuyệt đối tới thư mục làm việc của lần chạy template.

Ví dụ:

~~~typescript
async handler(ctx) {
  ctx.logger.info('Workspace: ' + ctx.workspacePath);
}
~~~

Workspace là nơi các action trong cùng task trao đổi file. Nếu một action tạo `catalog-info.yaml` tại đây, action sau có thể đọc file đó trước khi publish repository.

Các đặc điểm quan trọng:

- Workspace thuộc về một lần chạy template/task.
- Nhiều step trong cùng task dùng chung vùng làm việc này.
- Các action có thể đọc kết quả do step trước tạo ra.
- Đường dẫn workspace do Scaffolder cấp; không tự suy ra từ `process.cwd()` hoặc thư mục source code của backend.
- Không lưu dữ liệu nghiệp vụ lâu dài trong workspace vì đây là vùng làm việc của task, không phải storage bền vững.

~~~mermaid
flowchart TD
  Task["Scaffolder task"]
  Workspace["ctx.workspacePath<br/>workspace của task"]
  Fetch["fetch:template"]
  Custom["Custom action<br/>đọc / ghi file"]
  Publish["publish action"]
  Register["catalog:register"]

  Task --> Workspace
  Workspace --> Fetch
  Fetch --> Custom
  Custom --> Publish
  Publish --> Register
~~~

Ví dụ: fetch:template tạo `skeleton/README.md`, custom action đọc file đó để thêm nội dung vận hành, sau đó publish action sử dụng kết quả đã hoàn thiện.

### 2.1. Không dùng process.cwd() làm workspace

`process.cwd()` là thư mục làm việc của tiến trình Node.js. Nó có thể là thư mục cài đặt backend, thư mục container hoặc một vị trí do cách khởi chạy service quyết định.

Nếu custom action ghi file vào `process.cwd()`, file có thể nằm ngoài task workspace và không được publish cùng repository. Nếu input điều khiển đường dẫn, lỗi còn có thể ghi đè file ứng dụng.

Luôn bắt đầu từ `ctx.workspacePath` khi file là một phần của nội dung template. Chỉ dùng đường dẫn cấu hình cố định cho dữ liệu mà action thực sự được phép truy cập bên ngoài workspace và đã có ranh giới bảo vệ riêng.

## 3. Phân biệt workspace với thư mục tạm riêng của action

Backstage cung cấp `ctx.createTemporaryDirectory()` để custom action tạo một thư mục tạm riêng trên runner. Thư mục này được tự động dọn dẹp theo vòng đời mà Scaffolder quản lý.

| Nhu cầu | Nơi lưu phù hợp | Lý do |
| --- | --- | --- |
| File cần step sau đọc hoặc publish | `ctx.workspacePath` | Chia sẻ trong task |
| File cấu hình được tạo cho repository | `ctx.workspacePath` | Là một phần của kết quả template |
| Archive tải về chỉ để giải nén/kiểm tra | Thư mục từ `ctx.createTemporaryDirectory()` | Không làm bẩn output repository |
| File JSON trung gian chỉ dùng trong một action | Thư mục tạm của action | Tách dữ liệu scratch khỏi kết quả |
| Cache hoặc dữ liệu cần tồn tại qua nhiều task | Cache service hoặc storage phù hợp | Workspace không phải nơi lưu trữ lâu dài |
| Báo cáo cần người dùng tải xuống hoặc publish | Workspace hoặc output được thiết kế rõ ràng | Cần tồn tại tới bước tiêu thụ |

Ví dụ tạo thư mục tạm:

~~~typescript
async handler(ctx) {
  const scratchPath = await ctx.createTemporaryDirectory();

  ctx.logger.info('Created temporary workspace for intermediate files');

  // Lưu archive hoặc dữ liệu trung gian trong scratchPath.
}
~~~

Nếu action tải một archive về để đọc metadata rồi chỉ ghi các file cần thiết vào repository, hãy tải archive vào thư mục tạm. Sau khi xử lý, chỉ đưa output mong muốn vào `ctx.workspacePath`.

Không tự tạo thư mục ngẫu nhiên dưới `/tmp` hoặc ổ đĩa hệ thống. Dùng helper của context để Scaffolder quản lý vòng đời thư mục tạm.

### 3.1. Workspace và task recovery

Task recovery và workspace serialization là hai khả năng liên quan nhưng khác nhau. Khi bật task recovery, Scaffolder có thể tiếp tục task sau khi worker dừng. Tuy nhiên, workspace filesystem không tự được lưu bền vững chỉ vì recovery được bật.

Nếu cần workspace tồn tại qua lần restart, phải cài và cấu hình workspace provider tương ứng bằng `scaffolder.taskRecovery.workspaceProvider`. Nếu không có provider serialization, không thiết kế custom action dựa trên giả định file trong workspace chắc chắn còn sau khi backend restart.

## 4. Path traversal: rủi ro khi ghép đường dẫn từ input

Giả sử template cho phép người dùng nhập tên file:

~~~yaml
parameters:
  - title: File cần tạo
    required:
      - filename
    properties:
      filename:
        title: Tên file
        type: string
~~~

Custom action có thể nhận `ctx.input.filename`. Nếu viết:

~~~typescript
const targetPath = path.join(ctx.workspacePath, ctx.input.filename);
await fs.outputFile(targetPath, ctx.input.contents);
~~~

đây là cách xử lý không an toàn. Người dùng có thể gửi các giá trị như:

| Input | Ý định tấn công hoặc lỗi |
| --- | --- |
| `../../outside.txt` | Lùi ra khỏi workspace |
| `../../../app-config.yaml` | Thử ghi vào cấu hình backend |
| `/etc/hosts` | Dùng đường dẫn tuyệt đối trên Linux |
| `C:\Windows\Temp\file.txt` | Dùng đường dẫn tuyệt đối trên Windows |
| `..\..\outside.txt` | Dùng dấu phân cách Windows để traversal |
| `folder/../../outside.txt` | Traversal sau một đoạn đường dẫn hợp lệ |

`path.join()` hoặc `path.resolve()` chỉ chuẩn hóa đường dẫn; chúng không tự áp dụng chính sách rằng kết quả phải nằm bên trong workspace. Không dùng phép nối chuỗi, template string hoặc join thông thường làm ranh giới bảo mật cho input do người dùng kiểm soát.

## 5. Dùng resolveSafeChildPath để giới hạn đường dẫn

Backstage cung cấp hàm `resolveSafeChildPath(base, path)` từ package `@backstage/backend-plugin-api`. Hàm nhận thư mục gốc và đường dẫn đích, sau đó trả về đường dẫn được bảo đảm nằm trong hoặc trùng với thư mục gốc; nếu đường dẫn thoát khỏi base, thao tác sẽ bị từ chối.

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';

const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.filename,
);
~~~

Dùng helper này cho các thao tác đọc, ghi, xóa, kiểm tra hoặc giải nén file khi đường dẫn có thể bắt nguồn từ input.

Ví dụ ghi file:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function writeWorkspaceFile(
  workspacePath: string,
  filename: string,
  contents: string,
) {
  const targetPath = resolveSafeChildPath(workspacePath, filename);

  await fs.outputFile(targetPath, contents, 'utf8');
}
~~~

### 5.1. Base path phải là đúng thư mục được phép

Đối số thứ nhất xác định ranh giới. Nếu truyền nhầm thư mục gốc rộng như `/` hoặc thư mục cài đặt backend, helper sẽ bảo vệ trong phạm vi quá lớn và không đạt mục tiêu cô lập task.

Ví dụ đúng:

~~~typescript
const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  relativeFilename,
);
~~~

Ví dụ không đúng về mặt thiết kế:

~~~typescript
const targetPath = resolveSafeChildPath(
  process.cwd(),
  relativeFilename,
);
~~~

Hãy chọn base path nhỏ nhất mà action cần sử dụng. Nếu action xử lý archive trong scratch directory, base path phải là scratch directory chứ không phải toàn bộ filesystem.

### 5.2. Dùng isChildPath khi chỉ cần kiểm tra

Nếu chỉ muốn kiểm tra một đường dẫn đã có có nằm trong thư mục cho phép hay không, Backstage cũng cung cấp `isChildPath`. Hàm này phù hợp cho một phép kiểm tra, còn khi cần tạo đường dẫn an toàn để thao tác thì dùng `resolveSafeChildPath`.

Không tự viết lại logic kiểm tra bằng phép so sánh chuỗi như `target.startsWith(base)`. So sánh chuỗi có thể nhầm các đường dẫn có tiền tố giống nhau, khác separator hoặc khác cách chuẩn hóa.

## 6. Kiểm tra input trước khi thao tác filesystem

Schema input của custom action nên giới hạn kiểu dữ liệu, độ dài và định dạng. Với đường dẫn tương đối, nên từ chối các dạng tuyệt đối, segment traversal, separator không mong muốn và giá trị rỗng.

Ví dụ helper kiểm tra đường dẫn tương đối dùng separator dấu gạch chéo:

~~~typescript
import { posix, win32 } from 'node:path';
import { InputError } from '@backstage/errors';

function assertRelativeWorkspacePath(value: string) {
  const segments = value.split('/');

  if (
    !value ||
    value.includes('\0') ||
    value.includes('\\') ||
    posix.isAbsolute(value) ||
    win32.isAbsolute(value) ||
    segments.some(segment =>
      segment === '' || segment === '.' || segment === '..',
    )
  ) {
    throw new InputError('Expected a safe relative workspace path');
  }
}
~~~

Helper này đặt quy ước input cho template, còn `resolveSafeChildPath` vẫn là lớp bảo vệ đường dẫn cuối cùng. Không bỏ helper an toàn chỉ vì schema đã lọc các chuỗi `..`.

Một số nguyên tắc:

- Chấp nhận đường dẫn tương đối như `config/app.yaml`.
- Giới hạn độ dài đường dẫn và kích thước nội dung.
- Không chấp nhận đường dẫn tuyệt đối nếu action chỉ cần thao tác trong workspace.
- Chuẩn hóa quy ước separator để template chạy nhất quán trên Windows và Linux.
- Dùng allowlist extension nếu action chỉ xử lý một số loại file.
- Không tin giá trị do frontend gửi; input schema và handler backend phải cùng xác thực.

## 7. Ví dụ custom action ghi file an toàn

Action sau nhận đường dẫn tương đối và nội dung, kiểm tra input, giải quyết đường dẫn trong workspace rồi tạo file. Action cũng trả về đường dẫn tương đối để step tiếp theo có thể tham chiếu mà không tiết lộ absolute path của runner.

~~~typescript
import { posix, win32, dirname } from 'node:path';
import { InputError } from '@backstage/errors';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';

export const createWorkspaceFileAction = () =>
  createTemplateAction({
    id: 'my-company:workspace:file:create',
    description: 'Create a file inside the Scaffolder workspace',
    schema: {
      input: {
        relativePath: z =>
          z.string().min(1).max(240),
        contents: z =>
          z.string().max(262144),
      },
      output: {
        relativePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const relativePath = ctx.input.relativePath;
      const segments = relativePath.split('/');

      if (
        relativePath.includes('\0') ||
        relativePath.includes('\\') ||
        posix.isAbsolute(relativePath) ||
        win32.isAbsolute(relativePath) ||
        segments.some(segment =>
          segment === '' || segment === '.' || segment === '..',
        )
      ) {
        throw new InputError('relativePath must stay inside the workspace');
      }

      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        relativePath,
      );

      await fs.ensureDir(dirname(targetPath));
      await fs.outputFile(targetPath, ctx.input.contents, 'utf8');

      ctx.logger.info('Created workspace file: ' + relativePath);
      ctx.output('relativePath', relativePath);
    },
  });
~~~

Các điểm quan trọng:

- ID action có namespace để tránh trùng với built-in action.
- Input schema giới hạn đường dẫn và kích thước nội dung.
- Handler kiểm tra quy ước đường dẫn tương đối.
- `resolveSafeChildPath` tạo target path trong workspace.
- `ensureDir` tạo thư mục cha nếu cần.
- `outputFile` ghi nội dung UTF-8.
- Output chỉ trả relative path, không trả đường dẫn tuyệt đối trên runner.

Không log nội dung file nếu file có thể chứa secret, token hoặc cấu hình nội bộ. Nếu action nhận dữ liệu nhạy cảm, phải kiểm soát cả log và output của Scaffolder task.

## 8. Đọc file trong workspace an toàn

Đọc file cũng cần giới hạn đường dẫn. Nếu người dùng có thể chọn tên file, không dùng trực tiếp giá trị đó với `fs.readFile()`.

Ví dụ:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

async function readWorkspaceText(
  workspacePath: string,
  relativePath: string,
) {
  const targetPath = resolveSafeChildPath(workspacePath, relativePath);
  const stat = await fs.lstat(targetPath);

  if (stat.isSymbolicLink() || !stat.isFile()) {
    throw new InputError('Expected a regular file inside the workspace');
  }

  const maxBytes = 1024 * 1024;
  if (stat.size > maxBytes) {
    throw new InputError('File exceeds the allowed size');
  }

  return fs.readFile(targetPath, 'utf8');
}
~~~

`lstat()` lấy metadata của chính path entry và cho phép kiểm tra file có phải symbolic link hay không. Giới hạn kích thước giúp tránh đọc một file rất lớn vào bộ nhớ chỉ vì input trỏ tới file đó.

Nếu action đọc nhiều file:

- Xác định thư mục gốc cần đọc.
- Resolve từng đường dẫn con bằng helper an toàn.
- Duyệt thư mục với `readdir({ withFileTypes: true })`.
- Bỏ qua hoặc từ chối symbolic link nếu nghiệp vụ không cần chúng.
- Chỉ đọc loại file nằm trong allowlist.
- Giới hạn số file, kích thước mỗi file và tổng dữ liệu đọc.

## 9. Liệt kê thư mục và duyệt cây file

Một custom action có thể cần tạo manifest hoặc kiểm tra cấu trúc repository. Khi duyệt cây file, cần kiểm soát mọi entry thay vì đệ quy theo đường dẫn do input tự tạo.

Ví dụ duyệt một thư mục con:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function listWorkspaceFiles(
  workspacePath: string,
  relativeDirectory: string,
) {
  const directoryPath = resolveSafeChildPath(
    workspacePath,
    relativeDirectory,
  );

  const entries = await fs.readdir(directoryPath, {
    withFileTypes: true,
  });

  return entries
    .filter(entry => entry.isFile())
    .map(entry => entry.name);
}
~~~

Ví dụ trên chỉ liệt kê file trực tiếp trong thư mục. Nếu cần duyệt đệ quy, hãy:

1. Resolve thư mục gốc một lần.
2. Dùng `Dirent` để phân biệt file, directory và symbolic link.
3. Chỉ đệ quy vào directory thực.
4. Từ chối hoặc bỏ qua symbolic link theo chính sách.
5. Giới hạn độ sâu và số entry.
6. Resolve đường dẫn từng child trước khi đọc hoặc ghi.

Không dùng `readdir()` rồi ghép tên entry vào path bằng chuỗi nối trực tiếp.

## 10. Xóa file hoặc thư mục mà không xóa nhầm workspace

Custom action có thể cần xóa file tạm hoặc thư mục build. Phải xác định rõ action chỉ được xóa đối tượng nào.

Ví dụ xóa một file tương đối:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

async function removeWorkspaceFile(
  workspacePath: string,
  relativePath: string,
) {
  if (!relativePath || relativePath === '.' || relativePath === '/') {
    throw new InputError('Refusing to remove the workspace root');
  }

  const targetPath = resolveSafeChildPath(workspacePath, relativePath);
  const stat = await fs.lstat(targetPath);

  if (stat.isSymbolicLink()) {
    throw new InputError('Refusing to remove a symbolic link');
  }

  await fs.remove(targetPath);
}
~~~

Không dùng input để xóa trực tiếp workspace root. Không chạy `fs.emptyDir(ctx.workspacePath)` hoặc `fs.remove(ctx.workspacePath)` trừ khi action thực sự chịu trách nhiệm kết thúc và dọn toàn bộ workspace theo một thiết kế được kiểm soát rõ ràng.

Với thao tác xóa thư mục đệ quy, hãy xác minh path nằm trong thư mục con chuyên biệt mà action tạo ra. Tránh cho template truyền một đường dẫn rộng như `.` hoặc `output/..`.

## 11. Symbolic link, archive extraction và bản vá bảo mật

Chỉ dùng `resolveSafeChildPath` chưa đủ để bỏ qua việc cập nhật dependency và kiểm soát symbolic link.

Một symbolic link có thể trỏ từ một vị trí trong workspace tới một file hoặc thư mục ở ngoài workspace. Một chuỗi link trung gian hoặc dangling symlink có thể làm cho đường dẫn cuối cùng khác với đường dẫn mà người viết action tưởng rằng đang thao tác.

Backstage đã công bố GHSA-2p49-45hj-7mc9 / CVE-2026-24047 về khả năng vượt qua kiểm tra `resolveSafeChildPath` qua symlink chain và dangling symlink. Advisory liệt kê `@backstage/cli-common` phiên bản đến 0.1.16 là affected và từ 0.1.17 là patched; phần mô tả đồng thời nêu helper nằm trong `@backstage/backend-plugin-api` và yêu cầu kiểm tra phiên bản đã được sửa. Hãy đối chiếu advisory, release notes và lockfile để xác nhận toàn bộ dependency đang dùng đã nhận bản vá. <https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9>

Các biện pháp cần thực hiện:

- Dùng phiên bản Backstage và dependency path-resolution đã được vá.
- Không cho phép template không tin cậy tạo symbolic link tùy ý.
- Khi duyệt thư mục, không đệ quy qua symbolic link nếu không có nhu cầu rõ ràng.
- Khi đọc file, kiểm tra loại file bằng `lstat` và từ chối symlink nếu action chỉ cần regular file.
- Chạy backend bằng user hệ điều hành có quyền filesystem tối thiểu.
- Cô lập backend trong container hoặc runtime có filesystem access giới hạn.
- Không cho Scaffolder ghi vào thư mục chứa config, source code hoặc secret của backend.

### 11.1. Zip Slip khi giải nén archive

Archive có thể chứa entry như `../../outside.txt` hoặc đường dẫn tuyệt đối. Nếu thư viện giải nén ghi file theo tên entry mà không giới hạn base directory, archive có thể ghi ra ngoài thư mục đích.

Khi giải nén:

1. Đọc metadata từng entry trước khi ghi.
2. Từ chối đường dẫn tuyệt đối và segment traversal.
3. Resolve mỗi entry bằng `resolveSafeChildPath(extractRoot, entryPath)`.
4. Từ chối symbolic link và hard link nếu không có use case được kiểm soát.
5. Giới hạn số lượng file, tổng dung lượng sau giải nén và độ sâu thư mục.
6. Chỉ cho phép extension hoặc loại file cần thiết.
7. Không tự động giải nén vào `ctx.workspacePath` nếu archive không đáng tin cậy; dùng scratch directory trước rồi chuyển các file đã kiểm tra sang workspace.

Không dựa vào tên archive hoặc việc file được tải từ SCM nội bộ để mặc định nội dung an toàn.

## 12. Dùng thư mục tạm để tải và xử lý dữ liệu trung gian

Ví dụ tải một archive vào thư mục tạm, sau đó chỉ đưa file kết quả đã kiểm tra vào workspace:

~~~typescript
import type { ActionContext } from '@backstage/plugin-scaffolder-node';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function prepareArchive(ctx: ActionContext) {
  const scratchPath = await ctx.createTemporaryDirectory();
  const archivePath = resolveSafeChildPath(
    scratchPath,
    'source.zip',
  );

  // Tải archive vào archivePath bằng HTTP client có timeout và giới hạn kích thước.
  // Kiểm tra archive, entry path, loại file và dung lượng trước khi sử dụng.

  const outputPath = resolveSafeChildPath(
    ctx.workspacePath,
    'generated/manifest.json',
  );

  await fs.outputFile(outputPath, JSON.stringify({ ready: true }), 'utf8');
}
~~~

Đoạn code tập trung vào ranh giới filesystem; phần tải và giải nén cần dùng thư viện có hỗ trợ giới hạn kích thước, timeout và kiểm tra entry. Không giải nén archive bằng một lệnh shell chứa path do người dùng gửi.

Dữ liệu trung gian nên được xóa tự động cùng thư mục tạm. Chỉ file kết quả cần bước tiếp theo mới được ghi vào workspace.

## 13. Hủy thao tác, giới hạn tài nguyên và log

Custom action chạy trong task Scaffolder. Nếu task bị hủy hoặc backend cần dừng action, context có thể cung cấp `ctx.signal`. Các thao tác mạng hoặc công việc dài nên tôn trọng signal này khi thư viện hỗ trợ.

Một số giới hạn nên áp dụng:

| Tài nguyên | Kiểm soát |
| --- | --- |
| Kích thước input | Giới hạn độ dài filename và contents trong schema |
| Kích thước file đọc | Kiểm tra `stat.size` trước khi load vào memory |
| Số lượng file | Giới hạn số entry khi scan workspace |
| Độ sâu thư mục | Dừng traversal khi vượt ngưỡng |
| Archive | Giới hạn compressed size, uncompressed size và số entry |
| Thời gian xử lý | Dùng timeout cho network request và hỗ trợ abort signal |
| Dung lượng workspace | Chỉ tạo output cần thiết; không nhân bản file lớn không cần thiết |

Log nên ghi thông tin phục vụ điều tra như task ID, step ID, relative path và kết quả thao tác. Không log nội dung file nhạy cảm, token, secret hoặc absolute path nếu không cần thiết.

Ví dụ:

~~~typescript
ctx.logger.info('Processing workspace file for task ' + ctx.task.id);
~~~

Không trả toàn bộ file content hoặc secret trong `ctx.output`. Chỉ xuất các metadata cần thiết để step tiếp theo sử dụng.

### 13.1. Không dùng workspace làm nơi lưu trạng thái bền vững

Nếu action cần ghi nhận rằng một API call đã tạo resource ở hệ thống bên ngoài, hãy dùng checkpoint hoặc storage phù hợp để quản lý trạng thái và khả năng retry. Không giả định file trong workspace sẽ là bản ghi bền vững sau task recovery.

Tài liệu Backstage phân biệt task recovery với workspace serialization. Nếu workflow cần khôi phục filesystem sau restart, phải cấu hình workspace provider tương ứng; nếu không, thiết kế action sao cho có thể tái tạo file hoặc xử lý lại một cách an toàn.

## 14. Đăng ký custom action và dùng trong template

Custom action được tạo bằng `createTemplateAction` và đăng ký với Scaffolder backend. Tên action nên có namespace của tổ chức và theo dạng provider:entity:verb để tránh xung đột với action built-in.

Ví dụ đăng ký action qua backend module:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createWorkspaceFileAction } from './actions/createWorkspaceFile';

export const customScaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'workspace-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createWorkspaceFileAction());
      },
    });
  },
});
~~~

Cách đăng ký module và extension point cần khớp với backend system và package version của ứng dụng.

Template có thể gọi action:

~~~yaml
steps:
  - id: create-config
    name: Tạo file cấu hình
    action: my-company:workspace:file:create
    input:
      relativePath: config/service.yaml
      contents: |
        service:
          name: payments-api
          owner: group:default/payments

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: github.com?owner=platform-engineering&repo=payments-api
~~~

Action đầu ghi file trong workspace; publish action sau có thể đưa file đó vào repository. Nếu action ghi nhầm vào scratch directory, file sẽ không được publish cùng kết quả template.

## 15. Kiểm thử custom action với workspace giả lập

Backstage cung cấp `createMockActionContext` trong package `@backstage/plugin-scaffolder-node-test-utils`. Test có thể cung cấp workspacePath riêng để kiểm tra file được ghi vào đúng nơi.

Ví dụ:

~~~typescript
import fs from 'fs-extra';
import path from 'node:path';
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createWorkspaceFileAction } from './createWorkspaceFile';

describe('my-company:workspace:file:create', () => {
  const workspacePath = createMockDirectory().resolve('workspace');
  const action = createWorkspaceFileAction();

  it('writes a file inside the workspace', async () => {
    const ctx = createMockActionContext({
      input: {
        relativePath: 'generated/README.md',
        contents: '# Payments API',
      },
      workspacePath,
    });

    await action.handler(ctx);

    await expect(
      fs.readFile(
        path.join(workspacePath, 'generated', 'README.md'),
        'utf8',
      ),
    ).resolves.toBe('# Payments API');
  });

  it('rejects a path that traverses outside the workspace', async () => {
    const ctx = createMockActionContext({
      input: {
        relativePath: '../outside.txt',
        contents: 'should not be written',
      },
      workspacePath,
    });

    await expect(action.handler(ctx)).rejects.toThrow();
  });
});
~~~

### 15.1. Ma trận kiểm thử bảo mật

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `generated/README.md` | Ghi thành công bên trong workspace |
| `../outside.txt` | Bị từ chối |
| `/etc/passwd` | Bị từ chối |
| Đường dẫn Windows tuyệt đối | Bị từ chối |
| Đường dẫn chứa segment `..` | Bị từ chối |
| File không tồn tại khi đọc | Trả lỗi rõ ràng |
| Directory thay cho file | Bị từ chối |
| File vượt giới hạn kích thước | Bị từ chối |
| Symbolic link trỏ ra ngoài | Bị từ chối; dependency path resolution phải được vá |
| Archive có entry traversal | Entry bị từ chối trước khi ghi |
| Task bị hủy | Action dừng khi thao tác hỗ trợ abort signal |
| Scratch directory | Được cleanup theo vòng đời của helper |

Test symlink nên chạy trên môi trường hỗ trợ symlink và có quyền tạo link. Kiểm thử cần bao gồm link trực tiếp, link chain và dangling link; đồng thời xác nhận dependency đang dùng có bản vá bảo mật.

## 16. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| File không xuất hiện trong repository | Action ghi vào thư mục tạm thay vì workspace | Ghi output cần publish vào `ctx.workspacePath` |
| File nằm trong thư mục backend | Dùng `process.cwd()` hoặc đường dẫn hard-code | Dùng workspace path do context cấp |
| Action báo path escapes base | Input có traversal hoặc đường dẫn tuyệt đối | Kiểm tra relative path và resolve an toàn |
| Ghi file thành công nhưng bước sau không đọc được | Các step dùng đường dẫn khác nhau hoặc file nằm sai thư mục | Chuẩn hóa relative path trong toàn workflow |
| File đọc được nhưng nội dung quá lớn | Không có giới hạn kích thước | Kiểm tra `stat.size` trước khi đọc |
| Archive ghi file ra ngoài thư mục đích | Zip Slip hoặc symlink entry | Kiểm tra từng entry và dùng safe child path |
| Action hoạt động trên Linux nhưng lỗi trên Windows | Separator hoặc đường dẫn ổ đĩa không được xử lý thống nhất | Dùng helper của Backstage và quy ước relative path rõ ràng |
| Symlink traversal vẫn có thể xảy ra | Dependency path resolution chưa nhận bản vá | Kiểm tra advisory và lockfile, nâng cấp dependency |
| Workspace mất sau khi restart | Task recovery chưa cấu hình workspace provider | Cấu hình provider hoặc thiết kế lại để tái tạo workspace |
| Thư mục tạm còn dữ liệu ngoài dự kiến | Dùng thư mục tự tạo thay vì context helper | Dùng `ctx.createTemporaryDirectory()` |
| Xóa nhầm file khác | Xóa path từ input mà không giới hạn base hoặc phạm vi | Resolve safe path, kiểm tra root và loại file trước khi xóa |

## 17. Bài thực hành: tạo action đọc và ghi manifest an toàn

### Mục tiêu

Tạo custom action cho template Payments API để:

- Đọc một file cấu hình trong workspace.
- Kiểm tra file tồn tại và không vượt giới hạn kích thước.
- Tạo manifest JSON trong thư mục generated.
- Trả về relative path để step tiếp theo sử dụng.
- Từ chối đường dẫn thoát khỏi workspace.

### Bước 1 — Khai báo input

Tạo input gồm:

- `sourcePath`: đường dẫn tương đối tới file cần đọc.
- `outputPath`: đường dẫn tương đối tới file manifest cần ghi.
- `maxBytes`: giới hạn kích thước file đọc, có default và maximum phù hợp.

### Bước 2 — Kiểm tra đường dẫn

- Từ chối đường dẫn rỗng và tuyệt đối.
- Từ chối segment `.` và `..`.
- Từ chối backslash nếu quy ước action dùng `/`.
- Dùng `resolveSafeChildPath` cho source và destination.

### Bước 3 — Đọc source

- Dùng `lstat` để kiểm tra file thường.
- Kiểm tra kích thước trước khi đọc.
- Đọc theo encoding đã quy định.
- Xử lý `ENOENT`, `EACCES` và file không phải regular file.

### Bước 4 — Tạo manifest

- Parse nội dung theo format dự kiến.
- Chỉ lấy các field cần thiết.
- Ghi JSON vào output path trong workspace.
- Trả relative path qua `ctx.output`.

### Bước 5 — Kiểm thử

Thử file hợp lệ, file thiếu, directory thay cho file, file quá lớn, path traversal, absolute path và symlink. Xác nhận mọi trường hợp bị từ chối đều không tạo file ngoài workspace.

### Tiêu chí hoàn thành

- Action chỉ thao tác trong workspace được cấp.
- File được tạo có thể được step publish tiếp theo sử dụng.
- Scratch data không xuất hiện trong repository.
- Input không hợp lệ bị từ chối ở backend.
- File lớn, symlink và archive được kiểm soát.
- Log không chứa nội dung nhạy cảm.
- Test bao gồm cả path hợp lệ và path traversal.

## 18. Checklist trước khi phát hành custom action thao tác filesystem

- [ ] Xác định file nào thuộc output repository và file nào chỉ là scratch.
- [ ] Dùng `ctx.workspacePath` cho file cần chia sẻ giữa các step.
- [ ] Dùng `ctx.createTemporaryDirectory()` cho dữ liệu trung gian.
- [ ] Không dùng `process.cwd()` hoặc path hard-code làm workspace.
- [ ] Không nối chuỗi hoặc chỉ dùng `path.join()` với input không tin cậy.
- [ ] Dùng `resolveSafeChildPath` với base path nhỏ nhất phù hợp.
- [ ] Kiểm tra input là relative path theo quy ước của action.
- [ ] Kiểm tra kiểu file bằng `lstat` khi đọc hoặc xóa.
- [ ] Không đi theo symbolic link ngoài phạm vi đã cho phép.
- [ ] Cập nhật dependency theo advisory symlink/path traversal hiện hành.
- [ ] Giới hạn kích thước file, số lượng entry, độ sâu và dung lượng archive.
- [ ] Kiểm tra từng archive entry trước khi giải nén.
- [ ] Không cho phép xóa workspace root hoặc thư mục rộng ngoài phạm vi action.
- [ ] Dùng `ctx.signal` cho thao tác dài nếu thư viện hỗ trợ.
- [ ] Không log secret hoặc nội dung file nhạy cảm.
- [ ] Kiểm thử traversal trên cả Windows và Linux khi ứng dụng chạy đa nền tảng.
- [ ] Kiểm thử symlink chain và dangling symlink với dependency đã vá.
- [ ] Nếu dùng task recovery, cấu hình workspace provider khi cần serialization.

## Tài liệu tham khảo

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): tạo action, schema input/output, context và temporary directory.
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html): workspacePath, createTemporaryDirectory, signal và các thuộc tính context.
- [Backstage — resolveSafeChildPath API](https://backstage.io/api/next/functions/_backstage_backend-plugin-api.index.resolveSafeChildPath.html): giới hạn đường dẫn bên trong base path.
- [Backstage — SECURITY.md](https://github.com/backstage/backstage/blob/master/SECURITY.md): quy tắc local file path resolution và khuyến nghị dùng resolveSafeChildPath.
- [Backstage — Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): createMockActionContext và workspacePath trong unit test.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): task recovery và workspace serialization.
- [Backstage — GHSA-2p49-45hj-7mc9](https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9): symlink chain/dangling symlink bypass trong resolveSafeChildPath, công bố tháng 1/2026.

> **Lưu ý phiên bản:** API của Scaffolder context và helper path có thể thay đổi theo phiên bản Backstage. Các ví dụ dùng createTemplateAction, ctx.workspacePath, ctx.createTemporaryDirectory và resolveSafeChildPath; đối chiếu package đang khóa trong repository và kiểm tra advisory bảo mật trước khi phát hành.
