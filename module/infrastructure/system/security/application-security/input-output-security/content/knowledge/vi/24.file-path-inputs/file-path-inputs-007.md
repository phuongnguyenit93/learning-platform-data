# Dọn file tạm và output khi xử lý lỗi

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **File và path input**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Các tác vụ nhận upload, giải nén archive, chuyển đổi ảnh/tài liệu, tạo báo cáo hoặc xuất dữ liệu thường tạo file tạm và file output trung gian. Nếu xử lý thất bại giữa chừng, các file này có thể còn lại trên đĩa, bị phục vụ như kết quả hoàn chỉnh, chiếm dung lượng, làm lộ dữ liệu hoặc bị một request khác ghi đè. Việc dọn dẹp vì vậy là một phần của thiết kế bảo mật và tính toàn vẹn dữ liệu, không chỉ là công việc bảo trì.

Nguyên tắc chính là **mỗi tác vụ sở hữu một vùng tạm riêng, chỉ công bố output sau khi hoàn tất, và luôn dọn vùng tạm trên mọi đường kết thúc có thể kiểm soát**. Cleanup phải nhắm đúng tài nguyên do tác vụ tạo ra, không dựa vào tên file do người dùng cung cấp. Khi có lỗi, giữ nguyên lỗi gốc, thu hồi tài nguyên, xóa output chưa hoàn chỉnh và trả kết quả an toàn cho client.

## 1. File tạm và output dở dang tạo ra rủi ro gì?

File tạm thường được dùng để lưu nội dung upload, buffer khi chuyển đổi, kết quả giải nén hoặc dữ liệu đang được tạo. Output trung gian có thể là file .part, bản render chưa hoàn tất, file đã ghi một phần hoặc thư mục chứa nhiều thành phần của một báo cáo.

Nếu tác vụ lỗi mà không dọn dẹp đúng cách, có thể xảy ra:

- **Rò rỉ dữ liệu:** file upload, tài liệu đã giải mã, bản export hoặc nội dung nhạy cảm còn lại trong thư mục dùng chung.
- **Công bố kết quả không hoàn chỉnh:** người dùng tải được file chỉ chứa một phần dữ liệu nhưng hệ thống đánh dấu thành công.
- **Ghi đè hoặc trộn dữ liệu giữa các request:** nhiều tác vụ dùng chung tên file tạm hoặc cùng thư mục staging.
- **Cạn dung lượng:** request lỗi lặp lại để lại nhiều file tạm, làm đầy filesystem hoặc quota.
- **Path traversal khi cleanup:** tên file do client kiểm soát được dùng để ghép đường dẫn xóa, khiến ứng dụng xóa ngoài thư mục dự kiến.
- **Race condition hoặc symlink attack:** attacker thay đổi file/thư mục giữa bước kiểm tra và bước mở/xóa.
- **Rò rỉ qua log và lỗi:** thông báo lỗi để lộ absolute path, tên file nội bộ, nội dung nhạy cảm hoặc stack trace.

Cleanup không thể thay thế quyền tối thiểu, kiểm tra path, giới hạn dung lượng hoặc kiểm soát truy cập. Nó là một lớp bảo vệ bổ sung cho vòng đời tài nguyên.

## 2. Mô hình vòng đời: tạo, xử lý, công bố, dọn dẹp

Một tác vụ xử lý file nên có vòng đời tường minh:

1. Tạo một thư mục tạm riêng với tên do server sinh và quyền truy cập tối thiểu.
2. Tạo file trung gian mới bằng thao tác tạo độc quyền, không mở lại một tên có thể đã tồn tại.
3. Ghi và xử lý nội dung trong vùng staging; áp dụng giới hạn kích thước, thời gian và cấu trúc.
4. Xác minh kết quả: parse được, đúng định dạng, đủ dữ liệu và đáp ứng quy tắc nghiệp vụ.
5. Công bố output hoàn chỉnh bằng thao tác atomic trên cùng filesystem khi có thể.
6. Dọn file tạm và thư mục của tác vụ trong khối finally hoặc cơ chế cleanup tương đương.
7. Nếu tiến trình bị dừng đột ngột, một job dọn orphan có kiểm soát sẽ xử lý phần còn sót theo TTL và trạng thái tác vụ.

