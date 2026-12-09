# Kiểm tra định kỳ dữ liệu ít được đọc

Một tệp có thể nằm yên nhiều tháng mà không có lỗi nào xuất hiện trong log ứng dụng. Điều đó không chứng minh byte bên trong vẫn nguyên vẹn. Dữ liệu ít được truy cập có thể tích lũy lỗi âm thầm như bit rot, sector đọc lỗi, lỗi bộ nhớ hoặc thiết bị trong lúc ghi, hỏng metadata, hoặc bản sao backup đã bị lỗi từ trước. Vì không có request đọc thường xuyên, các lỗi này có thể chỉ được phát hiện khi người dùng cần dữ liệu.

**Kiểm tra định kỳ (scrubbing)** là quy trình chủ động đọc lại dữ liệu đã lưu, kiểm tra checksum/hash và cấu trúc, rồi đối chiếu với nguồn thông tin toàn vẹn đáng tin cậy. Mục tiêu là phát hiện hư hỏng trước khi dữ liệu trở nên không thể phục hồi, đồng thời xác định bản sao tốt để sửa chữa khi có thể.

Scrubbing không chỉ là chạy một lệnh hash cho toàn bộ thư mục. Một quy trình tốt phải biết dữ liệu nào cần kiểm tra, kiểm tra ở ranh giới nào, cách tránh tranh chấp với writer, cách lưu kết quả, cách xử lý mismatch và cách giới hạn I/O để không làm ảnh hưởng hoạt động bình thường.

## Vì sao dữ liệu ít được đọc vẫn cần kiểm tra?

Khi ứng dụng ghi một tệp thành công, dữ liệu có thể được lưu trong cache của hệ điều hành, thiết bị lưu trữ hoặc nhiều lớp trung gian. Lỗi có thể xuất hiện sau đó, khi byte được đọc lại. Các nguyên nhân thường gặp:

- **Bit rot hoặc lỗi media:** một số bit thay đổi hoặc không còn đọc được sau thời gian dài.
- **Sector hoặc block lỗi:** thiết bị không thể đọc một vùng dữ liệu.
- **Lỗi đường truyền:** dữ liệu bị thay đổi giữa host, controller và thiết bị.
- **Lỗi firmware hoặc driver:** thiết bị báo hoàn tất nhưng nội dung thực tế không đúng.
- **Lỗi phần mềm:** bug ghi sai offset, cắt cụt tệp, serialize sai hoặc ghi nhầm generation.
- **Lỗi metadata:** kích thước, offset, manifest hoặc index không còn khớp với nội dung.
- **Backup bị hỏng:** bản sao được tạo từ dữ liệu đã lỗi hoặc tự hỏng trong thời gian lưu giữ.

Đọc dữ liệu thường xuyên có thể giúp phát hiện lỗi sớm hơn, nhưng không bảo đảm mọi byte đều được đọc. Một tệp lưu trữ lạnh, ảnh cũ, archive, log segment đã đóng hoặc backup có thể không được truy cập trong thời gian dài.

Scrubbing tạo ra một lịch đọc có kiểm soát để mọi vùng dữ liệu quan trọng đều được xác minh trong một khoảng thời gian mục tiêu.

## Scrubbing kiểm tra điều gì?

Một lần kiểm tra có thể gồm nhiều lớp. Không nên coi checksum là phép kiểm tra duy nhất.

| Lớp kiểm tra | Nội dung | Ví dụ lỗi phát hiện |
|---|---|---|
| File metadata | Tệp tồn tại, kích thước, loại file, generation | Tệp bị thiếu hoặc bị cắt cụt |
| Whole-file digest | Hash toàn bộ byte của tệp | Nội dung khác với digest đã lưu |
| Record/frame checksum | CRC hoặc checksum từng record | Một frame bị thay đổi |
| Structural validation | Magic, version, length, offset, ranh giới record | Length không hợp lệ, frame bị cắt |
| Semantic validation | ID, sequence, version, state transition | Duplicate ID, sequence giảm |
| Cross-file invariant | Quan hệ giữa log, index, manifest, snapshot | Index trỏ sai record, checkpoint vượt log |
| Replica comparison | Đối chiếu các bản sao độc lập | Một replica khác nội dung |

