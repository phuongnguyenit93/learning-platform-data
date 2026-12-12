# Giới hạn số file, số dòng và kích thước upload

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Kích thước và tài nguyên**. Nội dung hướng dẫn thiết kế giới hạn cho file upload và dữ liệu nhập theo lô: số file trong một request, số dòng hoặc bản ghi được xử lý, kích thước từng file và tổng kích thước upload. Các giới hạn này giúp ngăn cạn kiệt bộ nhớ, CPU, dung lượng lưu trữ, kết nối và thời gian xử lý; đồng thời giảm rủi ro khi parser, bộ giải nén hoặc dịch vụ xử lý nội dung phải tiếp nhận dữ liệu lớn hay cấu trúc bất thường.

Giới hạn cần được áp dụng từ lớp nhận request đến parser và nơi lưu trữ. Chỉ kiểm tra sau khi đã đọc toàn bộ nội dung vào bộ nhớ là quá muộn. Mỗi giới hạn cũng cần có đơn vị, phạm vi, hành vi khi vượt ngưỡng và thông báo lỗi rõ ràng.

## 1. Vì sao phải giới hạn tài nguyên đầu vào?

Một endpoint upload thường có thể nhận một file, nhiều file hoặc một gói dữ liệu cần parse. Dù từng file có vẻ nhỏ, tổng lượng dữ liệu trong một request hoặc nhiều request đồng thời vẫn có thể vượt quá năng lực hệ thống.

Các tình huống thường gặp:

- Người dùng gửi quá nhiều file trong một lần upload, làm tăng số file tạm, số lần quét mã độc, số bản ghi metadata và số tác vụ nền.
- Một file có kích thước lớn làm đầy bộ nhớ, vùng lưu tạm hoặc dung lượng lưu trữ.
- File văn bản có rất nhiều dòng hoặc một dòng cực dài khiến parser phải cấp phát bộ nhớ lớn, tạo object quá nhiều hoặc mất nhiều thời gian xử lý.
- File CSV chứa nhiều bản ghi, nhiều cột hoặc trường có kích thước bất thường.
- Archive có ít byte nén nhưng giải nén thành lượng dữ liệu rất lớn, có quá nhiều entry hoặc chứa archive lồng nhau.
- Nhiều người dùng gửi upload đồng thời, làm cạn connection pool, worker, CPU, I/O hoặc quota lưu trữ.
- Client khai báo kích thước nhỏ nhưng stream thực tế tiếp tục gửi thêm dữ liệu hoặc không kết thúc đúng hạn.

Đây là nhóm rủi ro resource exhaustion và denial of service (DoS). Mục tiêu không chỉ là giới hạn dung lượng file. Cần kiểm soát cả số lượng đối tượng, độ phức tạp của cấu trúc và lượng công việc phát sinh từ mỗi đối tượng.

Một nguyên tắc thiết kế quan trọng là **giới hạn theo nhiều chiều**. Ví dụ, một request có thể bị giới hạn đồng thời bởi số file, kích thước từng file, tổng byte của request, số dòng, độ dài mỗi dòng, thời gian xử lý và số upload đang chạy. Không có một con số duy nhất bảo vệ được mọi tài nguyên.

## 2. Xác định phạm vi và đơn vị của từng giới hạn

Trước khi đặt ngưỡng, cần làm rõ giới hạn đang áp dụng cho đối tượng nào. "Tối đa 10 MB" có thể có nghĩa là một file, tổng các file, toàn bộ multipart request hoặc dữ liệu sau giải nén. Nếu các lớp hiểu khác nhau, giới hạn có thể bị vượt qua hoặc từ chối nhầm.

| Giới hạn | Phạm vi cần xác định | Đơn vị thường dùng |
|---|---|---|
| Số file | Mỗi request, mỗi batch, mỗi người dùng trong ngày hoặc mỗi tác vụ. | file |
| Kích thước file | Mỗi file riêng lẻ, tính theo byte thực nhận. | byte, KiB, MiB |
| Tổng kích thước | Tổng payload file hoặc toàn bộ request body. | byte, KiB, MiB |
| Số dòng | Một file văn bản hoặc một tác vụ import. | dòng logic |
| Số bản ghi | Bản ghi được parser nhận diện, ví dụ CSV record. | record |
| Độ dài dòng/trường | Một dòng văn bản hoặc một field/record sau parse. | byte hoặc ký tự |
| Số entry archive | Một archive và toàn bộ cây archive được xử lý. | entry |
| Kích thước sau giải nén | Từng entry và tổng dữ liệu sau giải nén. | byte |
| Thời gian | Thời gian nhận, parse, quét và xử lý. | giây |
| Đồng thời | Upload hoặc tác vụ đang hoạt động theo principal, tenant hoặc toàn hệ thống. | request/job |

