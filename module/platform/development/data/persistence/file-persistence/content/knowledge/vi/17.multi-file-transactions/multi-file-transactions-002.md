# Xác định đơn vị thay đổi cần được công bố đồng thời

Một thao tác nghiệp vụ đôi khi làm thay đổi nhiều tệp. Ví dụ, xác nhận đơn hàng có thể cập nhật đơn hàng, tồn kho, sổ giao dịch và một manifest dùng để tra cứu. Nếu ứng dụng công bố từng tệp ngay sau khi ghi xong, reader có thể nhìn thấy một trạng thái pha trộn: đơn hàng đã xác nhận nhưng tồn kho chưa trừ, hoặc ledger đã ghi giao dịch nhưng đơn hàng vẫn ở trạng thái chờ.

Đơn vị thay đổi cần được công bố đồng thời là tập hợp nhỏ nhất các tệp mà reader phải quan sát như một trạng thái nhất quán. Tập hợp này thường được gọi là transaction unit, commit unit hoặc publication unit. Xác định đúng ranh giới là bước đầu tiên trước khi chọn cách ghi nguyên tử, manifest, generation, journal hay cơ chế recovery.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Việc công bố nhiều tệp phải phối hợp với ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử. Mục tiêu là để reader chỉ thấy một phiên bản hợp lệ của dữ liệu nghiệp vụ, kể cả khi process dừng giữa chừng.

Sau bài học, người học có thể:

- Xác định invariant nghiệp vụ mà một nhóm tệp cùng phải bảo vệ.
- Phân biệt dữ liệu bắt buộc đồng bộ với dữ liệu có thể cập nhật eventual hoặc tái tạo.
- Chọn transaction unit đủ nhỏ để giảm ghi thừa và tranh chấp khóa.
- Thiết kế manifest và generation bất biến để công bố nhiều tệp qua một pointer.
- Mô tả thứ tự prepare, validate, commit, publish và cleanup.
- Thiết kế reader pin một generation để tránh đọc lẫn phiên bản.
- Chọn giữa immutable generations, journal và các cách phối hợp khác.
- Xử lý crash, writer đồng thời, stale update, retention và backup.
- Kiểm thử tính nhất quán bằng fault injection và nhiều tiến trình.

## 1. Transaction unit là gì?

Transaction unit là tập hợp thay đổi phải được xem như một lần commit duy nhất. Tính nguyên tử ở đây nói về khả năng công bố trạng thái: reader thấy toàn bộ phiên bản trước hoặc toàn bộ phiên bản sau, không thấy một phần của mỗi phiên bản.

Giả sử một kho bán hàng có ba tệp:

    orders/order-42.json
    inventory/item-17.json
    ledger/entries.log

Khi xác nhận đơn hàng, ứng dụng cần:

- Đổi order-42 từ PENDING sang CONFIRMED.
- Giảm số lượng item-17.
- Ghi một entry vào ledger.

Nếu invariant là “đơn đã xác nhận thì lượng hàng phải được giữ/trừ và ledger phải có giao dịch tương ứng”, ba thay đổi thuộc cùng một transaction unit. Công bố riêng từng tệp có thể tạo trạng thái không hợp lệ.

Không phải mọi tệp được cập nhật trong cùng một request đều mặc nhiên thuộc cùng transaction unit. Ranh giới được quyết định bởi điều reader được phép quan sát và invariant phải luôn đúng, không phải bởi số dòng code hoặc việc các file nằm cùng thư mục.

## 2. Bắt đầu từ invariant, không bắt đầu từ danh sách file

Invariant là điều kiện phải đúng ở mọi trạng thái đã commit. Hãy viết chúng thành câu có thể kiểm tra.

Ví dụ:

- Mọi order CONFIRMED phải tham chiếu đến một reservation đã commit.
- Tổng debit và credit trong một ledger batch phải cân bằng.
- Manifest của một dataset phải trỏ đến các file cùng generation.
- Một configuration version chỉ được dùng với đúng credential version tương ứng.
- Index có thể chậm hơn dữ liệu gốc, nhưng phải công bố watermark cho biết nó đã xử lý đến đâu.

