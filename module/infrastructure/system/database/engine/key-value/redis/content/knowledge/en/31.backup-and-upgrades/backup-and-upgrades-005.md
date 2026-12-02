# Mã hóa, lưu giữ và kiểm tra toàn vẹn bản sao lưu Redis

Sao lưu Redis chỉ thực sự có giá trị khi dữ liệu được **bảo vệ khỏi lộ lọt**, **không bị thay đổi hoặc xóa trái phép** và **có thể khôi phục đúng thời điểm cần thiết**. Một tệp `dump.rdb` tồn tại trên ổ đĩa chưa đủ để kết luận hệ thống có khả năng phục hồi sau sự cố.

Trong Redis, các kiểu dữ liệu String, Hash, Set, Sorted Set và Stream có thể chứa phiên đăng nhập, thông tin người dùng, khóa truy cập, trạng thái xử lý hoặc dữ liệu nghiệp vụ. RDB và AOF có thể lưu lại những giá trị đó. Vì vậy, bản sao lưu phải được bảo vệ như dữ liệu sản xuất, kể cả khi Redis ban đầu chỉ được dùng làm cache.

Sau bài học, người học có thể:

- Phân biệt tính bí mật, toàn vẹn, xác thực và khả năng khôi phục của một bản sao lưu.
- Chọn cách đóng gói nhất quán cho RDB, AOF một tệp và AOF nhiều phần.
- Áp dụng mã hóa có xác thực, quản lý khóa, kiểm tra checksum/chữ ký và lưu giữ an toàn.
- Thiết kế lịch kiểm tra phục hồi phù hợp với RPO, RTO và TTL của khóa Redis.

## 1. Hiểu đúng đối tượng cần bảo vệ

Redis có hai cơ chế lưu bền phổ biến: **RDB** lưu ảnh chụp dữ liệu tại một thời điểm; **AOF** ghi lại thao tác ghi để tái tạo trạng thái. Một máy chủ có thể bật cả hai cơ chế hoặc không bật cơ chế nào. Replication và clustering giúp phân phối dữ liệu hoặc tăng sẵn sàng, nhưng **không thay thế một bản sao lưu có thể khôi phục độc lập**: lệnh xóa nhầm, lỗi ứng dụng hoặc dữ liệu hỏng vẫn có thể lan sang replica.

| Nguồn dữ liệu | Thành phần phải sao lưu | Rủi ro nếu lấy bản sao sai cách |
|---|---|---|
| RDB | Tệp ảnh chụp hoàn chỉnh, thường là `dump.rdb` | Ảnh chụp có thể cũ hơn mốc RPO; việc `BGSAVE` chưa hoàn tất có thể khiến ta chọn nhầm bản cũ. |
| AOF trước Redis 7 | Tệp AOF và thông tin cấu hình cần thiết | Đuôi tệp có thể chưa được ghi đầy đủ; cần kiểm tra khả năng phát lại. |
| AOF nhiều phần từ Redis 7 | Tệp base, các tệp incremental **và manifest** tương ứng trong thư mục AOF | Thiếu một phần hoặc sao chép đúng lúc AOF rewrite có thể tạo một bộ tệp không nhất quán. |
| Redis Cluster | Bản sao của **từng primary/shard** cùng sơ đồ node, slot và mốc sao lưu | Sao lưu một node không bao phủ các shard khác; mốc thời gian giữa các shard có thể lệch nhau. |
| Thông tin vận hành | Phiên bản Redis, cấu hình persistence, ACL, quy trình phục hồi và thông số triển khai cần thiết | Có dữ liệu nhưng thiếu cấu hình, quyền hoặc phiên bản phù hợp nên không thể phục hồi dịch vụ. |

Không lưu khóa bí mật, mật khẩu hay thông tin xác thực trong cùng gói có thể đọc được bởi mọi người truy cập bản sao lưu. Sao lưu cấu hình và tài liệu vận hành theo kênh được kiểm soát; giữ bí mật cần thiết trong hệ quản lý secrets riêng.

### RDB an toàn khi sao chép, nhưng phải đúng mốc

Redis tạo RDB mới trong tệp tạm và chỉ thay thế tệp đích sau khi ảnh chụp hoàn thành. Vì vậy có thể sao chép tệp RDB đã hoàn chỉnh khi Redis đang chạy. Tuy nhiên, **tệp hợp lệ có thể vẫn là ảnh chụp của lần trước**. Nếu khởi chạy `BGSAVE` để lấy một mốc mới, hãy đợi tiến trình kết thúc rồi mới chọn tệp; theo dõi:

```bash
redis-cli INFO persistence
redis-cli LASTSAVE
```

Các trường thường hữu ích gồm `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` và `rdb_last_save_time`. Ghi nhận timestamp, nguồn, phiên bản và kết quả thao tác; không coi một lần gọi `BGSAVE` được chấp nhận là bằng chứng ảnh chụp đã hoàn thành.

### AOF nhiều phần cần một bộ tệp nhất quán

Từ Redis 7, AOF có thể gồm tệp base, một hoặc nhiều tệp incremental và manifest. Nếu tự sao lưu thư mục AOF trực tiếp, cần ngăn AOF rewrite trong cửa sổ lấy bản sao, kiểm tra `aof_rewrite_in_progress` và sao chép trọn bộ đúng manifest. Phải có cơ chế hoàn nguyên cấu hình rewrite sau khi hoàn tất, kể cả khi quá trình sao lưu lỗi. Một lựa chọn khác là sử dụng snapshot lưu trữ nhất quán hoặc cơ chế backup được phiên bản Redis đang chạy hỗ trợ.

Từ Redis 8.10, dòng lệnh `BACKUP` (nếu được bản triển khai hỗ trợ) có thể tạo bộ backup độc lập gồm base, incremental và manifest. Luôn kiểm tra phiên bản và tính năng thực tế trước khi xây dựng quy trình tự động. Với hệ thống có nhiều shard, lên kế hoạch sao lưu từng shard và xác định mức nhất quán giữa các shard mà ứng dụng yêu cầu.

## 2. Bốn thuộc tính bảo vệ bản sao lưu

| Thuộc tính | Câu hỏi cần trả lời | Biện pháp thường dùng |
|---|---|---|
| **Bí mật (confidentiality)** | Người lấy được tệp có đọc được dữ liệu Redis không? | Mã hóa tại nguồn trước khi chuyển; TLS khi truyền; mã hóa lưu trữ; phân quyền tối thiểu. |
| **Toàn vẹn (integrity)** | Tệp có bị lỗi bit, thiếu phần hay thay đổi kể từ lúc tạo không? | SHA-256 của artifact, mã hóa có xác thực, kiểm tra cấu trúc RDB/AOF. |
| **Xác thực (authenticity)** | Tệp và metadata có thực sự do quy trình sao lưu đáng tin cậy tạo ra không? | Chữ ký số hoặc MAC với khóa được bảo vệ riêng; xác minh bằng khóa đáng tin cậy. |
| **Khả năng phục hồi (recoverability)** | Có thể giải mã, nạp và sử dụng dữ liệu trong giới hạn RTO/RPO không? | Restore thử trong môi trường cô lập và kiểm thử dữ liệu nghiệp vụ. |

Một phép băm **không tự tạo ra tính xác thực**. Nếu kẻ tấn công thay cả tệp và `SHA256SUMS`, phép kiểm tra `sha256sum -c` vẫn có thể thành công. Chữ ký số hoặc MAC bảo vệ danh sách hash và metadata liên quan khỏi bị thay thế mà không bị phát hiện. Ngược lại, chữ ký hợp lệ không chứng minh ứng dụng khởi động được: vẫn cần thử khôi phục.

## 3. Mã hóa bản sao lưu

### 3.1. Mã hóa ở đâu?

Nên mã hóa **trước khi rời vùng tin cậy của hệ thống tạo backup**; như vậy nơi lưu ngoài, tác vụ truyền tệp và tài khoản chỉ có quyền đọc object sẽ không thấy dữ liệu gốc. TLS bảo vệ kết nối truyền nhưng không mã hóa tệp sau khi đã tải xuống. Mã hóa ổ đĩa hoặc mã hóa phía dịch vụ lưu trữ bổ sung một lớp bảo vệ, nhưng không thay thế mã hóa bản sao lưu ở phía nguồn nếu mô hình rủi ro yêu cầu tách quyền.

Ưu tiên cơ chế mã hóa **có xác thực**, ví dụ công cụ `age` hoặc giải pháp AES-256-GCM được triển khai đúng qua KMS/envelope encryption. Tránh tự thiết kế thuật toán và tránh dùng AES-CBC đơn lẻ rồi giả định dữ liệu đã có tính xác thực.

