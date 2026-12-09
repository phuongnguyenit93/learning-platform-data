# Đánh giá chi phí ghi lại và khoảng dung lượng tạm cần thiết

## 1. Vì sao phải tính chi phí ghi lại?

Trong kho dữ liệu dựa trên tệp, snapshot và merge/compaction thường tạo ra một phiên bản dữ liệu mới bằng cách đọc dữ liệu hiện có, lọc hoặc kết hợp các bản ghi còn hiệu lực rồi ghi kết quả ra tệp khác. Cách làm này giúp tạo snapshot nhất quán, loại bỏ dữ liệu cũ hoặc gom nhiều segment thành ít tệp hơn.

Đổi lại, hệ thống phải ghi lại một lượng byte có thể lớn hơn nhiều so với lượng dữ liệu nghiệp vụ mới phát sinh. Một snapshot đầy đủ có thể phải ghi lại toàn bộ trạng thái dù trong chu kỳ vừa qua chỉ có một phần nhỏ thay đổi. Một lần merge có thể đọc nhiều segment và ghi lại gần như toàn bộ dữ liệu còn sống.

Nếu không ước lượng trước, thao tác có thể:

- Tăng write amplification và thời gian I/O.
- Làm tăng độ trễ của writer đang chia sẻ cùng thiết bị.
- Chiếm thêm dung lượng vì tệp đầu vào và đầu ra tạm cùng tồn tại.
- Gặp lỗi hết dung lượng giữa chừng.
- Làm đầy volume, ảnh hưởng cả log đang ghi và các dịch vụ khác.
- Kéo dài thời gian phục hồi nếu phải giữ nhiều generation hoặc segment cũ.

Đánh giá chi phí cần trả lời hai câu hỏi riêng: cần đọc/ghi bao nhiêu byte và cần thêm bao nhiêu dung lượng trống tại thời điểm cao điểm.

## 2. Phân biệt lượng dữ liệu logic và lượng I/O vật lý

Giả sử ứng dụng nhận 100 MiB cập nhật nghiệp vụ. Những byte này là lượng dữ liệu logic mới. Nhưng để tạo snapshot, hệ thống có thể ghi lại trạng thái 8 GiB. Để merge, hệ thống có thể đọc 12 GiB segment đầu vào rồi ghi 9 GiB đầu ra.

Các đại lượng nên theo dõi:

| Đại lượng | Ý nghĩa |
| --- | --- |
| Logical bytes | Số byte dữ liệu mới mà ứng dụng nhận hoặc thay đổi |
| Input bytes | Số byte phải đọc từ các tệp/segment nguồn |
| Output bytes | Số byte của snapshot hoặc segment sau merge |
| Physical bytes written | Số byte thực tế được ghi xuống tầng lưu trữ |
| Temporary bytes | Dung lượng của tệp tạm và đầu ra chưa công bố |
| Retained bytes | Dữ liệu cũ còn phải giữ sau khi công bố bản mới |
| Peak free-space demand | Dung lượng trống cần có tại thời điểm cao điểm |

Đọc và ghi đều tiêu thụ I/O, nhưng chỉ ghi làm tăng lượng byte ghi xuống thiết bị. Vì vậy cần báo cáo write amplification riêng với tổng I/O amplification.

## 3. Write amplification là gì?

Write amplification (WA) mô tả tỷ lệ giữa lượng byte được ghi ở tầng đang đo và lượng byte logic mà workload tạo ra:

\[
WA = \frac{\text{Physical bytes written}}{\text{Logical bytes changed}}
\]

Ví dụ, ứng dụng nhận 1 GiB thay đổi logic nhưng trong cùng kỳ ghi 5 GiB log, 8 GiB snapshot và 2 GiB manifest/index. Nếu tất cả đều được tính ở cùng tầng đo, tổng lượng ghi là 15 GiB và WA xấp xỉ 15.

Cần nói rõ tầng đo. Có thể đo:

- Ở tầng ứng dụng: byte truyền cho FileChannel.
- Ở tầng filesystem: byte được filesystem ghi.
- Ở tầng thiết bị: byte mà thiết bị báo đã ghi, có thể bao gồm metadata và hoạt động nội bộ.