Ví dụ, digest toàn tệp có thể phát hiện file khác với bản đã ghi nhận, nhưng không giải thích byte nào bị lỗi. CRC từng record giúp khoanh vùng frame hỏng. Structural validation xác định file có thể parse được hay không. Cross-file validation phát hiện trường hợp từng tệp đều hợp lệ riêng lẻ nhưng không thuộc cùng một generation.

## Checksum, hash và MAC

Chọn thuật toán theo mục tiêu:

| Cơ chế | Mục tiêu | Đặc điểm |
|---|---|---|
| CRC32C | Phát hiện lỗi byte ngẫu nhiên | Nhanh, phù hợp record/block; không chống sửa đổi có chủ đích |
| SHA-256 | Xác minh nội dung theo digest | Khó tạo va chạm có chủ đích; phù hợp manifest và file digest |
| HMAC-SHA-256 | Xác thực dữ liệu bằng secret key | Phát hiện thay đổi khi attacker không có khóa |
| Digital signature | Xác minh nguồn và tính toàn vẹn bằng public key | Phù hợp manifest được phân phối hoặc backup qua ranh giới tin cậy |

CRC32C thường phù hợp để kiểm tra từng frame trong log vì nhanh và phát hiện lỗi ngẫu nhiên. SHA-256 có thể dùng cho digest toàn file hoặc manifest. Nếu cần chống kẻ tấn công sửa cả dữ liệu lẫn checksum, checksum/hash không có khóa là chưa đủ; cần HMAC hoặc chữ ký số.

Checksum chỉ phát hiện khác biệt so với giá trị kỳ vọng. Nó không tự sửa dữ liệu và cũng không chứng minh giá trị kỳ vọng là đúng. Nếu cả file và file checksum cùng bị thay đổi, phép so sánh có thể vẫn thành công. Vì vậy, metadata toàn vẹn cần được bảo vệ bằng quyền truy cập, bản sao độc lập, chữ ký hoặc một trust root phù hợp.

### Lưu digest ở đâu?

Digest có thể nằm trong:

- Header của record hoặc block.
- Manifest của generation.
- Catalog toàn vẹn riêng.
- Metadata backup hoặc inventory được ký.
- Merkle tree root được lưu ở một vị trí tin cậy.

Không đặt checksum duy nhất ngay cạnh payload trong cùng một file nếu lỗi hoặc thao tác ghi nhầm có thể làm thay đổi cả hai mà không bị phát hiện. Với file format có record checksum, vẫn nên có manifest/checkpoint độc lập để xác minh danh tính và generation.

## Ranh giới kiểm tra: toàn tệp, record hay block

### Digest toàn tệp

Đọc tuần tự toàn bộ file và tính SHA-256. Cách này đơn giản, phù hợp file vừa phải và archive bất biến. Nó phát hiện bất kỳ thay đổi byte nào, nhưng nếu mismatch chỉ cho biết toàn file không khớp; cần thêm công cụ để khoanh vùng.

### Checksum từng record

Mỗi record có length, metadata và checksum riêng. Scrubber parse lần lượt, xác minh từng record và ghi nhận offset bị lỗi. Cách này phù hợp append-only log hoặc file chứa nhiều bản ghi độc lập.

### Checksum theo block/chunk

Chia file thành block có kích thước cố định hoặc theo chunk index. Mỗi block có digest riêng, giúp kiểm tra lại một vùng, tải lại block từ replica và giới hạn bộ nhớ. Kích thước block là một đánh đổi: block nhỏ tăng metadata và số lần I/O; block lớn giảm metadata nhưng làm vùng phải đọc lại/sửa chữa lớn hơn.