Cần phân biệt **byte** với **ký tự**. Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Giới hạn bộ nhớ và truyền tải thường cần đo bằng byte; giới hạn nội dung hiển thị có thể dùng số ký tự theo quy tắc nghiệp vụ. Nếu chỉ dùng số ký tự để giới hạn upload, dữ liệu nhiều byte vẫn có thể vượt ngân sách truyền tải.

Cũng cần phân biệt kích thước file với kích thước request. Multipart có boundary, header và field bổ sung. Vì vậy tổng request body thường lớn hơn tổng byte của các file. Hãy đặt ngưỡng request body đủ bao phủ overhead hợp lệ, đồng thời vẫn có ngưỡng riêng cho từng file và tổng payload file.

## 3. Giới hạn số file

Giới hạn số file trong một request giúp kiểm soát số lượng đối tượng parser, file tạm, tác vụ scan và bản ghi metadata phải xử lý. Giới hạn này cần được thực hiện ngay khi parser multipart phát hiện một file part mới.

Một chính sách upload nên xác định:

- Số file tối đa trong mỗi request hoặc batch.
- Số file tối đa theo người dùng/tenant trong một khoảng thời gian.
- Số upload đồng thời mà một principal được phép thực hiện.
- Số tác vụ xử lý nền được xếp hàng cho một principal và toàn hệ thống.
- Hành vi khi file thứ N+1 xuất hiện: từ chối toàn bộ request hay chỉ từ chối phần vượt ngưỡng.

Lựa chọn xử lý phụ thuộc vào tính nguyên tử của nghiệp vụ. Nếu batch cần được xử lý như một đơn vị, nên từ chối toàn bộ batch khi vượt số file và không để lại file đã lưu một phần. Nếu sản phẩm cho phép xử lý độc lập từng file, API phải trả kết quả rõ ràng cho từng phần và bảo đảm file bị từ chối không được đưa vào pipeline tiếp theo.

Không chờ parse xong toàn bộ multipart mới đếm số file. Khi phát hiện vượt ngưỡng, dừng nhận hoặc hủy phần còn lại theo cách framework hỗ trợ, đóng stream và xóa file tạm đã tạo. Giới hạn cả số field và kích thước field multipart vì request có thể chứa rất nhiều field văn bản dù số file thấp.

Ví dụ chính sách minh họa:

| Tham số | Giá trị giả định | Ý nghĩa |
|---|---:|---|
| `MAX_FILES_PER_REQUEST` | 5 | Không nhận quá 5 file trong một request. |
| `MAX_FILE_BYTES` | 10 MiB | Mỗi file không vượt quá 10 MiB. |
| `MAX_TOTAL_FILE_BYTES` | 25 MiB | Tổng byte của các file trong một request không vượt 25 MiB. |
| `MAX_FIELDS_PER_REQUEST` | 20 | Giới hạn số field multipart. |
| `MAX_FIELD_BYTES` | 16 KiB | Giới hạn kích thước mỗi field văn bản. |

Các con số chỉ là ví dụ để minh họa cách biểu diễn chính sách. Ngưỡng thực tế phải dựa trên loại file được hỗ trợ, nhu cầu nghiệp vụ, hạ tầng, thời gian xử lý và quota của dịch vụ lưu trữ.

## 4. Giới hạn kích thước từng file và tổng upload

Cần ít nhất hai lớp giới hạn byte:

1. **Giới hạn từng file:** một file không được vượt quá dung lượng tối đa của loại dữ liệu đó.
2. **Giới hạn tổng upload:** tổng byte của tất cả file trong request hoặc batch không được vượt ngân sách chung.