Các tầng không nhất thiết có cùng số liệu. Compression, cache, journaling của filesystem, copy-on-write và controller có thể làm lượng ghi vật lý khác lượng byte ứng dụng yêu cầu.

Trong bài này, mẫu số logical bytes là lượng dữ liệu workload ghi hoặc thay đổi ở ranh giới ứng dụng trong cùng khoảng đo. Đây là tỷ lệ ở cấp workload để so sánh chi phí snapshot/merge; nó không đồng nhất với write amplification nội bộ của SSD hoặc filesystem. Khi đo ở thiết bị, hãy dùng số byte host gửi xuống và số byte thiết bị thực sự ghi theo định nghĩa của công cụ đo.

WA không phải chỉ số chất lượng độc lập. Một snapshot lớn có thể làm WA cao nhưng giúp RTO giảm mạnh. Cần đánh giá cùng durability, recovery time, latency và tuổi thọ thiết bị.

## 4. Chi phí của full snapshot

Giả sử trạng thái hiện tại có kích thước S byte. Mỗi lần tạo full snapshot, ứng dụng serialize và ghi gần S byte, cộng header, index và metadata.

Nếu chu kỳ snapshot là Δ giây, tốc độ ghi snapshot trung bình gần đúng là:

\[
SnapshotWriteRate = \frac{S}{\Delta}
\]

Ví dụ:

- Kích thước trạng thái S = 12 GiB.
- Chu kỳ snapshot Δ = 30 phút = 1.800 giây.
- Trung bình hệ thống phải ghi khoảng 6,83 MiB/s chỉ cho snapshot.

Phép tính này chưa bao gồm log, index, manifest, retry và các lần snapshot chạy chồng lấn. Snapshot có thể tạo burst I/O lớn dù tốc độ trung bình không cao.

Nếu mỗi chu kỳ chỉ có D byte dữ liệu logic mới, lượng ghi full snapshot so với thay đổi logic là:

\[
WA_{snapshot} \approx \frac{S}{D}
\]

Đây là tỷ lệ ghi lại snapshot so với lượng thay đổi logic trong chu kỳ, không phải phép đo write amplification nội bộ của thiết bị. Khi S lớn hơn nhiều D, full snapshot thường tốn ghi lại đáng kể. Đổi lại, full snapshot độc lập, dễ nạp và không cần chuỗi delta trước đó.

## 5. Chi phí của incremental snapshot

Incremental snapshot chỉ ghi các thay đổi kể từ snapshot nền. Nếu lượng thay đổi trong chu kỳ là D byte, lượng ghi có thể gần D cộng metadata và index thay đổi.

Ưu điểm:

- Giảm byte phải ghi khi thay đổi nhỏ so với trạng thái.
- Giảm dung lượng đầu ra mỗi chu kỳ.
- Có thể tạo snapshot thường xuyên hơn với chi phí thấp hơn.

Hạn chế:

- Phục hồi cần nạp snapshot nền rồi áp dụng nhiều delta.
- Các delta phụ thuộc vào base generation và thứ tự.
- Một delta bị thiếu hoặc hỏng có thể làm các delta sau không dùng được.
- Retention phức tạp hơn vì phải giữ đầy đủ dependency chain.
- Nhiều delta nhỏ có thể làm tăng số lần mở tệp và chi phí metadata.

Incremental snapshot giảm write amplification nhưng có thể tăng read amplification và độ phức tạp phục hồi. Cần đặt giới hạn chiều dài chuỗi và định kỳ tạo full snapshot mới.

## 6. Chi phí đọc và ghi của merge/compaction

Giả sử merge một nhóm segment:

- Tổng kích thước đầu vào là I.
- Sau khi loại tombstone, record trùng hoặc dữ liệu hết hạn, đầu ra có kích thước O.
- Dữ liệu logic mới phát sinh trong khoảng merge là D.

Merge thường đọc khoảng I byte và ghi khoảng O byte. Tổng I/O gần đúng:

\[
MergeIO \approx I + O
\]

Chi phí ghi riêng:

\[
MergeWriteAmplification \approx \frac{O}{D}
\]

Tổng I/O amplification:

\[
MergeIOAmplification \approx \frac{I + O}{D}
\]

Các tỷ lệ này chỉ có ý nghĩa khi D khác 0 và cùng dùng một khoảng đo. Nếu workload không có thay đổi logic trong lúc merge, WA theo công thức trên không xác định; khi đó báo cáo byte đọc và byte ghi tuyệt đối.

Ví dụ merge 10 GiB đầu vào thành 7 GiB đầu ra, trong lúc đó ứng dụng chỉ nhận 512 MiB thay đổi logic:

- Input read: 10 GiB.
- Output write: 7 GiB.
- Tổng I/O: khoảng 17 GiB.
- Write amplification tương đối: 7 / 0,5 = 14 lần.
- I/O amplification tương đối: 17 / 0,5 = 34 lần.

Đây là mô hình đơn giản; index, checksum, compression và retry có thể làm tăng chi phí.

## 7. Dữ liệu đầu ra có thể lớn hơn đầu vào

Không nên mặc định O luôn nhỏ hơn I. Đầu ra có thể lớn hơn do:

- Header hoặc index mới.
- Alignment và block padding.
- Compression không hiệu quả với dữ liệu đã nén hoặc mã hóa.
- Thay đổi schema làm record dài hơn.
- Thêm checksum, bloom filter hoặc metadata.
- Compaction chuyển dữ liệu sang định dạng mới.
- Merge giữ nhiều phiên bản vì snapshot reader còn tham chiếu.

Khi lập ngân sách dung lượng, dùng ước lượng bảo thủ. Có thể tính:

\[
O_{budget} = I \times expansionFactor
\]

Trong đó expansionFactor được đo từ workload xấu nhất đã thử nghiệm. Nếu chưa có số liệu, dùng hệ số an toàn lớn hơn 1 thay vì giả định đầu ra chắc chắn nhỏ hơn đầu vào.

## 8. Dung lượng tạm phát sinh khi tạo snapshot

Khi tạo snapshot mới, snapshot cũ vẫn phải tồn tại cho đến khi bản mới được ghi, force, xác minh và công bố. Nếu snapshot mới được ghi vào tệp tạm, cả hai cùng chiếm dung lượng trong quá trình tạo.

~~~text
Trước khi tạo:
  snapshot-old.dat        12 GiB
  log segments             4 GiB

Đang tạo:
  snapshot-old.dat        12 GiB
  .snapshot-new.tmp       12 GiB
  log segments             4 GiB

Sau publish, trước retention:
  snapshot-old.dat        12 GiB
  snapshot-new.dat        12 GiB
  log segments             4 GiB

Sau retention an toàn:
  snapshot-new.dat        12 GiB
  log segments             4 GiB
~~~

Nếu đầu ra snapshot có kích thước O, dung lượng trống bổ sung cần cho riêng thao tác ghi tệp tạm gần O. Snapshot cũ đã nằm trong dung lượng đang sử dụng nên không cộng lại khi tính free space hiện tại; nhưng phải tính nó khi tính tổng dung lượng volume.

Nếu giữ thêm một generation cũ để fallback, generation cũ tiếp tục chiếm dung lượng sau publish. Không được tính nhầm việc atomic move là giải phóng ngay bản cũ nếu thiết kế vẫn giữ generation đó.

## 9. Dung lượng tạm phát sinh khi merge segment

Trong merge, các segment nguồn phải còn tồn tại cho đến khi đầu ra được ghi đầy đủ, force, xác minh và công bố. Nếu xóa đầu vào sớm rồi merge thất bại, có thể mất đường phục hồi.

~~~text
Trước merge:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB

Đang merge:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB
  .merged-044.tmp          7 GiB

Sau publish, trước xóa input:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB
  merged-044.log           7 GiB

Sau khi input không còn được reader/backup tham chiếu:
  merged-044.log           7 GiB
~~~

Nếu I = 10 GiB và O = 7 GiB, merge cần khoảng 7 GiB dung lượng trống bổ sung cho output, cộng dữ liệu log mới và vùng dự phòng. Nó không cần thêm 17 GiB free vì 10 GiB input đã nằm trong dung lượng đang sử dụng.