### Merkle tree

Với tập dữ liệu lớn hoặc phân tán, Merkle tree kết hợp digest của các block thành các tầng hash. Root digest đại diện toàn bộ tập dữ liệu. Khi một nhánh mismatch, có thể đi xuống nhánh đó để khoanh vùng block hỏng mà không cần so sánh lại mọi block với mọi replica.

~~~text
                    Root H
                   /      \
               H(0..3)   H(4..7)
               /   \      /   \
             H01   H23  H45   H67
             / \   / \  / \   / \
            B0 B1 B2 B3 B4 B5 B6 B7
~~~

Merkle tree giúp xác định nhánh sai và xác minh block từ nguồn khác, nhưng root hash vẫn phải được lưu hoặc xác thực bằng một nguồn tin cậy.

## Lập catalog toàn vẹn

Scrubber cần biết những file nào thuộc kho, file nào cần kiểm tra và digest kỳ vọng là gì. Một catalog có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| storeId | Định danh kho |
| generationId | Generation chứa file |
| relativePath | Đường dẫn tương đối dưới storage root |
| fileSize | Kích thước kỳ vọng |
| digestAlgorithm | Thuật toán digest |
| digest | Digest kỳ vọng |
| recordCount | Số record nếu có |
| lastSequence | Sequence cuối nếu file là log |
| createdAt | Thời điểm tạo để chẩn đoán |
| lastVerifiedAt | Lần scrub thành công gần nhất |
| lastVerifiedDigest | Digest thực tế lần gần nhất |
| verificationStatus | VERIFIED, MISMATCH, UNREADABLE hoặc PENDING |

Catalog phải gắn với generation và danh tính store. Không tái sử dụng digest của file cũ cho file mới chỉ vì chúng có cùng tên. Một tệp được thay bằng generation mới cần catalog entry mới.

Nếu catalog cũng được lưu bằng file, nó cần checksum, version, backup và quy trình cập nhật an toàn. Đừng để một catalog không đáng tin cậy quyết định file nào được xem là tốt. Có thể lưu root digest của catalog trong manifest được ký hoặc trong metadata được bảo vệ độc lập.

## Chọn dữ liệu nào cần scrub trước?

Không phải mọi tệp đều có mức rủi ro và chi phí như nhau. Có thể ưu tiên dựa trên:

- Thời gian từ lần xác minh thành công gần nhất.
- Thời gian kể từ lần đọc gần nhất.
- Mức độ quan trọng của dữ liệu.
- Kích thước và tốc độ đọc.
- Số bản sao độc lập còn sẵn sàng.
- Lịch sử lỗi của thiết bị, thư mục hoặc generation.
- Tuổi của media và thời gian lưu trữ.
- Yêu cầu retention, backup và khôi phục.

Một chính sách thực tế có thể xếp ưu tiên cao cho dữ liệu quan trọng chưa được đọc lâu, backup gần đến hạn kiểm tra, hoặc generation chỉ còn ít bản sao. File vừa được đọc và xác minh đầy đủ có thể được hoãn đến vòng sau, tùy chính sách.

### Tuổi dữ liệu và lần đọc cuối

Dữ liệu ít được đọc thường có nguy cơ lỗi âm thầm không được phát hiện. Catalog có thể lưu lastReadAt và lastVerifiedAt, nhưng cần hiểu hai giá trị khác nhau:

- lastReadAt chỉ cho biết ứng dụng có đọc file; nó không chứng minh mọi byte được đọc hoặc checksum đã được kiểm tra.
- lastVerifiedAt chỉ cập nhật sau khi toàn bộ phạm vi kiểm tra đã hoàn tất và digest khớp.

Nếu một truy vấn chỉ đọc header hoặc vài record, không được cập nhật lastVerifiedAt của toàn file.

### Full sweep và sampling