Sơ đồ:

~~~mermaid
flowchart TD
  A[Nhận yêu cầu] --> B[Tạo vùng staging riêng]
  B --> C[Ghi file tạm]
  C --> D[Parse, validate, transform]
  D --> E{Kết quả hợp lệ?}
  E -- Không --> F[Đánh dấu thất bại]
  F --> G[Xóa output dở dang và file tạm]
  E -- Có --> H[Đóng và flush file]
  H --> I[Công bố output hoàn chỉnh]
  I --> J[Dọn vùng staging]
  G --> K[Trả lỗi an toàn]
  J --> L[Trả kết quả]
~~~

Điểm quan trọng là output cuối không xuất hiện như một kết quả hợp lệ trước khi tác vụ hoàn tất. Nếu cần giữ file để điều tra lỗi, hãy chuyển nó vào vùng quarantine có quyền hạn và thời hạn lưu rõ ràng; không để nó trong thư mục public hoặc thư mục tạm dùng chung.

## 3. Tạo vùng tạm riêng và khó đoán

Không tạo file tạm bằng tên cố định như upload.tmp, result.tmp hoặc chỉ ghép timestamp. Hai request đồng thời có thể dùng chung tên; attacker có thể dự đoán tên và tạo trước một file hoặc symlink.

Hãy dùng API tạo thư mục tạm hoặc file tạm của runtime/OS:

- Sinh tên ngẫu nhiên đủ mạnh bởi hệ thống.
- Tạo file với chế độ độc quyền (exclusive create), thất bại nếu tên đã tồn tại.
- Đặt quyền đọc/ghi chỉ cho tài khoản service cần thiết, ví dụ 0600 cho file và quyền hạn chế cho thư mục trên hệ thống Unix-like.
- Dùng ACL tương đương trên Windows.
- Tạo một thư mục riêng cho từng job/request thay vì đặt tất cả file vào một thư mục chia sẻ.
- Không đặt file tạm trong web root, static asset directory hoặc thư mục được browser tải trực tiếp.

Ví dụ Node.js:

~~~js
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";

const jobDir = await fs.mkdtemp(
  path.join(os.tmpdir(), "document-job-")
);
const tempPath = path.join(jobDir, "output.part");

const handle = await fs.open(tempPath, "wx", 0o600);
try {
  await handle.writeFile(outputBuffer);
  await handle.sync();
} finally {
  await handle.close();
}
~~~

Ví dụ minh họa việc tạo thư mục ngẫu nhiên và mở file với cờ wx, nghĩa là tạo mới độc quyền và không ghi đè file có sẵn. outputBuffer ở đây giả định đã nằm trong giới hạn bộ nhớ; với nội dung lớn, dùng stream có backpressure và giới hạn byte. Quyền 0o600 áp dụng trên hệ thống hỗ trợ mode kiểu Unix; trên Windows cần xác minh ACL thực tế.

Nếu thư mục tạm nằm trong /tmp dùng chung, vẫn phải có thư mục riêng với tên khó đoán và quyền hạn chế. Không dùng API tạo tên tạm kiểu cũ chỉ sinh tên rồi mới mở file; khoảng trống giữa hai thao tác tạo điều kiện cho race condition.

## 4. Không dùng tên file do người dùng làm đường dẫn cleanup

Tên upload hoặc tên output do client gửi chỉ là metadata. Không ghép trực tiếp nó vào đường dẫn file tạm hoặc lệnh xóa:

~~~js
// Không an toàn: userFileName có thể chứa path traversal hoặc separator.
const tempPath = path.join(tempRoot, userFileName);
// ...
await fs.rm(path.join(tempRoot, userFileName));
~~~

Thay vào đó, server sinh một job ID ngẫu nhiên và dùng nó để đặt tên thư mục/file tạm. Tên gốc của người dùng chỉ được lưu như metadata đã validation, và chỉ được dùng khi hiển thị hoặc tạo tên download an toàn qua API framework.