Nếu merge nhiều nhóm đồng thời, phải cộng output tạm của tất cả nhóm có thể chạy cùng lúc. Giới hạn concurrency là một cách trực tiếp để giới hạn peak disk usage.

## 10. Công thức ước lượng peak space

Tại thời điểm bắt đầu thao tác, các tệp nguồn đã chiếm chỗ. Dung lượng trống bổ sung cần dự trù có thể mô hình hóa:

\[
FreeRequired = O + W + X + R
\]

Trong đó:

- O: tổng kích thước đầu ra tạm của snapshot/merge.
- W: dữ liệu mới sẽ được ghi trong khi thao tác chạy, ví dụ log append.
- X: các tệp tạm khác có thể tồn tại đồng thời.
- R: dung lượng dự phòng vận hành.

Tổng dung lượng volume ở đỉnh:

\[
PeakUsed = ExistingUsed + O + W + X
\]

Trong đó ExistingUsed đã bao gồm segment nguồn, snapshot cũ, manifest, log và dữ liệu khác đang tồn tại.

Nếu giữ thêm generation cũ sau publish, dung lượng đó đã được tính trong ExistingUsed. Nếu thao tác tạo thêm bản sao mới để backup local, bản sao đó phải được cộng vào X hoặc O.

Ví dụ:

- Output merge tạm O = 7 GiB.
- Log mới phát sinh trong lúc merge W = 1,5 GiB.
- Manifest/index/temp phụ X = 0,2 GiB.
- Safety reserve R = 5 GiB.

Dung lượng trống tối thiểu nên có lúc bắt đầu là khoảng 13,7 GiB. Đây là ước lượng theo giả định, không phải bảo đảm tuyệt đối.

## 11. Ước lượng lượng log mới trong lúc merge

Nếu writer tiếp tục append khi compaction chạy, log mới cũng tiêu thụ dung lượng.

Có thể ước lượng:

\[
W = WriteRate \times OperationDuration
\]

Ví dụ:

- Tốc độ log append trung bình 8 MiB/s.
- Merge dự kiến chạy 240 giây.
- Dữ liệu log mới khoảng 1.920 MiB, tức 1,875 GiB.

Nên dùng tốc độ đỉnh hoặc percentile cao trong thời gian merge, không chỉ tốc độ trung bình dài hạn. Nếu merge có thể bị chậm bởi I/O contention, thời gian thực tế tăng thì W cũng tăng.

Có thể đặt giới hạn thời gian, giới hạn dung lượng log pending hoặc backpressure khi dung lượng còn lại xuống thấp. Nếu writer không thể dừng, cần dành riêng vùng dung lượng cho log để compaction không chiếm hết volume.

## 12. Dự trù an toàn và giới hạn hệ thống

Không nên dùng toàn bộ dung lượng còn trống cho output tạm. Hệ thống cần chỗ cho:

- Log đang ghi và force.
- Manifest hoặc journal của filesystem.
- Tệp tạm do tiến trình khác tạo.
- Metadata thư mục và inode.
- Log chẩn đoán, crash dump hoặc file vận hành.
- Biến động kích thước do compression/index.
- Phần dung lượng không thể cấp phát vì quota hoặc reservation.

Safety reserve có thể là giá trị cố định, phần trăm volume hoặc giá trị lớn hơn trong hai cách:

\[
R = \max(R_{min}, \alpha \times VolumeCapacity)
\]

Ví dụ, giữ tối thiểu 5 GiB hoặc 10% volume, tùy giá trị nào lớn hơn. Tỷ lệ thực tế phải dựa trên quy mô hệ thống, mức ghi đỉnh và chính sách vận hành.

Ngoài byte, cần xem xét số lượng inode/file entry. Một merge tạo hàng nghìn tệp nhỏ có thể gặp giới hạn inode dù vẫn còn nhiều byte trống.

## 13. Ước lượng bằng FileStore trong Java