### 3.2. Quản lý khóa giải mã

- **Tách khóa và dữ liệu**: chỉ giữ public recipient hoặc định danh khóa KMS trong tiến trình tạo backup; private key/khả năng gọi `Decrypt` được giới hạn cho nhân sự hay dịch vụ phục hồi.
- **Tách vai trò**: quyền ghi bản sao lưu không mặc nhiên cấp quyền xóa, thay đổi retention hoặc giải mã. Tách khóa ký và khóa mã hóa.
- **Có khả năng cứu hộ**: duy trì quy trình khôi phục khóa ở nơi độc lập, kiểm soát nhiều người nếu cần, ghi lại lần sử dụng và thử giải mã theo lịch.
- **Luân chuyển khóa có kế hoạch**: khi thay khóa, bản sao cũ vẫn cần khóa tương ứng cho đến khi hết thời gian lưu giữ hoặc được mã hóa lại và kiểm chứng. Nếu khóa bị lộ, đánh giá những bản sao đã được mã hóa bằng khóa đó.
- **Không để bí mật trong script, commit, log hoặc tên tệp**. Hạn chế thời gian tồn tại của dữ liệu giải mã trong máy thử phục hồi; ưu tiên ổ tạm có mã hóa.

### 3.3. Ví dụ mã hóa RDB đã tạo xong

Giả sử một bước trước đã đưa **RDB hoàn chỉnh** đến `/srv/redis-backup-staging/dump.rdb`, môi trường Linux có `age`, `sha256sum`, `redis-check-rdb` và `minisign`, cùng các tệp khóa/recipient được quản lý an toàn. Đoạn lệnh sau minh họa việc tạo gói mã hóa và danh sách hash có chữ ký:

```bash
set -euo pipefail
umask 077

SOURCE=/srv/redis-backup-staging/dump.rdb
BACKUP_ID=20261129T034000Z-cache-node01
DEST=/srv/redis-backup-output/$BACKUP_ID
mkdir -p "$DEST"

# Bước kiểm tra định dạng trên bản RDB hoàn chỉnh.
redis-check-rdb "$SOURCE"

# recipients.txt chứa public recipients; không chứa private key.
age -R /etc/redis-backup/recipients.txt \
  -o "$DEST/dump.rdb.age" "$SOURCE"

# Hash được tính trên ciphertext thực sự sẽ chuyển đi.
(
  cd "$DEST"
  sha256sum dump.rdb.age > SHA256SUMS
)

# Tạo chữ ký cho danh sách hash bằng khóa ký được quản lý riêng.
minisign -S -s /etc/redis-backup/signing.key \
  -m "$DEST/SHA256SUMS"
```

`BACKUP_ID` chỉ là ví dụ. Trong hệ thống thật, tên bản sao nên có thời gian UTC, tên môi trường, node/shard, mã đợt chạy duy nhất và không tiết lộ dữ liệu nhạy cảm. Đây là bước **đóng gói cục bộ**; sau đó phải tải đủ ba tệp `dump.rdb.age`, `SHA256SUMS`, `SHA256SUMS.minisig` lên kho đã chọn, rồi xác minh rằng object thực sự hiện diện và đọc lại được.

Tệp `SHA256SUMS` sau khi ký gắn checksum với khóa ký đáng tin cậy. Nếu cần xác thực cả mốc tạo, cluster, phiên bản Redis và nguồn dữ liệu, hãy đưa những thông tin này vào **manifest được ký** (hoặc một index đã ký có liên kết hash đến manifest), thay vì lưu metadata rời rạc không được bảo vệ. Không chép secret key ký lên kho sao lưu. Nếu hệ thống chạy tự động, sử dụng cơ chế ký được bảo vệ phù hợp, chẳng hạn khóa được kiểm soát tập trung.

Với AOF nhiều phần, trước tiên tạo một gói nhất quán chứa **toàn bộ bộ AOF và manifest**, rồi mã hóa gói đó. Ví dụ: sao chép tập tệp vào vùng staging nhất quán, tạo một archive, sau đó mã hóa archive bằng `age`. Không đóng gói trực tiếp một thư mục đang bị AOF rewrite thay đổi mà không có cơ chế nhất quán.

## 4. Lưu giữ, phân quyền và chống sửa/xóa