Cleanup phải nhận một handle hoặc đường dẫn nội bộ đã được tạo bởi chính tác vụ. Không nhận cleanupPath từ request, query parameter, header, message queue hoặc tên file trong database nếu chưa được ràng buộc với job sở hữu tài nguyên.

Nếu cần xác minh đường dẫn nằm trong thư mục gốc cho phép, dùng path API để resolve và kiểm tra quan hệ thư mục:

~~~js
const root = path.resolve(temporaryRoot);
const candidate = path.resolve(root, generatedJobName);
const relative = path.relative(root, candidate);

if (
  relative === "" ||
  relative.startsWith("..") ||
  path.isAbsolute(relative)
) {
  throw new Error("Đường dẫn staging nằm ngoài vùng cho phép");
}
~~~

Đây chỉ là kiểm tra containment ở mức đường dẫn đã chuẩn hóa về mặt lexical. Nó không tự ngăn symlink bên trong cây thư mục hoặc thay đổi filesystem giữa lúc kiểm tra và lúc thao tác. Vùng cha phải do ứng dụng kiểm soát quyền ghi; với môi trường có attacker cùng quyền filesystem, dùng API dựa trên directory handle và tùy chọn không follow symlink nếu nền tảng hỗ trợ.

## 5. Dọn dẹp bằng finally và giữ nguyên lỗi gốc

Cleanup cần chạy khi xử lý thành công, lỗi parse, lỗi ghi, timeout hoặc cancellation. Cấu trúc try/finally đảm bảo phần dọn dẹp được gọi khi luồng điều khiển rời khối, kể cả khi có exception:

~~~js
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";

async function processDocument(inputBuffer) {
  const jobDir = await fs.mkdtemp(
    path.join(os.tmpdir(), "convert-job-")
  );
  const tempPath = path.join(jobDir, "converted.part");
  let operationError = null;

  try {
    const handle = await fs.open(tempPath, "wx", 0o600);
    try {
      const converted = await convertDocument(inputBuffer);
      await handle.writeFile(converted);
      await handle.sync();
    } finally {
      await handle.close();
    }

    return await readValidatedOutput(tempPath);
  } catch (error) {
    operationError = error;
    throw error;
  } finally {
    try {
      await fs.rm(jobDir, { recursive: true, force: true });
    } catch (cleanupError) {
      logCleanupFailure({
        jobId: path.basename(jobDir),
        code: cleanupError.code
      });

      if (!operationError) {
        throw cleanupError;
      }
    }
  }
}
~~~

Ví dụ minh họa nguyên tắc, không phải một pipeline chuyển đổi hoàn chỉnh. Trong production, cần kiểm tra stream đã đóng, file đã được xác minh và quyền truy cập phù hợp trước khi trả dữ liệu. Hàm cleanup chỉ xóa thư mục riêng do job tạo; không xóa thư mục cha hoặc dùng tên do người dùng cung cấp.

Nếu cả xử lý chính và cleanup đều lỗi, không được để lỗi cleanup che mất nguyên nhân ban đầu. Ghi nhận lỗi cleanup bằng log có cấu trúc và giữ lỗi gốc làm kết quả chính; nếu thao tác chính thành công nhưng cleanup thất bại, cần báo trạng thái cleanup riêng và xử lý theo chính sách vận hành. Không âm thầm bỏ qua cleanup failure vì nó có thể để lại dữ liệu nhạy cảm.

Với nhiều tài nguyên, quản lý từng handle rõ ràng hoặc dùng abstraction hỗ trợ tự động đóng. Đóng stream/file descriptor trước khi xóa file, đặc biệt trên Windows nơi file đang mở thường không thể xóa hoặc đổi tên như mong muốn.

## 6. Ghi output theo kiểu staging rồi mới publish

Không ghi trực tiếp output cuối cùng trong khi tác vụ còn có thể thất bại. Nếu process bị dừng giữa chừng, client hoặc worker khác có thể nhìn thấy file một phần nhưng tưởng là kết quả hoàn chỉnh.