Ngoài ra, đặt giới hạn cho toàn bộ request body tại gateway/proxy và ứng dụng. Giới hạn request body bảo vệ cả overhead multipart và các field bổ sung; giới hạn tổng file payload giúp kiểm soát lượng nội dung thực tế được lưu hoặc scan.

### Đo byte thực nhận

Không tin riêng header Content-Length. Header có thể không tồn tại, không chính xác hoặc không phản ánh đầy đủ cách dữ liệu được truyền qua các lớp trung gian. Với request streaming hoặc chunked transfer, ứng dụng phải đếm byte khi đọc stream và dừng ngay khi vượt ngưỡng.

Không đọc toàn bộ file vào RAM chỉ để kiểm tra kích thước. Hãy dùng stream, ghi vào vùng tạm có giới hạn hoặc chuyển trực tiếp tới storage có cơ chế multipart/quota phù hợp. Trong khi nhận, duy trì bộ đếm cho từng file và tổng request.

Pseudocode minh họa:

~~~js
async function receiveFile(stream, limits, counters, destination) {
  let fileBytes = 0;

  for await (const chunk of stream) {
    const chunkBytes = chunk.byteLength;

    fileBytes += chunkBytes;
    counters.totalFileBytes += chunkBytes;

    if (fileBytes > limits.maxFileBytes) {
      throw new UploadLimitError("FILE_TOO_LARGE");
    }

    if (counters.totalFileBytes > limits.maxTotalFileBytes) {
      throw new UploadLimitError("TOTAL_UPLOAD_TOO_LARGE");
    }

    await destination.write(chunk);
  }

  return { fileBytes };
}
~~~

Ví dụ giả định dùng async iterator. Hệ thống thực tế cần bảo đảm khi lỗi xảy ra thì stream được đóng, file tạm được xóa hoặc chuyển vào trạng thái không thể truy cập, và bộ đếm không bị dùng chung giữa các request ngoài ý muốn. Việc ghi dữ liệu cũng phải xử lý backpressure để tốc độ đọc không vượt khả năng ghi của storage.

### Tính tổng byte an toàn

Dùng số nguyên đủ lớn cho bộ đếm byte và kiểm tra tràn số khi cộng. Nếu một hệ thống xử lý file rất lớn, cần dùng kiểu số nguyên phù hợp thay vì dựa vào kiểu số thực có giới hạn độ chính xác. Không chỉ kiểm tra từng chunk riêng lẻ; phải kiểm tra tổng tích lũy sau mỗi chunk.

Khi lưu vào object storage, cần cấu hình giới hạn multipart upload và kiểm tra kích thước object hoàn tất. Nếu dùng URL upload trực tiếp từ client tới storage, chính sách tại backend vẫn phải kiểm tra metadata, quota, quyền sở hữu object và trạng thái hoàn tất trước khi coi file là hợp lệ.

### Giới hạn theo principal và toàn hệ thống

Một người dùng có thể gửi nhiều request song song, mỗi request đều nằm dưới giới hạn. Vì vậy, cần quota tích lũy theo người dùng hoặc tenant, ví dụ dung lượng chờ xử lý, số file/ngày và số upload đồng thời. Ở cấp hệ thống, giới hạn tổng số worker, dung lượng staging và tốc độ ghi storage.

Quota phải được cập nhật theo cách an toàn khi có request đồng thời. Nếu hai request cùng đọc quota còn trống rồi cùng ghi thêm, tổng có thể vượt ngưỡng. Dùng cơ chế reservation/atomic counter hoặc transaction phù hợp, giải phóng quota khi upload thất bại và đối soát khi tác vụ bị gián đoạn.

## 5. Giới hạn số dòng, số bản ghi và độ dài dòng

File văn bản có thể nhỏ về byte nhưng tạo ra nhiều đối tượng khi parse. Ngược lại, một file có ít dòng nhưng một dòng rất dài có thể buộc parser cấp phát bộ nhớ lớn. Vì vậy cần tách ba giới hạn:

- **Số dòng tối đa:** giới hạn tổng số dòng logic được xử lý.
- **Độ dài dòng tối đa:** giới hạn byte hoặc ký tự của từng dòng.
- **Số bản ghi tối đa:** giới hạn số record mà parser của định dạng nhận diện.

### Đếm dòng văn bản