Java NIO cho phép đọc thông tin dung lượng filesystem:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireFreeSpace(
        Path existingDirectory,
        long temporaryOutputBytes,
        long concurrentWriteBytes,
        long otherTemporaryBytes,
        long safetyReserveBytes) throws IOException {

    if (temporaryOutputBytes < 0
            || concurrentWriteBytes < 0
            || otherTemporaryBytes < 0
            || safetyReserveBytes < 0) {
        throw new IllegalArgumentException("Dung lượng ước lượng không được âm");
    }

    long required;
    try {
        required = Math.addExact(temporaryOutputBytes, concurrentWriteBytes);
        required = Math.addExact(required, otherTemporaryBytes);
        required = Math.addExact(required, safetyReserveBytes);
    } catch (ArithmeticException e) {
        throw new IOException("Tổng dung lượng dự trù bị tràn số", e);
    }

    FileStore store = Files.getFileStore(existingDirectory);
    long usable = store.getUsableSpace();

    if (usable < required) {
        throw new IOException(
                "Không đủ dung lượng trống: cần " + required
                + " byte, hiện có " + usable + " byte");
    }
}
~~~

Truyền vào một thư mục đã tồn tại trên cùng filesystem với tệp tạm. Nếu output được ghi ở volume khác, phải kiểm tra FileStore của volume đích đó.

getUsableSpace() là ảnh chụp tại thời điểm gọi. Nó không đặt chỗ và không bảo đảm các tiến trình khác không tiêu thụ dung lượng ngay sau đó. Quota người dùng, container hoặc filesystem có thể làm dung lượng khả dụng thấp hơn tổng dung lượng volume. Luôn xử lý IOException hoặc lỗi hết dung lượng thực tế trong lúc ghi.

## 14. Không thể đặt chỗ chỉ bằng kiểm tra dung lượng

Một lỗi thiết kế thường gặp là:

1. Kiểm tra còn 20 GiB.
2. Hai tác vụ compaction cùng thấy 20 GiB.
3. Mỗi tác vụ dự định ghi output 12 GiB.
4. Cả hai bắt đầu.
5. Tổng output cần 24 GiB, volume hết dung lượng giữa chừng.

Kiểm tra dung lượng và bắt đầu ghi không phải một thao tác nguyên tử. Cần phối hợp việc cấp ngân sách dung lượng:

- Chỉ cho phép một compaction lớn tại một thời điểm.
- Dùng semaphore hoặc scheduler giới hạn tổng output tạm đang được cấp.
- Dùng quota/reservation ở tầng ứng dụng cho các tác vụ nội bộ.
- Giữ vùng dung lượng riêng cho log append và metadata thiết yếu.
- Cập nhật reservation khi output thực tế tăng.

Một reservation nội bộ chỉ điều phối các tiến trình cùng tuân thủ. Nó không ngăn tiến trình ngoài hoặc hệ điều hành tiêu thụ dung lượng. Vẫn phải có safety reserve và xử lý ENOSPC.

## 15. Copy-on-write, reflink và hard link

Một số filesystem hỗ trợ clone/reflink hoặc copy-on-write. Tạo bản sao logic có thể nhanh và ban đầu dùng chung block vật lý với tệp nguồn.

Điều này có thể giảm I/O và dung lượng ngay lúc clone, nhưng không có nghĩa bản sao miễn phí:

- Khi một phía bị sửa, filesystem có thể phải cấp block mới.
- Snapshot có thể tăng dung lượng dần khi dữ liệu nguồn thay đổi.
- Metadata và journal vẫn phát sinh ghi.
- Quota có thể tính theo cách riêng.
- Hỗ trợ reflink phụ thuộc filesystem/provider.

Hard link là một tên khác trỏ đến cùng đối tượng tệp, không phải bản sao độc lập. Nếu ghi nội dung qua một tên, nội dung ở tên kia cũng thay đổi. Không dùng hard link làm snapshot bất biến trừ khi thiết kế đảm bảo tệp không bao giờ bị sửa tại chỗ và mọi cập nhật đều thay bằng generation mới.

Khi lập ngân sách, không giả định clone hoặc hard link tạo ra bản snapshot độc lập mà không cần dung lượng. Hãy đo hành vi filesystem thực tế và tính trường hợp block bị tách do copy-on-write.