Mẫu an toàn hơn:

1. Tạo file staging trong thư mục riêng, trên cùng filesystem với output đích.
2. Ghi toàn bộ nội dung và kiểm tra lỗi stream.
3. Flush/đóng file; khi yêu cầu độ bền dữ liệu cao, đồng bộ nội dung và metadata theo API filesystem phù hợp.
4. Xác minh kích thước, checksum, định dạng và quyền truy cập.
5. Đổi tên hoặc publish file staging thành output cuối bằng thao tác atomic trên cùng filesystem.
6. Chỉ sau khi publish thành công mới ghi metadata trạng thái COMPLETED hoặc trả URL download.

Ví dụ:

~~~js
const stagingPath = path.join(privateStagingDir, "report.part");
const finalPath = path.join(outputRoot, generatedOutputId + ".json");

await writeCompleteFile(stagingPath, reportBytes);
await validateReportFile(stagingPath);
await fs.rename(stagingPath, finalPath);
~~~

Tên generatedOutputId phải do server tạo, không lấy trực tiếp từ request. privateStagingDir và outputRoot phải nằm trên cùng filesystem nếu dựa vào rename atomic; rename giữa các filesystem có thể thất bại hoặc cần copy, làm mất tính atomic. Cần xác định hành vi khi đích đã tồn tại: một số thao tác rename có thể thay thế file cũ. Nếu không được phép ghi đè, dùng primitive tạo/publish không ghi đè phù hợp nền tảng hoặc cơ chế khóa/định danh duy nhất trong vùng output riêng.

Atomic rename giúp người đọc thấy file cũ hoặc file mới hoàn chỉnh thay vì trạng thái ghi dở trong những điều kiện filesystem hỗ trợ. Nó không tự đảm bảo tính bền vững sau mất điện, không ngăn người có quyền ghi thay thế file và không thay thế kiểm tra nội dung. Chọn mức flush, locking và durability theo yêu cầu của hệ thống.

Với output gồm nhiều file, không thể giả định nhiều lần rename tạo thành một transaction. Hãy ghi vào một thư mục version/job riêng, xác minh tất cả thành phần, rồi publish một manifest hoặc con trỏ phiên bản ở bước cuối. Consumer chỉ đọc các job có trạng thái hoàn tất và manifest hợp lệ.

## 7. Nếu lỗi xảy ra sau khi HTTP response đã bắt đầu?

Khi server stream output trực tiếp cho client, một phần bytes có thể đã được gửi trước khi lỗi xảy ra. Sau khi headers hoặc body đã được gửi, server thường không thể thay response thành một trang lỗi HTTP sạch hoặc thu hồi bytes mà client đã nhận.

Đối với báo cáo, archive hoặc file export cần hoàn chỉnh:

- Tạo và xác minh file trong staging trước khi bắt đầu response download.
- Chỉ gửi header thành công và stream file sau khi output hoàn chỉnh.
- Nếu stream lỗi sau khi response bắt đầu, dừng stream/đóng kết nối theo framework và ghi nhận kết quả thất bại; không giả vờ rằng file hoàn chỉnh.
- Không để file dở dang ở đường dẫn download công khai.
- Nếu giao thức hỗ trợ resume/chunk, dùng protocol có checksum, offset và trạng thái hoàn tất rõ ràng.

Với response JSON hoặc HTML nhỏ, tạo body trước khi gửi header nếu có thể. Với stream lớn không thể spool toàn bộ, thiết kế giao thức để client nhận biết completion và kiểm tra integrity, hoặc lưu kết quả ở object storage rồi cấp URL sau khi upload hoàn tất.

Không gửi stack trace, đường dẫn tạm hoặc nội dung file một phần trong error response. Trả mã lỗi và correlation ID; chi tiết kỹ thuật chỉ được ghi vào log được kiểm soát.

## 8. Dọn file khi upload, giải nén và chuyển đổi thất bại

Một pipeline upload thường có nhiều bước và nhiều loại file trung gian:

~~~mermaid
flowchart LR
  A[Upload] --> B[Quarantine staging]
  B --> C[Size and type checks]
  C --> D[Decode / scan / transform]
  D --> E{All checks pass?}
  E -- No --> F[Delete staging and partial output]
  E -- Yes --> G[Publish validated object]
  G --> H[Persist metadata]
~~~

Mỗi bước cần xác định tài nguyên nào đã được tạo và ai chịu trách nhiệm dọn:

- Upload bị ngắt giữa chừng: đóng stream và xóa file nhận dở.
- Định dạng không hợp lệ: xóa staging; không đưa file vào thư mục phục vụ.
- Antivirus/parser lỗi hoặc timeout: giữ trạng thái quarantine hoặc xóa theo chính sách; không đánh dấu file sạch.
- Giải nén lỗi: xóa thư mục giải nén của job; không để một phần cây thư mục xuất hiện trong output public.
- Chuyển đổi lỗi: xóa output .part, giữ input theo chính sách retention và trạng thái job.
- Ghi metadata thất bại sau publish: rollback output hoặc đánh dấu orphan để job reconcile xử lý; không để metadata báo thành công khi file không tồn tại.

Với archive, mỗi entry phải được kiểm tra path sau khi chuẩn hóa, giới hạn tổng kích thước sau giải nén, số entry, độ sâu và tỷ lệ nén. Không để entry tạo symlink hoặc ghi ra ngoài thư mục staging. Cleanup chỉ xóa thư mục staging do job sở hữu, không dùng path của entry archive để xác định thư mục cần xóa.

## 9. Symlink, race condition và quyền filesystem

Kiểm tra path rồi mới mở hoặc xóa có thể tạo khoảng trống TOCTOU (time-of-check to time-of-use). Nếu một tiến trình khác có thể thay đổi thư mục, file hoặc symlink trong khoảng đó, thao tác thực tế có thể tác động tới đích khác với đích đã kiểm tra.

Giảm rủi ro bằng cách:

- Đặt thư mục staging dưới parent directory do service sở hữu, không cho user hoặc process không tin cậy ghi vào.
- Tạo thư mục/job name ngẫu nhiên bằng API atomic của OS.
- Mở file với exclusive create và tùy chọn không follow symlink nếu runtime/platform hỗ trợ.
- Không đi theo symlink do input hoặc archive tạo ra.
- Dùng directory handle/relative operations trong môi trường cần chống race mạnh; không chỉ dựa vào realpath trước thao tác.
- Chạy worker bằng tài khoản riêng, quyền đọc/ghi tối thiểu và không có quyền xóa thư mục ngoài vùng công việc.
- Tránh cleanup dựa trên wildcard rộng hoặc đường dẫn được ghép từ dữ liệu bên ngoài.

Không chạy lệnh shell như rm -rf <user path> hoặc del /s <user path> để dọn file. Dùng filesystem API với đường dẫn nội bộ đã được ràng buộc; nếu buộc phải gọi công cụ ngoài, dùng argument array, executable cố định và kiểm soát đường dẫn độc lập.

## 10. Dọn orphan sau crash hoặc mất điện

finally không chạy nếu process bị kill đột ngột, máy mất điện hoặc container bị hủy ngay lập tức. Vì vậy, hệ thống cần cơ chế phát hiện và dọn file mồ côi (orphan) riêng.

Một job janitor an toàn nên:

1. Quét đúng thư mục staging được cấu hình, không quét toàn bộ /tmp hoặc thư mục dữ liệu dùng chung.
2. Đọc metadata job do server tạo: job ID, owner, thời điểm bắt đầu, heartbeat, trạng thái và lease.
3. Chỉ chọn job quá TTL và không còn lease/worker hoạt động.
4. Xác minh candidate vẫn nằm trong vùng staging và là tài nguyên thuộc ứng dụng.
5. Xóa đúng thư mục job, ghi audit event và cập nhật trạng thái cleanup.
6. Có giới hạn số lượng/byte mỗi vòng để tránh janitor tự gây quá tải.