Nếu định dạng là văn bản thuần, có thể đếm dòng theo delimiter được hỗ trợ, nhưng cần định nghĩa cách xử lý LF, CRLF và CR. Một file có thể kết thúc bằng newline hoặc không; quy tắc tính dòng cuối cần nhất quán. Đừng để các lớp parser và validation đếm khác nhau.

Với stream, giữ bộ đếm dòng và bộ đệm cho phần dòng chưa hoàn chỉnh. Không tích lũy toàn bộ file chỉ để gọi split. Nếu một dòng vượt độ dài tối đa, dừng đọc và từ chối hoặc chuyển sang quy trình xử lý riêng có giới hạn.

Pseudocode minh họa cho văn bản có newline:

~~~js
async function countTextLines(chunks, maxLines, maxLineBytes) {
  let lineCount = 0;
  let currentLineBytes = 0;
  let previousWasCR = false;

  for await (const chunk of chunks) {
    for (const byte of chunk) {
      if (byte === 10) {
        if (!previousWasCR) lineCount += 1;
        currentLineBytes = 0;
        previousWasCR = false;
      } else if (byte === 13) {
        lineCount += 1;
        currentLineBytes = 0;
        previousWasCR = true;
      } else {
        currentLineBytes += 1;
        previousWasCR = false;
        if (currentLineBytes > maxLineBytes) {
          throw new Error("LINE_TOO_LONG");
        }
      }

      if (lineCount > maxLines) {
        throw new Error("TOO_MANY_LINES");
      }
    }
  }

  if (currentLineBytes > 0) lineCount += 1;
  if (lineCount > maxLines) throw new Error("TOO_MANY_LINES");

  return lineCount;
}
~~~

Đây là pseudocode minh họa nguyên tắc đếm trên stream. Một triển khai thực tế phải xử lý delimiter bị chia giữa các chunk, quy tắc newline của định dạng, byte encoding và trường hợp file rỗng hoặc kết thúc bằng newline theo cùng một đặc tả. Nếu cần Unicode decoding, dùng decoder streaming có hỗ trợ chuỗi code unit/code point bị chia giữa các chunk.

### CSV không đồng nghĩa một dòng là một bản ghi

CSV có thể chứa newline bên trong field được đặt trong dấu quote. Do đó, đếm ký tự newline không luôn bằng số record CSV. Hãy dùng CSV parser có hỗ trợ streaming và giới hạn số record, số cột, kích thước mỗi field và tổng kích thước record.

Một file CSV có thể có ít record nhưng một field rất dài; cũng có thể có hàng triệu record nhỏ. Cả hai trường hợp đều cần giới hạn riêng. Nếu nghiệp vụ xử lý dữ liệu theo batch, nên có giới hạn số record tối đa và cơ chế phân trang/chia batch được kiểm soát.

Tương tự, với JSON Lines, mỗi dòng thường là một JSON document riêng nhưng vẫn cần giới hạn độ dài từng dòng, số dòng, độ sâu JSON và kích thước object sau parse. Với JSON thông thường, không áp dụng khái niệm dòng như CSV; cần giới hạn kích thước body, độ sâu lồng nhau, số phần tử, số thuộc tính và kích thước string.

### Giới hạn theo đơn vị đúng

Không dùng số ký tự làm đại diện duy nhất cho byte. Nếu chính sách là tối đa 64 KiB mỗi dòng, hãy đếm byte theo encoding đã xác định. Nếu chính sách là tối đa 500 ký tự hiển thị, hãy đếm theo quy tắc Unicode phù hợp (code point hoặc grapheme cluster) và vẫn giữ giới hạn byte để bảo vệ bộ nhớ.

## 6. Giới hạn archive và dữ liệu sau giải nén

Archive cần giới hạn cả dữ liệu nén và dữ liệu sau giải nén. Một archive nhỏ có thể tạo ra lượng dữ liệu lớn hoặc quá nhiều entry. Nếu chỉ kiểm tra kích thước file nén, hệ thống vẫn có thể bị cạn dung lượng hoặc CPU trong lúc giải nén.

Các giới hạn nên có:

- Kích thước archive nén tối đa.
- Tổng kích thước dữ liệu sau giải nén tối đa.
- Kích thước tối đa cho từng entry.
- Số entry tối đa.
- Độ sâu thư mục hoặc độ sâu archive lồng nhau.
- Tỷ lệ nén tối đa, nếu phù hợp với định dạng và parser.
- Thời gian CPU/wall-clock tối đa cho giải nén và parse.