## 16. Compression và ảnh hưởng đến dung lượng

Compression có thể giảm O, nhưng tỷ lệ nén thay đổi theo dữ liệu:

- JSON, text và dữ liệu lặp thường nén tốt.
- Dữ liệu đã nén, encrypted hoặc ngẫu nhiên có thể gần như không giảm.
- Header, index và block padding làm đầu ra tăng thêm.
- Compression tiêu thụ CPU và có thể kéo dài thời gian compaction.

Nếu input I = 10 GiB và dữ liệu thường nén còn 40%, output kỳ vọng khoảng 4 GiB. Nhưng khi dự trù peak space, không nên dùng tỷ lệ trung bình 40% nếu có thể xuất hiện dữ liệu không nén được. Dùng upper bound đã đo, hoặc dành ngân sách đủ cho output không nén.

Nếu phải nén rồi mã hóa, thứ tự thường là nén trước rồi mã hóa. Dữ liệu đã mã hóa gần như không nén thêm được. Phải lưu codec, key version và metadata để phục hồi.

## 17. Reader đang dùng dữ liệu cũ và thời điểm xóa input

Sau khi output merge được publish, không phải lúc nào cũng có thể xóa ngay input. Reader có thể đang giữ channel hoặc snapshot view tới các segment cũ. Backup job cũng có thể đang sao chép chúng.

Một số chính sách:

- Reference count trong ứng dụng để biết reader còn giữ segment nào.
- Epoch hoặc generation pin để reader công bố phiên bản đang đọc.
- Shared/exclusive lock theo giao thức.
- Grace period trước khi xóa.
- Backup coordinator đánh dấu segment đang được sử dụng.

Nếu không thể xác định reader đã nhả input, giữ input lâu hơn và tính phần dung lượng đó vào retention. Xóa quá sớm có thể làm reader lỗi hoặc làm backup không nhất quán.

Dung lượng cần thiết không chỉ là output tạm. Nó còn phụ thuộc thời gian input cũ phải được giữ sau publish. Nếu reader giữ segment trong 30 phút, có thể cần thêm gần 30 phút dữ liệu cũ cùng output mới và log phát sinh.

## 18. Xử lý hết dung lượng giữa thao tác

Lỗi hết dung lượng có thể xảy ra dù preflight đã thành công. Khi write hoặc force thất bại:

1. Không xóa input đang là nguồn dữ liệu hợp lệ.
2. Không cập nhật manifest trỏ đến output chưa hoàn chỉnh.
3. Đánh dấu tác vụ merge/snapshot thất bại.
4. Giữ hoặc quarantine tệp tạm để recovery xác minh.
5. Đảm bảo writer log còn đủ dung lượng để tiếp tục hoặc dừng nhận ghi có kiểm soát.
6. Sau khi giải phóng dung lượng, kiểm tra lại input và retry bằng generation/tên tạm mới.
7. Chỉ xóa output tạm khi chắc chắn không có reader hoặc recovery cần nó.

Không được coi close() hoặc force() thành công sau một write lỗi là bằng chứng output hoàn chỉnh. Reader phải kiểm tra framing, length, checksum và commit marker.

Nếu tệp tạm đã được ghi đầy đủ nhưng force thất bại, trạng thái durability không xác định. Recovery có thể kiểm tra nội dung nhưng không được xác nhận commit chỉ dựa trên sự hiện diện của file.

## 19. Điều chỉnh concurrency và tốc độ merge

Chạy nhiều merge đồng thời có thể rút ngắn thời gian hoàn tất nhưng làm peak space và I/O tăng gần theo tổng output đang tạo.

Ví dụ:

| Số merge đồng thời | Output tạm mỗi merge | Dung lượng output tạm |
| ---: | ---: | ---: |
| 1 | 8 GiB | 8 GiB |
| 2 | 8 GiB | 16 GiB |
| 3 | 8 GiB | 24 GiB |
| 4 | 8 GiB | 32 GiB |

Đây chưa tính log mới, input retention và safety reserve.

Scheduler có thể giới hạn theo cả số tác vụ và byte được cấp:

- Tối đa N merge đồng thời.
- Tổng output reservation không vượt X GiB.
- Không bắt đầu merge mới khi usable space thấp hơn ngưỡng.
- Giảm tốc độ merge khi latency của writer vượt SLA.
- Ưu tiên merge nhỏ để giải phóng segment nhanh nếu chiến lược cho phép.

Giới hạn theo byte thường đáng tin hơn chỉ giới hạn theo số tác vụ, vì kích thước merge có thể chênh lệch rất lớn.

## 20. Ví dụ lập ngân sách dung lượng

Giả sử volume dành cho kho dữ liệu có dung lượng 200 GiB:

| Thành phần hiện tại | Dung lượng |
| --- | ---: |
| Log segments đang giữ | 60 GiB |
| Snapshot hiện hành | 40 GiB |
| Snapshot fallback | 35 GiB |
| Index và manifest | 5 GiB |
| Dữ liệu khác | 20 GiB |
| Tổng đang sử dụng | 160 GiB |
| Dung lượng trống hiện tại | 40 GiB |

Dự kiến chạy merge:

- Input segments đã nằm trong 60 GiB hiện tại.
- Output tạm tối đa 22 GiB.
- Log mới trong thời gian merge 4 GiB.
- Index/manifest/temp phụ 1 GiB.
- Safety reserve 8 GiB.

FreeRequired = 22 + 4 + 1 + 8 = 35 GiB.

Volume hiện có 40 GiB trống nên có thể đạt preflight theo giả định này, còn khoảng 5 GiB vượt trên reserve. Nếu output thực tế có thể lớn hơn 22 GiB hoặc merge chạy lâu hơn, phải tăng ngân sách hoặc giảm concurrency.

Sau publish, nếu input 60 GiB được giải phóng hoàn toàn, output 22 GiB thay thế chúng. Nhưng nếu giữ input cho reader/backup hoặc cần fallback, dung lượng sẽ tiếp tục bị chiếm. Không tính trước phần giải phóng này để quyết định có đủ chỗ bắt đầu merge hay không.

## 21. Theo dõi write amplification và peak space

Các metric nên có:

| Metric | Ý nghĩa |
| --- | --- |
| logical_bytes_ingested_total | Byte logic ứng dụng nhận |
| bytes_read_for_snapshot | Byte đọc khi tạo snapshot |
| bytes_written_for_snapshot | Byte ghi cho snapshot |
| bytes_read_for_merge | Byte đọc từ segment nguồn |
| bytes_written_for_merge | Byte ghi đầu ra merge |
| write_amplification | Byte ghi chia byte logic |
| merge_io_amplification | Tổng byte đọc/ghi chia byte logic |
| temp_space_reserved_bytes | Dung lượng tạm đã cấp |
| temp_space_actual_bytes | Dung lượng tạm thực tế |
| filesystem_usable_bytes | Dung lượng khả dụng |
| merge_duration_seconds | Thời gian merge |
| snapshot_duration_seconds | Thời gian snapshot |
| enospc_errors_total | Số lỗi hết dung lượng |
| retained_input_bytes | Input chưa thể xóa do reader/backup |

Nên ghi nhận cả giá trị trung bình và peak. Một tác vụ có thể có dung lượng tạm trung bình thấp nhưng peak rất cao ở giai đoạn output hoàn chỉnh và input chưa được xóa.

Cảnh báo khi:

- Usable space thấp hơn tổng reservation và safety reserve.
- Temp actual vượt estimate.
- Write amplification tăng đột biến.
- Merge duration tăng làm W tăng.
- Retained input bytes tăng liên tục.
- ENOSPC xuất hiện.
- Log append không còn đủ vùng dung lượng dự phòng.

## 22. Kiểm thử chi phí ghi lại và dung lượng tạm