Không chỉ dựa vào tuổi file: một tác vụ hợp lệ có thể chạy lâu. Dùng heartbeat hoặc lease có thời hạn để phân biệt job còn hoạt động với orphan. Nếu metadata không nhất quán, chuyển sang quarantine/điều tra thay vì xóa đệ quy một đường dẫn chưa xác minh.

Theo dõi số lượng file tạm, tổng dung lượng, tuổi file lớn nhất, cleanup failure và số job orphan. Đặt quota cho mỗi user/job và ngưỡng cảnh báo để lỗi lặp lại không làm đầy filesystem.

## 11. Xử lý lỗi và logging an toàn

Error handling phải giúp vận hành điều tra được nhưng không làm lộ dữ liệu hoặc cấu trúc filesystem.

Nên ghi log có cấu trúc:

- Job ID/correlation ID do server tạo.
- Loại tác vụ và bước thất bại.
- Mã lỗi hệ thống đã phân loại, ví dụ ENOSPC, EACCES, timeout hoặc invalid format.
- Trạng thái cleanup và số lượng bytes/file đã xóa.
- Thời gian xử lý và kết quả cuối.

Không ghi:

- Session cookie, access token hoặc bí mật trong nội dung file.
- Toàn bộ payload upload hoặc nội dung tài liệu nếu không cần.
- Absolute path, tên thư mục nội bộ hoặc thông tin mount nhạy cảm vào response client.
- Stack trace hoặc thông báo exception thô cho người dùng cuối.

Client nên nhận lỗi ổn định, ví dụ mã UPLOAD_PROCESSING_FAILED cùng correlation ID. Log nội bộ có quyền truy cập hạn chế có thể giữ stack trace cần thiết, nhưng phải kiểm soát retention và redaction. Không đưa tên file không tin cậy vào log mà không xử lý CR/LF và ký tự điều khiển, vì chúng có thể giả mạo dòng log.

Nếu cleanup thất bại, ghi nhận riêng và phát cảnh báo theo mức độ nhạy cảm của dữ liệu. Không xóa lỗi gốc khỏi kết quả chỉ vì thao tác dọn dẹp cũng thất bại.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Dùng tên file cố định cho mọi request | Request đồng thời có thể ghi đè hoặc đọc nhầm dữ liệu | Thư mục/job ID ngẫu nhiên, tạo độc quyền |
| Xóa file trong catch bằng tên từ request | Path traversal có thể xóa ngoài vùng tạm | Cleanup theo handle/path nội bộ do job sở hữu |
| Chỉ cleanup khi thành công | Exception, timeout hoặc cancellation để lại file dở | Dùng finally và job janitor |
| Bỏ qua lỗi cleanup | File nhạy cảm có thể còn lại mà không được phát hiện | Ghi log/metric và xử lý theo chính sách |
| Để output cuối được ghi trực tiếp từ đầu | Consumer có thể đọc file chưa hoàn chỉnh | Staging rồi atomic publish |
| Dùng rename giữa filesystem khác nhau | Có thể thất bại hoặc cần copy không atomic | Stage trên cùng filesystem với đích |
| Kiểm tra path bằng chuỗi prefix | Có thể nhầm ranh giới thư mục hoặc bỏ sót symlink | Resolve/relative containment và parent directory tin cậy |
| Xóa thư mục tạm dùng chung theo wildcard | Có thể xóa file của job khác hoặc người dùng khác | Mỗi job có thư mục riêng; janitor theo lease/TTL |
| Stream response rồi cố trả trang lỗi | Header/body đã gửi không thể thu hồi | Hoàn tất staging trước hoặc dùng protocol có trạng thái/integrity |
| Trả exception thô cho client | Lộ path, stack trace và dữ liệu nội bộ | Mã lỗi ổn định và correlation ID |

## 13. Kiểm thử cleanup và output integrity

Không chỉ test nhánh thành công. Cần cố ý làm hỏng từng bước để xác nhận file tạm được đóng và dọn, output cuối không bị công bố một phần và lỗi gốc được giữ lại.