Sau khi xác định invariant, hỏi:

1. Reader nào dựa vào invariant này?
2. Reader có thể đọc hai tệp ở hai thời điểm khác nhau không?
3. Nếu chỉ một tệp mới được công bố, kết quả có thể sai hoặc gây hành động không thể đảo ngược không?
4. Có thể biểu diễn quan hệ bằng ID/version và chấp nhận trạng thái trung gian không?
5. Nếu một phần thất bại, có thể retry hoặc tái tạo phần còn thiếu không?

Nếu reader cần nhiều giá trị cùng phiên bản để quyết định một hành động, các giá trị đó thường phải nằm trong cùng transaction unit hoặc được đọc qua một snapshot/version chung.

## 3. Phân loại tệp theo vai trò

Phân loại tệp giúp tránh đưa mọi thứ vào một giao dịch lớn.

| Loại dữ liệu | Đặc điểm | Cách quyết định ranh giới |
| --- | --- | --- |
| Dữ liệu nguồn có invariant chung | Thay đổi một phần làm trạng thái sai | Thường phải commit cùng nhau |
| Metadata điều khiển | Xác định phiên bản hoặc tập file đang hoạt động | Thường là commit record/pointer của unit |
| Index hoặc cache dẫn xuất | Có thể dựng lại từ dữ liệu nguồn | Có thể cập nhật riêng nếu có watermark và fallback |
| Báo cáo/analytics | Có thể chấp nhận độ trễ | Thường dùng pipeline riêng |
| Audit hoặc event log | Lưu bằng chứng và thứ tự sự kiện | Phải phối hợp theo commit protocol đã định nghĩa |
| Backup/archive | Phục vụ phục hồi, không phải trạng thái live | Có chính sách snapshot và retention riêng |
| Tệp tạm | Chưa được reader coi là dữ liệu đã commit | Nằm trong vùng staging, được dọn sau recovery |

Ví dụ, thumbnail của một ảnh có thể được tạo sau khi ảnh gốc đã commit vì thumbnail có thể tái tạo. Nhưng manifest của một dataset và các file mà manifest liệt kê phải được công bố đồng bộ; nếu manifest trỏ đến file chưa tồn tại, reader không thể mở dataset.

## 4. Xác định transaction boundary bằng dependency graph

Có thể mô hình hóa mỗi tệp hoặc nhóm dữ liệu thành một node. Một cạnh biểu diễn quan hệ phụ thuộc khiến reader cần các phiên bản tương thích.

Ví dụ:

    order.json ----> reservation.json
         |                 |
         +-------> ledger.json

Nếu invariant yêu cầu cả ba node cùng chuyển trạng thái, chúng thuộc cùng commit unit. Nếu một node chỉ là cache có thể tái tạo, cạnh đó có thể được thay bằng quy tắc eventual consistency.

Quy trình thực tế:

1. Liệt kê các file được thay đổi bởi một thao tác nghiệp vụ.
2. Ghi invariant mà mỗi file tham gia bảo vệ.
3. Xác định các reader có thể đọc kết hợp nhiều file.
4. Vẽ dependency giữa các file theo cách reader sử dụng.
5. Gộp các node mà một reader cần thấy cùng phiên bản.
6. Đánh dấu các node có thể tái tạo hoặc chấp nhận trễ.
7. Kiểm tra lại các đường đi ghi khác có thể phá invariant.

Nếu dependency có chu trình, các file trong chu trình thường cần một ranh giới commit chung hoặc một protocol versioning đủ rõ để reader phát hiện và xử lý trạng thái chưa hoàn tất. Không chia chu trình thành nhiều commit độc lập nếu reader không có cách nhận biết và từ chối tổ hợp phiên bản chưa hợp lệ.

## 5. Ví dụ: đơn hàng và tồn kho

Giả sử một giao dịch mua hàng cần xác nhận order và trừ stock.