| Tình huống | Điều cần xác minh |
| --- | --- |
| Full snapshot | Output gần kích thước state theo format |
| Incremental snapshot | Chỉ ghi phần thay đổi và metadata cần thiết |
| Merge không loại được record | Output không bị giả định nhỏ hơn input |
| Merge loại tombstone | Output size và live ratio được đo |
| Dữ liệu không nén được | Estimate dùng upper bound an toàn |
| Hai merge đồng thời | Reservation không vượt ngân sách |
| Writer tiếp tục append | W được tính theo thời gian merge |
| Reader giữ input cũ | Input không bị xóa sớm |
| ENOSPC giữa output | Input và manifest cũ vẫn hợp lệ |
| Force thất bại | Không publish output như dữ liệu durable |
| Clone/reflink | Đo dung lượng vật lý sau copy-on-write |
| Quota thấp hơn free space volume | Preflight nhận biết giới hạn thực tế |
| Nhiều tệp tạm | Dọn orphan mà không xóa file đang hoạt động |
| Restore sau compaction | Output replay được và sequence liên tục |

Nên fault-inject lỗi ghi, force, move và delete. Kiểm thử trên filesystem thực tế vì báo cáo free space, quota, reflink và atomic move có thể khác nhau giữa provider.

## 23. Quy trình vận hành có kiểm soát dung lượng

Một quy trình snapshot/merge an toàn có thể thực hiện:

1. Xác định tập input và ước lượng output bằng dữ liệu thực tế.
2. Ước lượng thời gian thao tác và lượng log mới phát sinh.
3. Tính output tạm, tệp phụ và safety reserve.
4. Đọc usable space của đúng filesystem đích.
5. Cấp reservation dưới scheduler/lock để tránh nhiều tác vụ cùng dùng một khoảng dung lượng.
6. Tạo output tạm trên cùng filesystem với đích nếu cần atomic move.
7. Đọc input, tạo output và theo dõi actual temp bytes.
8. Force output và xác minh checksum/sequence.
9. Công bố manifest hoặc generation mới.
10. Chờ reader/backup nhả input cũ.
11. Xóa input theo retention policy và đồng bộ metadata thư mục nếu yêu cầu.
12. Giải phóng reservation và cập nhật metrics.

Nếu bất kỳ bước nào thất bại trước publish, giữ nguồn cũ và recovery theo trạng thái đã ghi nhận. Nếu lỗi xảy ra sau publish nhưng trước xóa input, có thể để lại dữ liệu cũ dư thừa và dọn sau.

## 24. Checklist trước khi triển khai

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã phân biệt logical bytes và physical writes chưa? | Có tầng đo và định nghĩa rõ |
| Có đo input bytes và output bytes không? | Ước lượng merge dựa trên dữ liệu thật |
| Full snapshot ghi bao nhiêu mỗi chu kỳ? | Có snapshot write rate |
| Incremental có dependency chain không? | Có giới hạn và full checkpoint |
| Output estimate có tính expansion không? | Không giả định output luôn nhỏ hơn input |
| FreeRequired có gồm W và X không? | Tính log mới và temp phụ |
| Có safety reserve không? | Không dùng hết volume |
| Đã tính inode/quota chưa? | Kiểm tra giới hạn ngoài byte trống |
| Nhiều merge có reservation chung không? | Không overcommit dung lượng |
| Input cũ được giữ đến khi nào? | Reader và backup không bị ảnh hưởng |
| ENOSPC được xử lý thế nào? | Input/manifest cũ vẫn dùng được |
| Copy-on-write có được đo không? | Không coi clone là miễn phí |
| Compression estimate có upper bound không? | Chịu được dữ liệu khó nén |
| Có đo peak temp và WA không? | Theo dõi được chi phí thực tế |
| Đã thử crash giữa publish chưa? | Recovery xác định đúng generation hợp lệ |

Chi phí ghi lại phải được đánh giá cùng lượng dữ liệu logic thay đổi, kích thước snapshot/merge, thời gian thao tác và mức I/O mà writer có thể chịu. Dung lượng tạm phải đủ cho output mới, log phát sinh trong lúc chạy, các tệp phụ và vùng dự phòng, trong khi input cũ vẫn được giữ đến khi bản mới được xác minh và công bố. Khi đo thực tế, cấp reservation và chỉ xóa nguồn sau publish, ứng dụng có thể kiểm soát write amplification và tránh để một lần snapshot hoặc merge làm đầy volume lưu trữ.