Ma trận kiểm thử:

| Tình huống | Kết quả mong đợi |
|---|---|
| Tác vụ thành công | Output được xác minh và publish; staging được dọn |
| Upload bị ngắt giữa chừng | Stream đóng; file nhận dở bị xóa |
| Parser/decoder từ chối input | Không publish output; staging được dọn |
| Hết dung lượng khi ghi | Không đánh dấu thành công; file .part được xử lý và lỗi được phân loại |
| Timeout/cancellation | Tài nguyên được đóng; cleanup chạy; job không còn ở trạng thái hoàn tất |
| Process crash | Janitor phát hiện orphan theo lease/TTL và dọn đúng job |
| Hai request đồng thời | Không dùng chung file tạm hoặc trộn dữ liệu |
| Tên file chứa traversal/separator | Không ảnh hưởng đường dẫn cleanup |
| Symlink xuất hiện trong vùng staging | Không follow ra ngoài; thao tác bị từ chối hoặc cô lập |
| Đích output đã tồn tại | Không ghi đè ngoài chính sách |
| Rename/publish thất bại | Output không được công bố như hoàn tất; staging được dọn hoặc quarantine |
| Cleanup cũng phát sinh lỗi | Lỗi gốc được giữ; cleanup failure được log/alert |
| Proxy/HTTP stream lỗi sau khi bắt đầu | Không báo file hoàn chỉnh; client có thể nhận biết transfer thất bại |
| Log và error response | Không lộ session, nội dung file, absolute path hoặc stack trace |

Test nên kiểm tra filesystem sau mỗi trường hợp: file tạm có còn không, file cuối có tồn tại không, kích thước/checksum có đúng không và metadata job có khớp trạng thái thực tế không. Dùng thư mục sandbox riêng trong test; không chạy cleanup test trên thư mục dữ liệu thật.

## 14. Checklist review

- [ ] Mỗi job có thư mục staging riêng, tên do server tạo và quyền hạn chế.
- [ ] File tạm được tạo bằng API an toàn, exclusive create; không dùng tên dễ đoán.
- [ ] Temp/output không nằm trong web root hoặc vùng public trước khi xác minh.
- [ ] Tên file từ client chỉ là metadata; không dùng trực tiếp làm đường dẫn cleanup.
- [ ] Path được ràng buộc vào root tin cậy; symlink và TOCTOU được xem xét.
- [ ] File handle và stream luôn được đóng trước khi xóa hoặc publish.
- [ ] Cleanup chạy trên success, exception, timeout và cancellation.
- [ ] Cleanup failure không che lỗi gốc và được ghi nhận có kiểm soát.
- [ ] Output được stage, xác minh rồi mới atomic publish trên cùng filesystem khi phù hợp.
- [ ] Chính sách xử lý đích đã tồn tại và output nhiều file được thiết kế transaction/manifest.
- [ ] HTTP response không công bố file dở dang; stream failure có trạng thái rõ.
- [ ] Job janitor dùng TTL/lease, chỉ xóa orphan thuộc ứng dụng và có quota.
- [ ] Log/error response không làm lộ bí mật, nội dung file hoặc absolute path.
- [ ] Có test cho lỗi ghi, parse, timeout, crash, concurrency, symlink và cleanup failure.

## Kết luận

Dọn file tạm và output khi xử lý lỗi là một phần của vòng đời an toàn cho dữ liệu file. Hãy tạo vùng staging riêng với tên khó đoán và quyền tối thiểu, giữ đường dẫn cleanup dưới quyền kiểm soát của server, đóng tài nguyên và chạy cleanup trong finally. Chỉ công bố output sau khi ghi và xác minh hoàn tất; dùng atomic publish trên cùng filesystem khi phù hợp. Vì finally không xử lý được crash, cần janitor dựa trên TTL/lease để dọn orphan an toàn. Khi có lỗi, xóa output dở dang, giữ nguyên lỗi gốc, ghi log có cấu trúc và không để lộ path hoặc nội dung nhạy cảm cho client.