| File | Thay đổi | Invariant |
| --- | --- | --- |
| order-42.json | PENDING → CONFIRMED | Không xác nhận nếu chưa có reservation |
| item-17.json | available 8 → 5 | Không bán vượt lượng có thể cấp |
| ledger.log | Ghi debit/credit | Giao dịch xác nhận phải có dấu vết kế toán |

Nếu trang order chỉ đọc order.json, còn hệ thống fulfillment đọc cả order và inventory, hai reader có thể thấy trạng thái khác nhau. Một transaction unit có thể bao gồm cả order, inventory và ledger entry.

Một cách khác là mô hình hóa reservation như một trạng thái riêng:

- Ghi reservation ở trạng thái PREPARED.
- Xác nhận commit bằng một transaction record.
- Reader chỉ coi reservation đã commit khi tìm thấy commit marker hợp lệ.

Cách này vẫn cần protocol rõ ràng; việc chia thao tác thành nhiều file không tự tạo ra transaction.

## 6. Ví dụ: dữ liệu nguồn và search index

Một sản phẩm được cập nhật trong catalog và sau đó search index được xây dựng lại. Nếu search index có thể trễ vài giây và reader chấp nhận kết quả cũ, hai tệp không nhất thiết phải thuộc cùng transaction unit.

Tuy nhiên, index cần công bố watermark:

    catalogGeneration = 84
    indexAppliedThroughGeneration = 82

Reader biết index đang chậm hai generation và có thể:

- Chấp nhận kết quả tìm kiếm cũ theo chính sách.
- Truy vấn catalog trực tiếp để xác minh chi tiết quan trọng.
- Tạm ẩn kết quả nếu yêu cầu nghiệp vụ đòi hỏi freshness.

Nếu index và catalog phải khớp chính xác tại thời điểm publish, chúng phải được xây dựng thành cùng generation và công bố qua một manifest chung.

## 7. Transaction unit nhỏ đến mức nào?

Transaction unit quá nhỏ có thể làm reader thấy trạng thái dở dang. Transaction unit quá lớn làm tăng thời gian khóa, lượng dữ liệu phải ghi lại, xác suất xung đột và chi phí recovery.

Hãy chọn tập nhỏ nhất vẫn bảo vệ đầy đủ các invariant đồng bộ.

| Dấu hiệu | Hệ quả nếu tách riêng | Hướng xử lý |
| --- | --- | --- |
| Reader cần hai file cùng version | Có thể đọc phiên bản trộn | Gộp vào một publication unit |
| File chỉ là cache có thể dựng lại | Không làm sai dữ liệu nguồn | Cho phép cập nhật riêng |
| File thuộc tenant khác, không có invariant chung | Gộp làm tăng contention | Commit độc lập |
| Hai file có quan hệ tham chiếu nhưng tham chiếu có version | Có thể phát hành theo version nếu reader xác minh | Dùng versioned reference |
| Nhiều file được thay đổi trong một batch nhưng độc lập | Giao dịch quá lớn | Chia batch thành unit độc lập |

Đừng gom toàn bộ thư mục vào một giao dịch chỉ vì thao tác triển khai thuận tiện. Hãy gộp theo invariant và cách đọc.

## 8. Tách dữ liệu thành generation bất biến

Một kỹ thuật phù hợp với nhiều file là ghi một generation mới mà reader chưa nhìn thấy, sau đó công bố generation qua một pointer nhỏ.

Ví dụ:

    store/
      generations/
        gen-000041/
          orders.bin
          inventory.bin
          ledger.bin
          MANIFEST
        gen-000042/
          orders.bin
          inventory.bin
          ledger.bin
          MANIFEST
      CURRENT

Các file bên trong generation đã publish không bị sửa tại chỗ. Writer tạo generation mới, ghi đầy đủ các file, xác minh rồi cập nhật CURRENT. Thao tác thay CURRENT là điểm commit mà reader quan sát.

Ưu điểm:

- Không cần rename nhiều file dữ liệu cùng lúc.
- Reader có thể đọc một generation nhất quán.
- Generation cũ còn nguyên để fallback hoặc rollback.
- Recovery có thể phân biệt generation hoàn chỉnh và thư mục staging mồ côi.
- Backup có thể chụp một generation bất biến.