- **Full sweep:** đọc mọi byte hoặc mọi record trong phạm vi. Đây là cách xác minh đầy đủ.
- **Sampling:** chọn một số block/record để đọc. Cách này giảm I/O và có thể phát hiện lỗi phổ biến, nhưng không chứng minh phần chưa đọc còn nguyên vẹn.
- **Read-on-access:** xác minh khi file/record được truy cập. Cách này tận dụng request thực, nhưng dữ liệu lạnh có thể không bao giờ được kiểm tra.

Sampling nên được dùng để bổ sung hoặc ưu tiên trước full sweep, không nên báo toàn file VERIFIED nếu chỉ đọc một mẫu. Trạng thái cần phân biệt SAMPLED_OK và FULLY_VERIFIED.

## Lập lịch scrub có giới hạn tài nguyên

Scrubbing có thể tạo lượng đọc lớn. Nếu chạy đồng thời với workload chính, nó có thể làm tăng latency, gây cạnh tranh I/O, làm thiết bị quá nóng hoặc kéo dài thời gian xử lý request.

Một scheduler tốt cần:

1. Chia dữ liệu thành file, segment hoặc block có thể quản lý.
2. Chọn phạm vi đến hạn theo tuổi, rủi ro và lần xác minh cuối.
3. Đặt giới hạn bytes/giây, số worker và số file đang mở.
4. Chạy ở mức ưu tiên thấp hoặc cửa sổ tải thấp.
5. Dừng/giảm tốc khi latency hoặc I/O chính vượt ngưỡng.
6. Tránh chạy hai scrub job trên cùng generation cùng lúc.
7. Lưu checkpoint tiến độ để restart không phải bắt đầu lại toàn bộ.
8. Thêm jitter để nhiều node không cùng đọc toàn bộ backup một lúc.

Ví dụ, một worker có thể giới hạn 20 MiB/s và tối đa hai file đang kiểm tra. Các con số chỉ minh họa; phải đo trên thiết bị và workload thực tế.

### Tránh starvation

Nếu scrubber luôn ưu tiên file mới được ghi hoặc file nhỏ, file archive lớn có thể bị hoãn vô hạn. Dùng tuổi từ lần verify cuối, deadline tối đa hoặc weighted fair queue để bảo đảm mọi vùng dữ liệu đều được kiểm tra trong chu kỳ mục tiêu.

Một lịch có thể kết hợp:

- Ưu tiên theo rủi ro để xử lý sớm dữ liệu quan trọng.
- Aging để tăng ưu tiên khi file chờ lâu.
- Quota theo dung lượng để file lớn vẫn được tiến triển.
- Deadline để cảnh báo nếu một generation chưa được scrub trong thời gian cam kết.

## Scrub file bất biến và file đang được cập nhật

Kiểm tra một file trong lúc writer sửa nó có thể tạo kết quả sai. Scrubber có thể đọc nửa đầu trước khi update và nửa sau sau khi update; digest không khớp với cả phiên bản cũ lẫn mới.

Các chiến lược:

### Scrub generation bất biến

Nếu dữ liệu được ghi vào generation mới rồi publish bằng manifest, các generation đã publish không bị sửa. Scrubber pin generation và đọc nó trong khi writer tạo generation tiếp theo. Đây là cách đơn giản nhất để có view ổn định.

### Dùng khóa đọc theo protocol

Với file mutable, scrubber có thể lấy shared lock nếu writer và scrubber đều tuân thủ cùng lock protocol. Shared FileLock là advisory; nó không chặn một process không dùng lock. Một số FileStore có thể không hỗ trợ shared lock.

### Dùng version/checkpoint trước và sau

Scrubber đọc generation/version trước khi scan và đọc lại sau khi scan. Nếu version thay đổi, bỏ kết quả và thử lại trên phiên bản ổn định. Chỉ so sánh mtime/size là chưa đủ vì file có thể bị thay đổi cùng kích thước hoặc timestamp có độ phân giải thấp.