Mục tiêu lưu giữ phải xuất phát từ yêu cầu nghiệp vụ, pháp lý và chỉ tiêu phục hồi, thay vì chỉ dựa trên dung lượng trống. Có thể tham khảo nguyên tắc **3-2-1**: ít nhất ba bản dữ liệu (bao gồm dữ liệu đang chạy), trên hai loại phương tiện hoặc miền hỏng hóc phù hợp, và có ít nhất một bản ở ngoài máy/vùng sự cố chính. Với mã độc tống tiền hoặc tài khoản quản trị bị chiếm, nên có thêm bản **immutable/WORM** hoặc kho cách ly với quyền quản trị riêng.

Ví dụ chính sách để thảo luận, **không phải giá trị bắt buộc**:

| Loại bản sao | Lịch | Thời gian giữ | Vai trò |
|---|---|---|---|
| RDB ngắn hạn | Mỗi giờ | 48 giờ | Khôi phục nhanh khi vừa xóa nhầm hoặc có lỗi triển khai. |
| RDB hằng ngày | Mỗi ngày | 14 ngày | Tìm lại mốc ổn định trước khi lỗi được phát hiện. |
| RDB hằng tuần | Mỗi tuần | 8 tuần | Mở rộng khoảng thời gian truy tìm sự cố. |
| RDB hằng tháng | Mỗi tháng | 12 tháng | Lưu trữ theo nhu cầu kiểm toán hoặc nghiệp vụ, nếu phù hợp với quy định dữ liệu. |

Thời hạn phải phù hợp với quy định xóa dữ liệu và mức nhạy cảm của nội dung trong Redis. Không giữ bản sao vô thời hạn chỉ vì chi phí lưu trữ thấp. Với dữ liệu chỉ có thể tái tạo từ nguồn chính, có thể chọn lịch khác; với Redis là nguồn dữ liệu nghiệp vụ quan trọng, có thể cần RPO chặt hơn và bản sao giao dịch/incremental phù hợp.

Khi chọn object storage hoặc kho sao lưu, triển khai:

1. **Mã hóa tại nguồn và khi truyền**; nếu có, bật thêm mã hóa at-rest do kho cung cấp, quản lý vòng đời và quyền truy cập khóa.
2. **Phân quyền tối thiểu** cho tài khoản tạo backup: chỉ ghi vào vùng đích cần thiết, hạn chế đọc/giải mã/xóa. Quyền sửa retention và chính sách immutable thuộc nhóm độc lập.
3. **Object versioning và retention lock** khi cần chống ghi đè/xóa; xác định rõ thời hạn và hành vi trong sự cố thay đổi chính sách.
4. **Cách ly lỗi và tài khoản** giữa môi trường Redis đang chạy với bản lưu ngoài; một tài khoản bị chiếm không thể xóa sạch mọi bản sao.
5. **Audit log, cảnh báo và kiểm tra dung lượng**: ghi nhận đối tượng, thời điểm, hash, phiên bản và những lần truy cập hay xóa bất thường.
6. **Thử truy xuất từ kho lưu giữ**, không chỉ nhìn trạng thái “upload successful” tại máy tạo backup.

Lưu ý: ETag của một dịch vụ object storage không phải lúc nào cũng là SHA-256 hay thậm chí MD5 của toàn bộ nội dung, đặc biệt khi dùng multipart upload. Dùng checksum đã định nghĩa rõ, đọc lại object khi cần và so sánh với giá trị đã ký.

## 5. Kiểm tra toàn vẹn theo nhiều lớp

Kiểm tra nên thực hiện ngay sau khi tạo bản sao, sau khi chuyển đến kho lưu giữ và định kỳ trước khi cần khôi phục.

| Lớp kiểm tra | Điều cần xác nhận | Giới hạn |
|---|---|---|
| **Hoàn tất tại nguồn** | Ảnh chụp/AOF đúng mốc, không thiếu tệp hoặc đang rewrite; backup job thành công | Chưa phát hiện mọi lỗi logic của dữ liệu. |
| **Checksum ciphertext** | Các byte nhận được khớp với `SHA256SUMS` | Hash không ký có thể bị thay cùng dữ liệu. |
| **Chữ ký** | `SHA256SUMS`/manifest xuất phát từ bên ký được tin cậy | Không xác nhận Redis có nạp được dữ liệu. |
| **Giải mã có xác thực** | Có khóa đúng; ciphertext không bị thay đổi mà thuật toán mã hóa có xác thực bỏ qua | Không xác nhận ý nghĩa nghiệp vụ. |
| **Kiểm tra định dạng** | RDB/AOF có cấu trúc có thể đọc theo công cụ/phiên bản phù hợp | Không thay thế việc chạy thử Redis và ứng dụng. |
| **Khôi phục end-to-end** | Dịch vụ nạp dữ liệu, ứng dụng đọc được cấu trúc quan trọng, TTL và nghiệp vụ phù hợp | Kết quả phụ thuộc phạm vi bộ kiểm thử và thời điểm. |