Đổi lại, cần dung lượng cho generation mới, cleanup có kiểm soát và một cơ chế ngăn reader đang hoạt động bị mất generation cũ.

## 9. Manifest mô tả transaction unit

Manifest là danh sách các tệp tạo nên một generation đã chuẩn bị. Nó cũng có thể là nơi lưu metadata transaction.

Ví dụ:

    transactionId: tx-2026-0042
    generation: 42
    parentGeneration: 41
    schemaVersion: 3
    files:
      - path: orders.bin
        length: 8192
        checksum: sha256:...
      - path: inventory.bin
        length: 2048
        checksum: sha256:...
      - path: ledger.bin
        length: 4096
        checksum: sha256:...

Manifest cần xác định:

- Transaction/generation ID.
- Parent generation hoặc expected current version.
- Schema version.
- Tập file tương ứng.
- Đường dẫn tương đối, kích thước và checksum từng file.
- Có thể thêm record count, logical version hoặc domain metadata.

Manifest phải được validate trước commit. Mọi đường dẫn phải là đường dẫn tương đối nằm trong generation root; từ chối absolute path, path traversal và symlink ngoài vùng cho phép. Không tin manifest chỉ vì nó nằm trong thư mục nội bộ.

Checksum nên bao phủ nội dung file. Nếu manifest được dùng như commit descriptor, bản thân manifest cũng cần checksum hoặc được xác minh bằng cơ chế integrity phù hợp.

## 10. Prepare, validate và commit

Một multi-file transaction cần phân biệt rõ giai đoạn chuẩn bị và điểm commit.

**Prepare**

- Tạo staging generation mới.
- Ghi tất cả file thuộc transaction unit.
- Force các file theo durability policy.
- Ghi manifest.
- Validate checksum, length, schema và invariant nghiệp vụ.

**Commit**

- Publish generation đã chuẩn bị vào vùng immutable.
- Cập nhật CURRENT bằng một thao tác atomic replace trên cùng filesystem.
- Force thư mục cha nếu nền tảng hỗ trợ và yêu cầu durability đòi hỏi.
- Sau khi commit được xác nhận, cho phép reader mới sử dụng generation.

**Cleanup**

- Giữ generation trước trong khoảng retention.
- Dọn staging hoặc generation orphan sau khi xác minh không được pointer nào tham chiếu.
- Xóa file cũ chỉ khi không còn reader, backup hoặc consumer cần chúng.

CURRENT là commit point trong thiết kế này. Trước khi CURRENT đổi, generation mới chưa được công bố. Sau khi CURRENT đổi thành công và đã đạt durability contract, generation mới là trạng thái live.

## 11. Tại sao không thể rename nhiều file như một thao tác nguyên tử?

Filesystem thường cung cấp atomic rename cho một directory entry trong cùng filesystem, nhưng không cung cấp một lệnh portable để thay thế đồng thời nhiều file độc lập.

Giả sử ứng dụng thực hiện:

    move(new-orders, orders)
    move(new-inventory, inventory)
    move(new-ledger, ledger)

Crash sau lệnh thứ hai có thể để orders và inventory là bản mới nhưng ledger vẫn là bản cũ. Mỗi move riêng lẻ có thể atomic, nhưng chuỗi ba move không phải một transaction.

Nếu reader có thể mở file giữa các lần move, họ cũng có thể thấy trạng thái hỗn hợp. Khóa writer không tự ngăn reader không lấy cùng khóa.

Giải pháp phổ biến là làm dữ liệu generation bất biến và chỉ thay một pointer nhỏ. Khi pointer là entry duy nhất được thay atomic, reader mới thấy toàn bộ generation cũ hoặc toàn bộ generation mới.

## 12. Reader phải pin một generation

Reader không nên đọc CURRENT riêng trước mỗi file. Nếu CURRENT thay đổi giữa hai lần đọc, reader có thể lấy orders từ generation 41 và inventory từ generation 42.