Đếm tổng byte sau giải nén khi đọc từng entry; không dựa vào metadata khai báo trong archive vì metadata có thể sai hoặc bị làm giả. Khi đạt giới hạn, dừng giải nén, đóng tài nguyên và xóa dữ liệu tạm. Kiểm tra đường dẫn entry để tránh ghi ra ngoài thư mục đích; tên entry và cấu trúc thư mục cũng là dữ liệu không tin cậy.

Nếu nghiệp vụ không cần archive lồng nhau, từ chối entry có nội dung là archive khác hoặc không tiếp tục giải nén đệ quy. Nếu cho phép, phải đặt giới hạn độ sâu và ngân sách tổng cộng xuyên suốt toàn bộ cây archive. Không reset quota ở mỗi lớp giải nén.

## 7. Áp dụng giới hạn xuyên suốt các lớp nhận dữ liệu

Một hệ thống web thường có nhiều lớp cùng nhận hoặc chuyển tiếp upload:

~~~text
Client
  |
  v
Reverse proxy / API gateway
  |  - request body limit
  |  - timeout / connection limit
  v
Application server
  |  - multipart file/field count
  |  - per-file and total byte counters
  |  - principal quota / concurrency
  v
Parser / scanner / archive processor
  |  - line / record / field / entry limits
  |  - decompressed size / CPU / time
  v
Temporary storage / object storage
     - storage quota / retention / cleanup
~~~

Các lớp cần có giới hạn phù hợp với vai trò của mình:

- **Reverse proxy/API gateway:** giới hạn request body, thời gian nhận, tốc độ truyền và số kết nối đồng thời.
- **Application server:** giới hạn số file/field, kích thước từng file và tổng payload; xác thực principal và quota.
- **Parser:** giới hạn dòng, record, field, độ sâu, số phần tử và kích thước sau parse.
- **Scanner/processor:** giới hạn thời gian, CPU, bộ nhớ, số tác vụ đồng thời và kích thước dữ liệu sau giải nén.
- **Storage:** quota theo tenant/toàn hệ thống, giới hạn file tạm, thời gian lưu và dọn dữ liệu mồ côi.

Ngưỡng giữa các lớp cần nhất quán. Nếu proxy cho phép body lớn hơn ứng dụng rất nhiều, request có thể chiếm tài nguyên ở proxy trước khi bị ứng dụng từ chối. Nếu proxy giới hạn thấp hơn chính sách sản phẩm, file hợp lệ có thể bị từ chối trước khi tới ứng dụng. Hãy tính cả overhead giao thức và thông báo giới hạn phù hợp với lớp thực sự từ chối.

Không coi WAF là nơi duy nhất thực thi giới hạn. WAF có thể giúp phát hiện mẫu bất thường nhưng ứng dụng và parser vẫn phải có giới hạn cứng theo tài nguyên mà chúng sử dụng.

## 8. Giới hạn thời gian, tốc độ và xử lý đồng thời

Giới hạn kích thước không ngăn được mọi dạng cạn kiệt tài nguyên. Một client có thể gửi dữ liệu rất chậm, mở nhiều kết nối hoặc tạo nhiều tác vụ xử lý tốn CPU. Cần bổ sung:

- **Timeout nhận request:** thời gian tối đa để nhận header và body.
- **Minimum data rate hoặc idle timeout:** tránh giữ kết nối vô thời hạn bằng cách gửi dữ liệu nhỏ giọt, nếu nền tảng hỗ trợ.
- **Rate limit:** số request/upload theo principal, tenant, route hoặc địa chỉ nguồn trong một cửa sổ thời gian.
- **Concurrency limit:** số upload và tác vụ scan/parse đang hoạt động cùng lúc.
- **Queue limit:** số tác vụ chờ xử lý và thời gian tối đa một tác vụ nằm trong hàng đợi.
- **CPU/memory budget:** giới hạn tài nguyên cho parser, converter và scanner; cân nhắc chạy tác vụ rủi ro trong worker hoặc sandbox có giới hạn.
- **Retry policy:** giới hạn số lần thử lại và dùng backoff để tránh tạo tải lặp.