### 5.1. Xác minh gói mã hóa trước khi nạp Redis

Ví dụ sau chạy trên **máy thử phục hồi cô lập**, nơi có public key ký đáng tin cậy và private identity giải mã được cấp phép. Ba tệp đóng gói đã được tải xuống cùng một thư mục.

```bash
set -euo pipefail
umask 077

DEST=/secure/restore-input/20261129T034000Z-cache-node01
PLAIN=/secure/restore-work/dump.rdb
mkdir -p /secure/restore-work

cd "$DEST"

# Xác minh chữ ký trước, rồi xác minh hash của ciphertext.
minisign -V -p /etc/redis-restore/signing.pub -m SHA256SUMS
sha256sum -c SHA256SUMS

# Giải mã vào vùng tạm có mã hóa, giới hạn quyền truy cập.
age -d -i /etc/redis-restore/identity.txt \
  -o "$PLAIN" dump.rdb.age

# Kiểm tra cú pháp/định dạng RDB trước khi thử khởi động.
redis-check-rdb "$PLAIN"
```

Nếu bất kỳ lệnh nào thất bại, **không đưa tệp vào môi trường sản xuất**. Kiểm tra nguồn gốc, chain chữ ký, quyền giải mã, tình trạng object hoặc lấy một bản sao khác. Không tự sửa bản gốc đang lưu giữ.

Đối với AOF, hãy kiểm tra đầy đủ danh sách thành phần và manifest, dùng công cụ `redis-check-aof` phù hợp với phiên bản/bố cục AOF khi có thể, rồi thử **phát lại trong Redis cô lập**. Tùy phiên bản và cấu hình, công cụ kiểm tra một tệp AOF đơn lẻ chưa đủ chứng minh bộ AOF nhiều phần có thể nạp hoàn chỉnh. Tùy chọn sửa chữa như `redis-check-aof --fix` có thể cắt bỏ dữ liệu; chỉ đánh giá trên **bản sao thử nghiệm**, không sửa artifact gốc.

### 5.2. Thử khôi phục và đánh giá nghiệp vụ

Sau khi xác minh tệp, khởi chạy Redis thử nghiệm với phiên bản và chế độ persistence tương thích, trong container/máy ảo cô lập mạng, không kết nối vào hệ thống ứng dụng thật. Với RDB, đặt `dump.rdb` ở đúng thư mục/filename cấu hình trước khi khởi động; với AOF nhiều phần, khôi phục trọn bộ manifest và các phần theo hướng dẫn của phiên bản Redis đang sử dụng.

Kiểm tra ít nhất các khía cạnh sau:

- Redis khởi động, tải dữ liệu thành công và log không báo lỗi RDB/AOF; xác minh bản khôi phục đúng node/shard và đúng mốc.
- So sánh số khóa và lấy mẫu dữ liệu bằng `DBSIZE`, `SCAN`, `TYPE`, `HLEN`, `SCARD`, `ZCARD`, `XINFO` hoặc các phép kiểm tra phù hợp với từng kiểu dữ liệu. Không sử dụng `KEYS *` trên môi trường sản xuất đông dữ liệu.
- Kiểm tra các bản ghi nghiệp vụ quan trọng, quan hệ giữa khóa, thứ tự/điểm của Sorted Set, phần tử và consumer group của Stream khi ứng dụng phụ thuộc vào chúng.
- Kiểm tra `PTTL`/`TTL` với các khóa có hạn sử dụng. **TTL dựa trên thời điểm hết hạn thực tế**: khôi phục một bản cũ nhiều giờ/ngày sau có thể khiến một số khóa đã hết hạn và biến mất. Đây không nhất thiết là lỗi hỏng backup.
- Đo thời gian tải artifact, kiểm tra chữ ký, giải mã, khởi động và xác nhận dịch vụ. Tổng thời gian thực tế phải được so với **RTO**; độ cũ của trạng thái phục hồi phải được so với **RPO**.
- Với cluster, thử đủ các shard và luồng ứng dụng liên quan; không dùng thành công của một node làm bằng chứng cho cả cluster.