Quy trình đúng:

1. Đọc CURRENT một lần.
2. Lấy generation ID.
3. Mở manifest của generation đó.
4. Xác minh manifest và các file cần đọc.
5. Đọc tất cả dữ liệu qua cùng generation root.
6. Kết thúc đọc rồi mới bỏ pin generation.

Ví dụ:

    String generation = readCurrentOnce(storeRoot);
    Path generationRoot = storeRoot
        .resolve("generations")
        .resolve(validateGenerationId(generation));

    Manifest manifest = readAndValidateManifest(generationRoot);
    Order order = readOrder(generationRoot, manifest, orderId);
    Inventory inventory =
        readInventory(generationRoot, manifest, itemId);

Không gọi lại readCurrentOnce() ở giữa transaction read. Generation ID phải được validate và manifest phải giới hạn mọi file path vào generation root.

## 13. Bảo vệ generation khỏi cleanup khi reader đang dùng

Sau khi CURRENT chuyển từ generation 41 sang 42, reader cũ có thể vẫn đang đọc generation 41. Nếu cleanup xóa ngay generation 41, lần mở file tiếp theo của reader đó có thể thất bại.

Một số lựa chọn:

- Giữ lại một số generation gần nhất.
- Dùng shared lock hoặc reader lease trên generation.
- Ghi reader pin có thời hạn và heartbeat.
- Dùng reference count nếu toàn bộ reader cùng nằm trong một process.
- Chỉ cleanup khi biết không còn reader và không còn backup/replica cần generation.

Giữ lại hai hoặc ba generation là một chính sách đơn giản nhưng không tự bảo đảm an toàn nếu reader có thể chạy rất lâu. Cần chọn retention dựa trên thời gian đọc tối đa và cách hệ thống xác định reader còn hoạt động.

## 14. Khóa writer và ngăn stale update

Hai writer có thể cùng đọc CURRENT = 41, rồi mỗi writer tạo generation riêng. Nếu không phối hợp, writer thứ hai có thể ghi đè pointer do writer thứ nhất vừa publish.

Một giao thức writer nên:

1. Lấy khóa trong JVM cho store.
2. Lấy FileLock trên lock file ổn định.
3. Đọc lại CURRENT sau khi đã có khóa.
4. So sánh current generation với expected parent generation.
5. Nếu không khớp, abort/rebase hoặc tính lại thay đổi.
6. Prepare và validate generation mới.
7. Publish pointer.
8. Nhả khóa.

Việc đọc lại CURRENT dưới khóa ngăn writer publish dựa trên một parent đã lỗi thời. Nếu có nhiều máy trên filesystem mạng, semantics của FileLock phải được kiểm thử; với yêu cầu fencing mạnh, cần thêm epoch/token được kiểm tra tại nơi ghi hoặc dùng dịch vụ điều phối.

Khóa writer không thay thế kiểm tra version. Một writer có thể giữ khóa sau khi tính toán dữ liệu dựa trên snapshot cũ; so sánh expected generation vẫn cần thiết.

## 15. Thứ tự durability và commit record

Atomic visibility và durability là hai thuộc tính khác nhau:

- Atomic visibility: reader không thấy một phần của transaction unit.
- Durability: sau khi commit được xác nhận, dữ liệu vẫn còn sau crash hoặc mất điện trong phạm vi bảo đảm của storage stack.

Thứ tự ghi cần bảo đảm:

1. Ghi từng file generation.
2. Force từng file theo yêu cầu.
3. Ghi và force manifest.
4. Publish generation directory hoặc đánh dấu generation ready.
5. Force metadata thư mục nếu có thể.
6. Ghi CURRENT.tmp và force file đó.
7. Atomic replace CURRENT.
8. Force thư mục chứa CURRENT nếu nền tảng/provider hỗ trợ.
9. Chỉ sau đó mới xóa dữ liệu cũ theo retention.