Rate limit và quota cần phân biệt. Rate limit giới hạn tốc độ trong khoảng thời gian; quota giới hạn tổng mức sử dụng trong một chu kỳ hoặc trong trạng thái đang lưu trữ. Một người dùng có thể gửi chậm nhưng tích lũy nhiều file, hoặc gửi nhanh nhưng tổng dung lượng thấp. Hai loại giới hạn bảo vệ các tài nguyên khác nhau.

## 9. Xử lý khi vượt giới hạn

Chính sách phải xác định rõ thời điểm và cách từ chối. Một upload vượt ngưỡng không được tiếp tục qua pipeline chỉ vì một phần file đã được nhận.

Khi vượt giới hạn:

1. Dừng nhận hoặc dừng parse dữ liệu ngay khi phát hiện điều kiện vượt ngưỡng.
2. Đóng stream, hủy tác vụ hoặc giải phóng handle theo API của framework.
3. Xóa file tạm hoặc chuyển nó sang trạng thái quarantine không thể truy cập; không để lại object dở dang được coi là file hợp lệ.
4. Giải phóng reservation/quota và cập nhật trạng thái batch.
5. Trả lỗi có cấu trúc và mã phù hợp, ví dụ HTTP 413 cho nội dung request quá lớn, 429 cho rate limit hoặc lỗi nghiệp vụ riêng cho số file/record vượt ngưỡng.
6. Ghi sự kiện vận hành có giới hạn, không log toàn bộ payload hoặc dữ liệu nhạy cảm.

Nếu upload gồm nhiều file và một file vượt ngưỡng, hãy làm rõ API xử lý theo nguyên tử hay từng phần. Với xử lý nguyên tử, rollback hoặc xóa các file đã nhận trước đó. Với xử lý từng phần, response phải cho biết file nào thành công, file nào bị từ chối và trạng thái nào cần retry. Không để trạng thái mơ hồ khiến client gửi lại toàn bộ batch và tạo dữ liệu trùng lặp.

Thông báo lỗi cho client nên cho biết loại giới hạn và ngưỡng được phép nếu điều đó không làm lộ chính sách nhạy cảm. Log nội bộ có thể ghi mã giới hạn, số byte/record đã quan sát, principal đã được giảm định danh và request ID.

## 10. Ví dụ chính sách và luồng xử lý

Giả sử một ứng dụng cho phép người dùng tải lên tối đa 5 file CSV trong một batch. Mỗi file tối đa 8 MiB, tổng file payload tối đa 20 MiB, mỗi file tối đa 100.000 record, mỗi field tối đa 16 KiB và mỗi batch tối đa 250.000 record.

Đây là các ngưỡng giả định. Chính sách thực tế cần được hiệu chỉnh bằng kích thước dữ liệu hợp lệ, dung lượng worker, độ trễ và yêu cầu nghiệp vụ.

| Giai đoạn | Giới hạn kiểm tra | Hành động khi vượt |
|---|---|---|
| Gateway nhận request | Request body tối đa 22 MiB, timeout nhận body. | Trả 413 hoặc đóng request theo chính sách gateway. |
| Multipart parser | Tối đa 5 file, 10 field, 16 KiB mỗi field. | Dừng parse và từ chối request. |
| Stream từng file | 8 MiB/file và 20 MiB tổng payload. | Hủy stream, xóa file tạm và từ chối batch. |
| CSV parser | 100.000 record/file, 250.000 record/batch, 16 KiB/field. | Dừng parser, đánh dấu batch không hợp lệ. |
| Worker xử lý | Timeout, CPU/memory và concurrency limit. | Hủy job hoặc đưa vào trạng thái lỗi có thể điều tra. |
| Storage | Quota tenant và thời gian lưu file tạm. | Từ chối reservation hoặc dọn file hết hạn. |

Luồng xử lý có thể biểu diễn như sau:

~~~text
Nhận request
    |
    v
Kiểm tra body limit và timeout
    |
    v
Đếm file/field khi parse multipart
    |
    v
Kiểm tra byte từng file và tổng byte khi stream
    |
    v
Lưu tạm trong vùng cách ly
    |
    v
Parse CSV theo stream
    |
    +--> Vượt record/field/line limit? -- Có --> Dừng, xóa/quarantine, báo lỗi
    |
    v