Ví dụ: hệ thống chấp nhận **RPO 15 phút** và **RTO 60 phút**. Sao lưu RDB mỗi giờ không tự đáp ứng RPO 15 phút: nếu node hỏng ngay trước lần sao lưu tiếp theo, có thể mất gần một giờ cập nhật. Cần tăng tần suất, dùng chiến lược ghi bền/incremental phù hợp hoặc điều chỉnh mục tiêu nghiệp vụ. Bản sao được giữ 90 ngày cũng không chứng minh có thể khôi phục trong 60 phút; phải đo bằng diễn tập.

## 6. Một quy trình sao lưu và phục hồi có thể vận hành

```mermaid
flowchart TD
    A["Xác định mốc RPO và node/shard"] --> B["Tạo RDB hoặc bộ AOF nhất quán"]
    B --> C["Kiểm tra thành công tại nguồn"]
    C --> D["Mã hóa có xác thực"]
    D --> E["Tính SHA-256 và ký manifest/index"]
    E --> F["Tải đến kho phân quyền và immutable"]
    F --> G["Đọc lại, đối chiếu và lưu bằng chứng"]
    G --> H["Theo lịch: tải, xác minh, giải mã"]
    H --> I["Nạp Redis cô lập, kiểm tra nghiệp vụ"]
    I --> J["Ghi RPO/RTO và cảnh báo sai lệch"]
```

Một bản ghi kết quả sao lưu nên có tối thiểu:

| Trường | Ví dụ ý nghĩa |
|---|---|
| `backup_id` và `created_at_utc` | Định danh duy nhất và mốc tạo. |
| `source`, `redis_version`, `persistence_type` | Cluster/node/shard, phiên bản Redis và loại RDB/AOF. |
| `snapshot_time` và `replication_lag` nếu dùng replica | Mốc dữ liệu thực sự có thể phục hồi, phục vụ đánh giá RPO. |
| `artifact_list`, kích thước, `sha256` | Bộ tệp và checksum cần xác minh. |
| `recipient_key_id`, `signature_key_id` | Định danh khóa, **không phải nội dung bí mật của khóa**. |
| `object_location`, `retention_until` | Nơi lưu và hạn lưu giữ. |
| `verify_status`, `last_restore_test_at` | Bằng chứng kiểm tra checksum/chữ ký và lần thử phục hồi gần nhất. |

Manifest có metadata nhạy cảm cần được phân quyền thích hợp; nếu tính xác thực của nó quan trọng, phải ký và xác minh tương tự danh sách hash. Chỉ đánh dấu một job là hoàn thành sau khi có artifact ở đích và có bằng chứng xác minh thiết yếu.

Gợi ý nhịp vận hành (điều chỉnh theo mức rủi ro):

- **Mỗi lần sao lưu**: xác minh mốc dữ liệu, checksum/chữ ký, upload, kích thước và khả năng đọc object.
- **Hằng ngày**: cảnh báo bản sao cuối quá tuổi, thiếu shard, thiếu khóa giải mã được cấp phép, checksum không khớp hoặc retention không đạt.
- **Hằng tuần**: chọn ngẫu nhiên bản sao từ kho lưu xa để giải mã, kiểm tra cấu trúc và khởi động Redis thử nghiệm.
- **Định kỳ theo yêu cầu RTO/RPO**: diễn tập khôi phục toàn bộ dịch vụ, mất một vùng lưu trữ hoặc mất quyền truy cập tài khoản backup; đo thời gian và ghi vấn đề cần khắc phục.

Khi chuẩn bị **nâng cấp Redis**, hãy lưu một mốc khôi phục độc lập trước thay đổi, ghi rõ phiên bản nguồn/đích, kiểm tra khả năng đọc định dạng RDB/AOF và thử phương án rollback. Không mặc định rằng dữ liệu được ghi bởi phiên bản mới luôn đọc được bằng phiên bản cũ. Sau nâng cấp, tiếp tục kiểm tra backup mới được tạo và phục hồi được trên phiên bản mục tiêu.

## 7. Những lỗi thiết kế thường gặp