Java FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của file theo provider. Nó không tự bảo đảm directory entry của file mới hoặc rename đã bền vững trên mọi hệ điều hành. Java cũng không cung cấp một API portable để fsync thư mục trên tất cả provider. Nếu durability sau mất điện là yêu cầu bắt buộc, cần xác minh adapter theo hệ điều hành/filesystem triển khai.

Không báo transaction committed chỉ vì Files.move() trả về thành công nếu hệ thống còn yêu cầu force metadata thư mục mà chưa thực hiện được. Hãy định nghĩa rõ durability contract của sản phẩm.

## 16. Crash recovery theo trạng thái transaction

Với immutable generation và CURRENT pointer, recovery tương đối đơn giản:

| Điểm crash | Trạng thái có thể còn | Hành động |
| --- | --- | --- |
| Trong lúc ghi file staging | Generation staging dở | Bỏ qua hoặc dọn sau kiểm tra |
| Sau khi ghi file, trước manifest | Staging thiếu manifest | Không công bố |
| Sau manifest, trước validate | Generation có thể chưa hợp lệ | Validate lại; chưa được reader dùng |
| Sau validate, trước publish generation | Staging hoàn chỉnh | Có thể publish lại theo policy hoặc bỏ |
| Sau publish generation, trước CURRENT | Generation orphan | CURRENT cũ vẫn là live |
| Trong lúc ghi CURRENT.tmp | Pointer tạm dở | Dùng CURRENT cũ |
| Sau atomic replace CURRENT | Pointer mới | Validate generation mới rồi dùng |
| Sau commit, trước cleanup | Generation cũ còn | Giữ lại; cleanup sau |

Khi khởi động, đọc CURRENT và xác minh generation được trỏ tới. Nếu pointer hoặc generation không hợp lệ, dùng recovery policy đã định nghĩa: kiểm tra pointer backup, journal hoặc generation trước có đủ log để phục hồi. Không tự chọn generation có số lớn nhất chỉ vì tên của nó lớn hơn; generation đó có thể chưa từng được commit.

Generation có thể tồn tại mà chưa commit. Chỉ pointer hoặc commit record hợp lệ mới xác định trạng thái live.

## 17. Journal cho trường hợp phải cập nhật file tại chỗ

Không phải hệ thống nào cũng có thể chuyển sang immutable generations. Khi tên file phải ổn định hoặc dữ liệu quá lớn để copy toàn bộ, có thể dùng journal.

Journal ghi ý định và tiến trình transaction:

    BEGIN tx-42 expectedVersion=41
    PREPARE tx-42 file=orders.bin temp=orders.tx42
    PREPARE tx-42 file=inventory.bin temp=inventory.tx42
    PREPARE tx-42 file=ledger.bin temp=ledger.tx42
    COMMIT tx-42 newVersion=42

Recovery đọc journal để quyết định:

- Transaction chưa có COMMIT: rollback hoặc bỏ các file tạm.
- Transaction có COMMIT: hoàn tất redo/publish các file còn thiếu.
- Transaction có record hỏng hoặc trạng thái không rõ: dừng và yêu cầu recovery có kiểm soát.

Một journal chỉ ghi “đã bắt đầu” không đủ để rollback. Nếu cập nhật in-place, cần before-image hoặc undo log; nếu redo, cần dữ liệu mới đủ để hoàn tất. Journal record cũng phải có length, checksum, sequence và commit marker bền vững.

### 17.1. Journal commit không tự làm reader atomic

Nếu writer thay từng file tại chỗ sau COMMIT, reader không lấy khóa có thể thấy một phần file đã thay và một phần chưa thay. Reader phải:

- Lấy cùng khóa đọc trong suốt transaction; hoặc
- Đọc version/commit marker trước và sau rồi retry nếu thay đổi; hoặc
- Dùng generation/pointer để reader chỉ mở một phiên bản.

Journal giải quyết recovery cho writer, nhưng visibility cho reader vẫn cần một giao thức riêng.

## 18. Giao dịch xuyên nhiều filesystem hoặc dịch vụ

Atomic move thường chỉ được bảo đảm trong cùng filesystem/provider theo điều kiện của nó. Nếu transaction unit gồm file ở hai volume, hai mount hoặc một thư mục local và một share mạng, không có một pointer rename chung bảo đảm công bố nguyên tử cho tất cả.