Không cập nhật catalog thành VERIFIED khi file có thể đã thay đổi trong lúc scan. Nếu không thể có snapshot/lock/version ổn định, ghi kết quả INCONCLUSIVE và lên lịch lại.

## Ví dụ Java: xác minh SHA-256 của một file bất biến

Ví dụ dưới đây đọc file theo luồng với buffer cố định, không nạp toàn bộ file vào RAM. Nó so sánh kích thước và digest thực tế với giá trị kỳ vọng lấy từ manifest/catalog đã được xác minh.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

record FileVerification(
    boolean sizeMatches,
    boolean digestMatches,
    long bytesRead,
    byte[] actualDigest
) {
    boolean verified() {
        return sizeMatches && digestMatches;
    }
}

final class FileScrubber {
    private static final int BUFFER_SIZE = 64 * 1024;

    private FileScrubber() {}

    static FileVerification verifySha256(
            Path immutableFile,
            long expectedSize,
            byte[] expectedDigest)
            throws IOException, NoSuchAlgorithmException {

        if (expectedSize < 0 || expectedDigest == null
                || expectedDigest.length != 32) {
            throw new IllegalArgumentException(
                "Expected size/digest không hợp lệ");
        }

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long bytesRead = 0;
        byte[] buffer = new byte[BUFFER_SIZE];

        try (InputStream raw = Files.newInputStream(immutableFile);
             DigestInputStream in = new DigestInputStream(raw, digest)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                bytesRead = Math.addExact(bytesRead, count);
            }
        } catch (ArithmeticException overflow) {
            throw new IOException("Kích thước file vượt giới hạn long", overflow);
        }

        byte[] actualDigest = digest.digest();
        boolean sizeMatches = bytesRead == expectedSize;
        boolean digestMatches =
            MessageDigest.isEqual(actualDigest, expectedDigest);

        return new FileVerification(
            sizeMatches, digestMatches, bytesRead, actualDigest);
    }
}
~~~

Ví dụ yêu cầu file bất biến trong suốt quá trình đọc. Nếu file có thể bị thay đổi đồng thời, hãy pin generation hoặc dùng lock/version protocol trước khi gọi hàm. Digest kỳ vọng phải đến từ manifest/catalog đã được xác thực; không được tính digest mới từ chính file đang nghi ngờ rồi ghi đè digest kỳ vọng.

MessageDigest.isEqual dùng để so sánh digest byte array. Kết quả verified() chỉ xác nhận kích thước và SHA-256 khớp với giá trị kỳ vọng; nó chưa xác minh schema, frame, record count hoặc invariant nghiệp vụ.

## Ví dụ Java: kiểm tra record bằng CRC32C

Với file log có frame, mỗi frame có thể chứa payload và CRC32C. Reader phải kiểm tra length trước khi cấp phát, đọc đủ byte, tính CRC trên đúng vùng được đặc tả và so sánh với CRC lưu trong frame.

Pseudocode:

~~~text
offset = 0
while offset < fileSize:
    read fixed header
    validate magic, version and bounded payloadLength
    read exactly payloadLength bytes
    read stored CRC32C

    crc = CRC32C(header fields + payload)
    if crc != stored CRC32C:
        report CORRUPT_RECORD(offset)
        stop this segment

    validate record sequence and schema
    offset += completeFrameLength
~~~

CRC cần bao phủ cùng một tập byte khi ghi và đọc. Không đưa chính trường CRC vào vùng tính CRC. Nếu record cuối bị cắt cụt, phân loại TRUNCATED_TAIL; nếu lỗi xuất hiện giữa file, phân loại CORRUPT_MIDDLE. Hai tình huống có chính sách recovery khác nhau.

## Kiểm tra catalog và manifest

Scrubber phải xác minh metadata trước khi tin digest:

- Manifest có đúng store ID và generation ID không?
- Format version có được hỗ trợ không?
- Danh sách file có trùng hoặc path thoát khỏi storage root không?
- Kích thước và thuật toán digest có hợp lệ không?
- Manifest checksum/HMAC/signature có đúng không?
- Checkpoint có nằm trong log generation được chỉ định không?
- File entry có thuộc đúng generation hay là symlink ngoài root?

Nếu manifest hỏng, không được tự tạo digest mới từ file hiện có rồi đánh dấu toàn bộ store VERIFIED. Điều đó chỉ ghi nhận trạng thái hiện tại, không chứng minh trạng thái hiện tại là trạng thái đã commit.

Với path do catalog cung cấp, chuẩn hóa đường dẫn và kiểm tra nó nằm trong storage root. Nếu chính sách không cho phép symlink, đọc attributes với NOFOLLOW_LINKS và từ chối symbolic link. Quy trình phải tránh time-of-check/time-of-use race nếu attacker có thể thay path giữa lúc kiểm tra và mở file.

## Cross-file integrity

Các tệp có thể có checksum đúng riêng lẻ nhưng vẫn không thuộc cùng một trạng thái. Ví dụ:

- Index của generation 12 trỏ vào log generation 11.
- Manifest ghi checkpoint sequence 900 nhưng snapshot chỉ chứa đến 890.
- Hai file account có checksum hợp lệ nhưng một nửa transaction chuyển tiền bị thiếu.
- Catalog liệt kê file không còn trong generation hoặc bỏ sót một segment.

Vì vậy, scrubber cần xác minh:

1. Store ID và generation khớp giữa manifest, snapshot, index và log.
2. Checkpoint sequence/offset hợp lệ và nằm tại ranh giới record.
3. Index offset trỏ đến record có đúng entity ID, version và sequence.
4. Record sequence tăng theo quy tắc của log.
5. Tombstone và trạng thái entity không bị hồi sinh bởi event cũ.
6. Các invariant nghiệp vụ quan trọng còn đúng.

Không phải mọi invariant đều có thể kiểm tra nhanh. Có thể chia thành kiểm tra cấu trúc thường xuyên và kiểm tra semantic sâu theo lịch riêng. Kết quả cần ghi rõ phạm vi đã kiểm tra.

## Phân loại kết quả scrub

Không nên chỉ có boolean ok. Một trạng thái rõ ràng giúp hệ thống quyết định có cần đọc lại, cách ly hoặc phục hồi:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| VERIFIED | Toàn bộ phạm vi kiểm tra khớp | Cập nhật lastVerifiedAt |
| SAMPLED_OK | Mẫu đã kiểm tra khớp, chưa full scan | Giữ lịch full scrub |
| MISMATCH | Digest/checksum không khớp | Cách ly phạm vi, không ghi đè expected digest |
| UNREADABLE | I/O error hoặc media không đọc được | Thử lại có giới hạn, kiểm tra replica |
| STRUCTURE_INVALID | Frame/schema/offset không hợp lệ | Dừng parse tại ranh giới an toàn |
| INCONCLUSIVE | File thay đổi trong lúc scan hoặc không có view ổn định | Pin generation/lock rồi thử lại |
| REPAIRED | Đã thay bằng bản sao tốt và xác minh lại | Lưu repair provenance |
| UNRECOVERABLE | Không còn nguồn tin cậy để khôi phục | Giữ read-only/unavailable theo phạm vi |

Mỗi kết quả nên lưu file ID, generation, phạm vi byte, thời gian, thuật toán, expected digest ID, actual digest, worker/version, lỗi I/O và hành động tiếp theo. Không ghi đè kết quả MISMATCH bằng VERIFIED chỉ vì một lần retry đọc thành công; cần giữ lịch sử sự cố.

## Khi phát hiện mismatch: phát hiện khác với sửa chữa

Scrubber không nên tự sửa byte ngay khi thấy checksum sai. Đầu tiên phải giữ bằng chứng và xác định nguồn tốt:

1. Ngừng dùng bản nghi ngờ cho các thao tác có thể làm thay đổi dữ liệu.
2. Ghi lại generation, offset, expected/actual digest và lỗi đọc.
3. Giữ bản nghi ngờ để điều tra; không ghi đè digest kỳ vọng.
4. Tìm replica hoặc backup độc lập có cùng generation/checkpoint.
5. Xác minh bản sao bằng manifest, digest và các invariant.
6. Tạo bản sửa trong tệp tạm hoặc generation mới.
7. Force và xác minh bản sửa.
8. Publish bằng protocol an toàn.
9. Đọc lại bản đã publish và xác minh lần cuối.
10. Lưu repair record và nguồn được dùng để phục hồi.

Nếu có nhiều replica, không chọn đa số một cách máy móc khi các replica không độc lập hoặc có thể cùng nhận dữ liệu hỏng. So sánh generation, transaction ID, sequence và nguồn tạo bản sao. Một backup cũ hơn có thể hợp lệ nhưng thiếu các thay đổi mới; cần replay phần log đã xác minh sau checkpoint.

Nếu không có bản sao đáng tin cậy, không thể đoán byte đúng từ checksum. Chuyển phạm vi dữ liệu sang read-only/unavailable theo chính sách và yêu cầu phục hồi từ backup khác.

## Phục hồi một block hoặc record

Nếu file dùng chunk checksum hoặc Merkle tree, có thể sửa một block:

- Xác định block ID và offset.
- Tìm bản sao cùng generation và cùng logical content.
- Xác minh digest của block từ nguồn.
- Ghi block mới vào generation/file tạm.
- Cập nhật metadata/checksum tree trong cùng transaction.
- Publish generation mới.

Không ghi đè block tại chỗ trong khi reader hoặc scrubber khác có thể đang dùng file. Nếu format hỗ trợ in-place repair, phải có journal/locking và protocol crash recovery tương đương cập nhật dữ liệu chính.

Với append-only log, nếu frame cuối bị cắt cụt và mọi frame trước đó hợp lệ, có thể truncate phần tail trên bản sao/maintenance generation sau khi giữ evidence. Nếu checksum sai ở giữa log, không nên bỏ qua frame rồi tiếp tục replay các frame sau vì các event sau có thể phụ thuộc frame bị mất.

## Lập lịch kiểm tra cho archive và backup

Backup cũng cần scrub. Một backup thành công về mặt copy không chứng minh nội dung có thể đọc hoặc restore được.

Chính sách backup nên có:

- Digest lúc tạo backup và digest sau khi lưu.
- Kiểm tra định kỳ toàn bộ hoặc theo block.
- Restore test trên môi trường cách ly.
- So sánh manifest, file count, size và generation.
- Retention nhiều bản sao độc lập.
- Kiểm tra cả metadata catalog và khóa giải mã cần thiết.

Một bản backup có hash đúng nhưng không có khóa giải mã hoặc schema reader tương thích vẫn có thể không phục hồi được. Do đó restore test là một lớp kiểm tra khác với scrubbing byte.

Đối với archive rất lớn, có thể scrub theo block trong nhiều ngày nhưng phải theo dõi coverage và deadline. Dashboard cần hiển thị phần trăm byte/record đã kiểm tra, tuổi của vùng chưa kiểm tra lâu nhất và số mismatch chưa xử lý.

## Bảo mật và quyền truy cập

Scrubber thường có quyền đọc rộng trên kho dữ liệu. Giới hạn quyền theo nguyên tắc tối thiểu:

- Chỉ đọc các generation/file được catalog hợp lệ liệt kê.
- Không cho scrub worker ghi vào data path; kết quả ghi vào catalog/report riêng qua API được kiểm soát.
- Không theo symlink ra ngoài storage root nếu chính sách không cho phép.
- Không thực thi hoặc deserialize payload không tin cậy.
- Giới hạn file size, record length, block count và thời gian xử lý.
- Xác thực manifest/HMAC/signature trước khi tin digest.
- Ghi audit log cho mismatch, repair và thay đổi trạng thái.