| Cách làm sai | Hậu quả | Điều chỉnh |
|---|---|---|
| Chỉ chép `dump.rdb` vào bucket có quyền đọc rộng | Có thể lộ toàn bộ giá trị khóa Redis. | Mã hóa ở nguồn, siết quyền bucket, tách khóa giải mã. |
| Lưu `SHA256SUMS` ngay cạnh tệp rồi coi đó là chống giả mạo | Kẻ tấn công có thể thay cả hai. | Ký danh sách hash/manifest, bảo vệ khóa ký và public key tin cậy. |
| Copy một phần AOF khi rewrite đang diễn ra | Thiếu base/incremental hoặc sai manifest. | Chụp bộ tệp nhất quán, kiểm soát rewrite hoặc dùng cơ chế backup thích hợp. |
| Đánh dấu thành công ngay sau khi lệnh upload trả về | Object có thể chưa đọc được, thiếu phần hoặc không đúng hash. | Đối chiếu ở đích, định kỳ tải về xác minh. |
| Lưu bản sao và khóa giải mã trong cùng nơi với cùng quyền | Mất quyền kiểm soát một tài khoản có thể làm lộ cả dữ liệu lẫn khóa. | Phân tách vai trò, quyền hạn và vùng tin cậy. |
| Giữ 12 tháng backup nhưng làm mất khóa cũ sau 30 ngày | Bản sao còn tồn tại nhưng không giải mã được. | Giữ khả năng giải mã tương ứng với vòng đời bản sao; thử restore. |
| Chỉ kiểm tra Redis có khởi động | Dữ liệu sai, thiếu shard hoặc đã hết TTL vẫn có thể bị bỏ sót. | Kiểm tra đầy đủ dữ liệu và bất biến nghiệp vụ. |
| Dựa vào replication để chống xóa nhầm | Lỗi ghi/xóa có thể lan sang replica. | Giữ các mốc backup độc lập, có retention và cách ly. |

## 8. Bài tập áp dụng

Một ứng dụng Java dùng Redis để lưu session với TTL 24 giờ, Sorted Set cho bảng xếp hạng, và Stream để xử lý đơn hàng. Hệ thống chạy Redis Cluster ba primary, có AOF và RDB, yêu cầu RPO tối đa 30 phút, RTO 90 phút. Nhóm vận hành hiện chỉ sao lưu `dump.rdb` của một node mỗi đêm vào cùng một bucket dùng chung tài khoản admin.

Hãy đề xuất cách cải thiện. Một phương án có thể kiểm chứng là:

1. Xác định shard nào chứa dữ liệu nào, mốc chụp nhất quán từng shard và khoảng lệch thời gian chấp nhận được; thiết kế tần suất/cơ chế lưu bền đáp ứng RPO 30 phút.
2. Sao lưu đầy đủ ba primary cùng metadata cluster và cấu hình thiết yếu; nếu sao lưu AOF nhiều phần, lấy cả manifest, base và incremental tương ứng.
3. Mã hóa trước upload, ghi hash và ký index/manifest; lưu object ở kho khác miền sự cố, giới hạn quyền xóa và áp dụng immutable retention phù hợp.
4. Duy trì quyền giải mã độc lập và kiểm thử lấy bản sao từ kho xa. Restore thử cả cluster; so sánh Sorted Set, Stream/consumer group và dữ liệu đơn hàng trọng yếu. Đánh giá TTL session theo mốc thực tế.
5. Đo thời gian tải, giải mã và nạp dữ liệu so với 90 phút; tạo cảnh báo nếu bất kỳ shard nào không được sao lưu hoặc mốc mới nhất vượt quá 30 phút.

**Tiêu chí đạt:** Một người vận hành khác có thể sử dụng tài liệu, khóa được cấp hợp lệ và những artifact đã lưu để khôi phục trong môi trường cô lập; xác minh chữ ký, checksum, định dạng và dữ liệu nghiệp vụ đều thành công. Kết quả thử phải ghi nhận RPO/RTO thực đo và các khác biệt do TTL.

## Tài liệu tham khảo

- [Redis documentation — Persistence, RDB/AOF và backup](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [age — Đặc tả và cú pháp mã hóa/giải mã](https://github.com/FiloSottile/age/blob/main/doc/age.1.ronn).
- [minisign — Ký và xác minh tệp](https://github.com/jedisct1/minisign).