Các hướng thiết kế:

- Đưa tất cả dữ liệu thuộc một commit unit vào cùng storage domain.
- Dùng một manifest trung tâm làm commit record và để reader xác minh mọi object đã sẵn sàng.
- Dùng coordinator/transaction service nếu cần atomicity xuyên nhiều storage.
- Dùng saga/outbox nếu nghiệp vụ cho phép các bước độc lập, có retry và compensation.
- Chấp nhận eventual consistency có watermark nếu reader có thể xử lý độ trễ.

Không gọi một quy trình ghi tuần tự qua hai volume là atomic transaction. Hãy mô tả rõ failure mode và cách reader xử lý partial completion.

## 19. Ví dụ Java: ghi file generation và publish CURRENT

Ví dụ dưới đây minh họa ý tưởng; các hàm serialize, validate, forceDirectory và lock được tách thành helper theo nền tảng. Tất cả staging và generation cần nằm trên cùng filesystem.

    Path generations = root.resolve("generations");
    String txId = UUID.randomUUID().toString();
    String generationId = "gen-" + txId;
    Path staging = generations.resolve(generationId + ".tmp");
    Path ready = generations.resolve(generationId);

    Files.createDirectory(staging);

    writeAndForce(staging.resolve("orders.bin"), ordersBytes);
    writeAndForce(staging.resolve("inventory.bin"), inventoryBytes);
    writeAndForce(staging.resolve("ledger.bin"), ledgerBytes);
    writeAndForce(staging.resolve("MANIFEST"), manifestBytes);

    validateGeneration(staging);
    Files.move(staging, ready, StandardCopyOption.ATOMIC_MOVE);

    Path currentTemp = root.resolve("CURRENT." + txId + ".tmp");
    writeAndForce(currentTemp, generationId.getBytes(UTF_8));
    Files.move(
        currentTemp,
        root.resolve("CURRENT"),
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );

Nếu provider không hỗ trợ ATOMIC_MOVE, không âm thầm thay bằng move thường rồi tuyên bố transaction atomic. Dừng publish hoặc chuyển sang protocol recovery khác đã được thiết kế và kiểm thử. Khi CURRENT đã tồn tại, semantics thay thế target cùng ATOMIC_MOVE còn phụ thuộc provider; phải kiểm thử đúng thao tác replace trên filesystem triển khai, không chỉ kiểm tra move đến một target chưa tồn tại. Nếu provider không thể thay pointer hiện hành một cách nguyên tử, dùng pointer slot/version khác hoặc journal commit đã được thiết kế. Trong triển khai thực tế, cần đồng bộ directory entry ở các bước cần thiết theo durability contract.

### 19.1. Helper ghi file

    static void writeAndForce(Path path, byte[] bytes)
            throws IOException {
        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }
    }

CREATE_NEW ngăn ghi đè file đã tồn tại. Nếu cần ghi lại, tạo một transaction ID mới thay vì sửa file generation đã công bố. Mã production còn phải giới hạn kích thước, xử lý lỗi partial write, validate manifest và áp dụng lock/version check.

## 20. Kiểm thử ranh giới transaction

Kiểm thử cần chứng minh reader chỉ thấy trạng thái cũ hoặc mới, và mọi trạng thái được commit đều thỏa invariant.

| Kiểm thử | Cách làm | Kết quả mong đợi |
| --- | --- | --- |
| Crash giữa các file | Dừng process sau khi ghi từng file staging | CURRENT vẫn trỏ generation cũ |
| Crash trước manifest | Để staging thiếu manifest | Reader không mở staging |
| Checksum sai | Sửa một byte trong file hoặc manifest | Validate thất bại, không commit |
| Crash trước CURRENT replace | Generation mới đã sẵn sàng | Reader vẫn thấy generation cũ |
| Crash sau CURRENT replace | Pointer mới đã được publish | Reader thấy toàn bộ generation mới |
| Hai writer đồng thời | Cùng đọc một parent generation | Một writer commit; writer stale phải abort/rebase |
| Reader đang đọc | Publish generation mới trong lúc reader giữ generation cũ | Reader hoàn tất trên generation cũ |
| Cleanup sớm | Cố xóa generation đang được reader pin | Cleanup bị hoãn hoặc reader vẫn an toàn |
| Atomic move không hỗ trợ | Dùng provider không hỗ trợ ATOMIC_MOVE | Publish thất bại có kiểm soát |
| Hai filesystem | Đặt staging và target ở volume khác nhau | Không giả định atomic move |