Nếu attacker có thể sửa cả data và digest catalog, hash thuần không xác thực được dữ liệu. Hãy bảo vệ trust root, dùng HMAC/chữ ký số hoặc lưu manifest digest ở hệ thống độc lập.

## Kiểm thử scrubbing

Các ca kiểm thử cần bao gồm:

1. File đúng size và SHA-256; kết quả VERIFIED.
2. Một byte thay đổi; digest mismatch.
3. File bị cắt cụt; size mismatch và parser phát hiện tail không hoàn chỉnh.
4. Record checksum sai ở đầu, giữa và cuối file; báo đúng offset.
5. File không đọc được hoặc biến mất trong lúc scrub; trạng thái UNREADABLE.
6. File bị thay generation trong lúc scan; kết quả INCONCLUSIVE và không cập nhật lastVerifiedAt.
7. Catalog digest sai hoặc manifest không xác thực được; không tin digest và không tự tái tạo expected value.
8. Path traversal hoặc symlink thoát storage root; từ chối.
9. Index trỏ sai record dù checksum từng file hợp lệ; cross-file check phát hiện.
10. Scrub worker bị dừng giữa file; checkpoint tiến độ cho phép tiếp tục mà không báo VERIFIED.
11. Rate limit hoạt động khi workload chính tăng tải.
12. Hai scrub worker không scan trùng generation/range ngoài chính sách.
13. Replica tốt được dùng để repair; bản sửa được force, publish và verify lại.
14. Không có replica/backup hợp lệ; dữ liệu được cách ly và không bị tự sửa.
15. Backup được restore trên môi trường mới và kiểm tra cả nội dung lẫn khả năng đọc schema.

Nên tạo corruption có kiểm soát trong test fixture hoặc bản sao. Không thử làm hỏng dữ liệu production để kiểm tra scrubber.

## Quy trình vận hành định kỳ

1. **Liệt kê phạm vi:** lấy file/segment/generation từ catalog đã xác minh.
2. **Xếp ưu tiên:** theo tuổi, lần verify cuối, mức quan trọng, kích thước và số replica.
3. **Pin phiên bản:** chọn generation bất biến hoặc lấy lock/version snapshot.
4. **Đọc có giới hạn:** giới hạn worker, bytes/giây, buffer và thời gian.
5. **Xác minh:** digest, record checksum, cấu trúc và invariant theo phạm vi.
6. **Ghi kết quả:** lưu status, offset, expected/actual digest và checkpoint.
7. **Cách ly mismatch:** giữ bằng chứng và ngăn writer/reader dùng vùng không tin cậy.
8. **Phục hồi:** lấy bản sao độc lập, xác minh, ghi staging và publish an toàn.
9. **Verify sau repair:** đọc lại bản đã publish và so sánh với trusted digest.
10. **Báo cáo coverage:** phần trăm đã scrub, tuổi vùng chưa kiểm tra, lỗi và repair pending.

## Kết luận

Kiểm tra định kỳ dữ liệu ít được đọc giúp phát hiện hỏng hóc âm thầm trước khi người dùng cần đến dữ liệu. Scrubber cần một catalog toàn vẹn đáng tin cậy, ranh giới kiểm tra phù hợp (toàn tệp, record, block hoặc Merkle tree), lịch chạy có giới hạn I/O và một read view ổn định. Hãy phân biệt full verification với sampling, mismatch với unreadable, và phát hiện lỗi với sửa chữa. Khi dữ liệu sai, giữ bằng chứng, tìm replica/backup cùng generation, sửa trong staging rồi publish và xác minh lại. Nếu không có nguồn tin cậy, cách an toàn là cách ly dữ liệu thay vì tự tạo checksum mới cho byte đang nghi ngờ.