Quét và xử lý trong worker có quota
    |
    v
Xác nhận quyền, lưu kết quả và cập nhật trạng thái
~~~

Điểm quan trọng là mỗi bước có thể từ chối sớm trước khi tài nguyên đắt tiền được sử dụng. Ví dụ, không nên chạy OCR hoặc chuyển đổi file trước khi đã xác minh kích thước, loại dữ liệu và quota.

## 11. Kiểm thử giới hạn và trường hợp biên

Kiểm thử cần bao phủ giá trị ngay dưới ngưỡng, đúng ngưỡng và vượt ngưỡng. Kiểm tra cả đơn vị byte, số file, số record và trạng thái cleanup sau khi từ chối.

Các trường hợp nên có:

- Không có file, đúng số file tối đa và nhiều hơn một file so với giới hạn.
- Một file có kích thước bằng giới hạn và file lớn hơn một byte.
- Tổng nhiều file đúng giới hạn và vượt tổng giới hạn dù từng file riêng lẻ đều hợp lệ.
- Request không có Content-Length, truyền theo stream hoặc header không khớp với byte thực nhận.
- Multipart có nhiều field, field rất dài hoặc file part xuất hiện sau khi đã đạt số file tối đa.
- File văn bản rỗng, không có newline cuối, có newline cuối, dùng LF/CRLF và có dòng vượt giới hạn.
- CSV có newline trong quoted field, nhiều cột, field rất dài và record vượt ngưỡng.
- Unicode nhiều byte, ký tự bị chia giữa chunk và encoding không hợp lệ.
- Archive có nhiều entry, entry lớn, tổng dữ liệu giải nén vượt ngưỡng hoặc archive lồng nhau.
- Nhiều request song song cùng tiêu thụ quota còn lại.
- Upload bị ngắt giữa chừng, scanner timeout, worker bị hủy hoặc storage tạm thời không khả dụng.

Sau mỗi trường hợp từ chối, xác minh stream/handle đã đóng, file tạm đã được dọn, quota đã được hoàn lại và không có job nào tiếp tục xử lý file không hoàn chỉnh. Kiểm tra số liệu log và metric không chứa payload nhạy cảm.

## 12. Checklist triển khai

- [ ] Đã xác định giới hạn số file trên mỗi request/batch và theo principal/tenant.
- [ ] Đã đặt giới hạn kích thước từng file, tổng file payload và toàn bộ request body.
- [ ] Đã đo byte thực nhận từ stream, không tin riêng header Content-Length.
- [ ] Đã giới hạn số field và kích thước field multipart.
- [ ] Đã định nghĩa rõ cách đếm dòng, record, field và độ dài tối đa theo từng định dạng.
- [ ] CSV được parse bằng parser phù hợp; newline trong quoted field không bị đếm nhầm thành record.
- [ ] Archive có giới hạn số entry, kích thước sau giải nén, kích thước mỗi entry, độ sâu và thời gian.
- [ ] Có timeout nhận dữ liệu, rate limit, concurrency limit, queue limit và quota storage.
- [ ] Giới hạn được thực thi ở gateway, ứng dụng, parser, worker và storage theo đúng trách nhiệm.
- [ ] Khi vượt ngưỡng, stream dừng, file tạm được dọn và quota được giải phóng.
- [ ] API có hành vi rõ ràng cho batch nguyên tử hoặc xử lý từng file độc lập.
- [ ] Có kiểm thử dưới ngưỡng, tại ngưỡng, vượt ngưỡng, request đồng thời và cleanup khi lỗi.
- [ ] Log/metric ghi nhận lý do từ chối mà không chứa nội dung nhạy cảm.

## 13. Kết luận

Giới hạn số file, số dòng và kích thước upload là một phần của kiểm soát tài nguyên đầu vào. Hãy xác định phạm vi và đơn vị của từng ngưỡng; đo byte thực nhận bằng streaming; giới hạn cả từng file, tổng request, số file, số dòng/record, độ dài field và dữ liệu sau giải nén. Kết hợp các giới hạn đó với timeout, rate limit, concurrency, quota và cleanup để bảo vệ gateway, parser, worker và storage. Mọi ngưỡng cần có hành vi từ chối rõ ràng, được kiểm thử ở ranh giới và được theo dõi trong vận hành.