### 20.1. Kiểm tra invariant bằng reader thực

Viết một reader probe liên tục đọc CURRENT, manifest và tất cả file của generation. Trong lúc đó, chạy writer nhiều lần và chèn fault injection ở từng bước. Reader chỉ được trả về:

- Generation cũ hoàn chỉnh; hoặc
- Generation mới hoàn chỉnh.

Không được trả về một tổ hợp file có generation hoặc checksum không khớp. Probe cần đọc CURRENT một lần cho mỗi lần đọc transaction, không đọc lại pointer cho từng file.

### 20.2. Kiểm thử process độc lập

Chạy ít nhất hai JVM riêng biệt để kiểm tra FileLock và version check. Thread test trong một JVM không đủ chứng minh phối hợp liên tiến trình. Nếu triển khai trên NFS hoặc SMB, lặp lại test trên đúng share và mount options thực tế.

## 21. Quan sát và vận hành

Ghi nhận các metric giúp phát hiện transaction unit quá lớn hoặc publication bị kẹt:

- Transaction ID và generation hiện hành.
- Parent generation và expected version.
- Số file, tổng byte và thời gian prepare.
- Thời gian validate, force và publish.
- Số lần retry do stale writer.
- Số generation orphan và staging còn sót.
- Số reader đang pin generation cũ.
- Dung lượng generation được giữ theo retention.
- Số lần recovery, rollback hoặc fallback.

Log ứng dụng nên ghi các mốc BEGIN, PREPARED, VALIDATED, COMMITTED và CLEANED cùng transaction ID. Không ghi nhãn COMMITTED trước commit point thực tế.

## 22. Checklist chọn đơn vị thay đổi

- [ ] Liệt kê các invariant nghiệp vụ phải đúng sau commit.
- [ ] Xác định reader nào cần quan sát nhiều tệp cùng phiên bản.
- [ ] Phân loại dữ liệu nguồn, metadata điều khiển, cache và dữ liệu có thể tái tạo.
- [ ] Vẽ dependency giữa các file theo cách reader sử dụng.
- [ ] Chọn tập nhỏ nhất bảo vệ invariant đồng bộ.
- [ ] Định nghĩa transaction ID, generation và parent version.
- [ ] Dùng manifest để mô tả đầy đủ tập file và checksum.
- [ ] Ghi dữ liệu vào staging hoặc immutable generation.
- [ ] Validate toàn bộ trước khi publish.
- [ ] Chọn một commit point duy nhất mà reader có thể quan sát.
- [ ] Reader pin generation một lần cho toàn bộ lượt đọc.
- [ ] Writer khóa và kiểm tra expected generation trước commit.
- [ ] Xác định durability contract cho file, rename và directory metadata.
- [ ] Chỉ cleanup generation cũ khi reader/backup/consumer không còn cần.
- [ ] Có recovery cho từng điểm crash và kiểm thử bằng process độc lập.
- [ ] Nếu transaction xuyên filesystem, dùng coordinator hoặc chấp nhận consistency model khác một cách rõ ràng.

Đơn vị thay đổi cần được công bố đồng thời được xác định bởi invariant và cách reader quan sát dữ liệu. Khi transaction unit đủ nhỏ, manifest mô tả chính xác các file, generation được chuẩn bị và xác minh trước commit, và reader pin một phiên bản duy nhất, ứng dụng có thể công bố thay đổi nhiều tệp mà không để lộ trạng thái pha trộn khi process gặp sự cố.
