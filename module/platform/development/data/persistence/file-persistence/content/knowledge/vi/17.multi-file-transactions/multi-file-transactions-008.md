# Phát hiện giao dịch chưa hoàn tất sau khi khởi động lại

Khi một nghiệp vụ cần cập nhật nhiều tệp, một lần ghi có thể hoàn tất trong khi lần ghi tiếp theo chưa bắt đầu hoặc mới ghi được một phần. Nếu tiến trình bị dừng giữa chừng, thư mục dữ liệu có thể chứa nhiều phiên bản không đồng nhất: một tệp đã mang dữ liệu mới, tệp khác vẫn mang dữ liệu cũ, một số tệp tạm còn sót và metadata giao dịch chưa được cập nhật.

Khi khởi động lại, ứng dụng không thể chỉ kiểm tra xem các tệp có tồn tại hay không rồi tiếp tục. Nó cần xác định giao dịch nào đã bắt đầu, giao dịch nào đã chuẩn bị đủ dữ liệu, giao dịch nào đã commit và giao dịch nào còn dang dở. Việc phát hiện phải dựa trên **metadata giao dịch có cấu trúc, trạng thái commit, checksum và quy tắc phục hồi xác định**.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Với giao dịch nhiều tệp, cần phối hợp journal hoặc manifest, ghi tệp tạm, đồng bộ dữ liệu, khóa, xác minh và phục hồi sau crash. Mục tiêu là để lần khởi động tiếp theo phân biệt được dữ liệu đã commit với dữ liệu chỉ mới được ghi một phần.

## 1. Vì sao giao dịch nhiều tệp cần phát hiện trạng thái sau restart?

Giả sử một thao tác cập nhật hồ sơ người dùng cần thay đổi ba tệp:

- user.dat lưu thông tin hồ sơ.
- permissions.dat lưu quyền truy cập.
- index.dat lưu ánh xạ ID tới vị trí hoặc phiên bản.

Nếu ứng dụng ghi lần lượt từng tệp, một sự cố có thể xảy ra sau khi user.dat đã được cập nhật nhưng trước khi permissions.dat và index.dat hoàn tất.

~~~text
Trạng thái trước giao dịch:
  user.dat        = phiên bản 41
  permissions.dat = phiên bản 41
  index.dat       = phiên bản 41

Tiến trình ghi:
  user.dat        = phiên bản 42  ✓
  permissions.dat = đang ghi      ...
  index.dat       = chưa ghi

Crash / mất điện

Trạng thái khi khởi động lại:
  user.dat        = có thể là phiên bản 42
  permissions.dat = cũ hoặc ghi dở
  index.dat       = phiên bản 41
~~~

Từng thao tác thay thế một tệp có thể được thiết kế nguyên tử, nhưng ba lần thay thế không tự trở thành một giao dịch nguyên tử. Nếu reader mở trực tiếp từng đường dẫn, nó có thể nhìn thấy một tổ hợp phiên bản chưa từng là trạng thái hợp lệ của nghiệp vụ.

Ứng dụng cần một quy tắc trả lời ba câu hỏi:

1. Giao dịch đã được bắt đầu hay chưa?
2. Tất cả dữ liệu cần thiết đã được ghi và xác minh hay chưa?
3. Có bằng chứng bền vững rằng giao dịch đã commit hay chưa?

Sau khi trả lời, startup recovery mới quyết định tiếp tục, rollback phần staging, dựng lại metadata hoặc dừng để điều tra.

## 2. Phân biệt file tồn tại, file hợp lệ và giao dịch đã commit

Ba khái niệm này không tương đương:

- **File tồn tại:** đường dẫn có thể được mở hoặc metadata cho biết có một mục tên.
- **File hợp lệ:** nội dung vượt qua kiểm tra định dạng, version, độ dài, checksum và bất biến nghiệp vụ.
- **Giao dịch đã commit:** giao thức giao dịch đã ghi nhận điểm commit theo quy tắc đã định nghĩa và có thể phục hồi trạng thái đó sau restart.

Một tệp tạm có thể tồn tại và có checksum đúng nhưng chưa thuộc một giao dịch đã commit. Ngược lại, một commit record có thể đã được ghi nhưng một tệp dữ liệu được tham chiếu bị mất hoặc hỏng do lỗi thiết bị; đây là tình trạng corruption cần phục hồi, không phải giao dịch chưa commit để xóa đi.

Không dùng timestamp của file làm bằng chứng duy nhất. Đồng hồ có thể thay đổi, độ phân giải timestamp khác nhau và thao tác copy/restore có thể giữ hoặc thay đổi thời gian. Cũng không dùng việc một thư mục không còn file .tmp làm bằng chứng mọi giao dịch đã hoàn tất.

## 3. Metadata giao dịch cần lưu những gì?

Mỗi giao dịch cần một mã định danh duy nhất và metadata đủ để xác định tập dữ liệu mà giao dịch sở hữu.

Một mô tả giao dịch có thể gồm:

| Trường | Mục đích |
|---|---|
| transactionId | Nhận diện giao dịch và xử lý retry idempotent |
| formatVersion | Xác định cấu trúc metadata |
| sequence / generation | Xác định thứ tự commit |
| operationType | Loại nghiệp vụ hoặc nhóm cập nhật |
| expectedBaseGeneration | Phiên bản nền mà giao dịch đọc để tránh lost update |
| artifact list | Danh sách tệp dữ liệu thuộc giao dịch |
| relativePath | Đường dẫn tương đối đã được chuẩn hóa trong kho |
| length | Kích thước mong đợi của từng artifact |
| checksum | Kiểm tra nội dung artifact |
| state | Trạng thái BEGIN, PREPARED, COMMITTED hoặc ABORTED |
| createdAt | Thời gian phục vụ chẩn đoán, không phải bằng chứng commit |
| checksum metadata | Phát hiện metadata giao dịch bị cắt hoặc hỏng |

Không lưu đường dẫn tuyệt đối tùy ý do caller cung cấp vào manifest. Dùng ID hoặc đường dẫn tương đối theo quy ước, kiểm tra không thoát khỏi thư mục gốc và từ chối thành phần đường dẫn bất hợp lệ. Nếu metadata bị sửa để trỏ ra ngoài kho dữ liệu, recovery có thể đọc hoặc xóa nhầm tệp.

Ví dụ biểu diễn metadata ở mức khái niệm:

~~~text
transactionId: TX-2026-0042
generation: 42
baseGeneration: 41
state: PREPARED
artifacts:
  - path: objects/user-42.dat
    length: 812
    checksum: 9f...
  - path: objects/permissions-42.dat
    length: 256
    checksum: a1...
  - path: objects/index-42.dat
    length: 128
    checksum: 3c...
~~~

Đây chỉ là ví dụ minh họa schema. Định dạng thực tế có thể là binary frame, JSON, CBOR hoặc một định dạng do ứng dụng định nghĩa. Dù chọn định dạng nào, metadata phải có version, giới hạn kích thước, checksum và quy tắc parse chặt chẽ.

## 4. Chọn một nguồn sự thật cho trạng thái giao dịch

Nếu trạng thái được ghi vào nhiều nơi mà không có thứ tự commit rõ ràng, chính metadata phục hồi cũng có thể trở nên mâu thuẫn. Cần chọn một nguồn sự thật duy nhất:

- **Write-ahead journal:** trạng thái giao dịch được ghi nối tiếp vào journal; recovery đọc journal để tái dựng trạng thái.
- **Commit manifest bất biến:** mỗi giao dịch hoặc generation có một manifest hoàn chỉnh; sự tồn tại và tính hợp lệ của manifest theo giao thức là bằng chứng commit.
- **Một manifest gốc trỏ tới snapshot:** reader đọc một manifest đã commit để tìm toàn bộ artifact của snapshot.

Với kho tệp, một cách dễ kiểm soát là dùng journal cho trạng thái giao dịch và các artifact bất biến theo generation. Journal là nguồn sự thật về commit; manifest snapshot được tạo hoặc cập nhật như một chỉ mục để reader tìm đúng tập tệp.

Không nên duy trì hai nguồn sự thật độc lập rồi hy vọng chúng luôn cập nhật cùng lúc. Ví dụ, nếu journal nói COMMITTED nhưng một cờ trong từng tệp nói PREPARED, phải có quy tắc rõ nguồn nào thắng và cách sửa nguồn còn lại.

## 5. Mô hình trạng thái giao dịch

Một state machine đơn giản:

~~~text
                 BEGIN
                   |
                   v
              PREPARING
                   |
          Tất cả artifact đã
          ghi và xác minh?
              /       \
            Không      Có
             |         |
             v         v
           ABORT    PREPARED
                       |
                Commit record
                được force?
                   /     \
                 Không    Có
                  |       |
                  v       v
               ABORT   COMMITTED
                           |
                    Rebuild/Publish
                    manifest đọc
~~~

Các trạng thái nên có ý nghĩa cụ thể:

| Trạng thái | Ý nghĩa | Quyết định sau restart |
|---|---|---|
| BEGIN | Giao dịch đã được đăng ký | Chưa được xem là commit |
| PREPARING | Artifact đang được tạo | Kiểm tra staging và xử lý như giao dịch chưa hoàn tất |
| PREPARED | Tất cả artifact đã ghi, force và xác minh | Chưa commit; áp dụng chính sách abort hoặc tiếp tục nếu có commit intent |
| COMMITTED | Điểm commit đã được ghi bền vững theo giao thức | Phải giữ và phục hồi trạng thái mới |
| ABORTED | Giao dịch bị hủy theo giao thức | Dọn staging sau khi xác nhận an toàn |

Không chuyển PREPARED thành COMMITTED chỉ vì mọi tệp tạm đều hợp lệ. PREPARED nói rằng dữ liệu đã sẵn sàng; COMMITTED nói rằng nghiệp vụ đã quyết định công bố nó.

Nếu hệ thống cần tự động roll-forward một giao dịch sau khi crash, phải ghi một trạng thái COMMIT_INTENT bền vững trước khi bắt đầu các thao tác publish có thể bị gián đoạn. Recovery có thể tiếp tục đúng quyết định đó. Nếu không có commit intent, chính sách đơn giản và an toàn là coi PREPARED chưa commit và bỏ staging.

## 6. Giao thức ghi nhiều tệp có thể phục hồi

Một giao thức dựa trên journal và artifact bất biến có thể thực hiện theo thứ tự:

1. Lấy khóa giao dịch hoặc khóa kho để chỉ một writer điều phối commit.
2. Đọc generation hiện tại và kiểm tra expectedBaseGeneration.
3. Ghi record BEGIN vào journal và force journal.
4. Tạo các artifact dưới tên duy nhất chứa transaction ID hoặc generation.
5. Ghi đủ byte từng artifact, gọi force(true), đóng và xác minh checksum.
6. Bảo đảm tên các artifact đã được công bố trong thư mục staging/objects theo yêu cầu đồng bộ metadata của nền tảng.
7. Ghi record PREPARED chứa danh sách artifact, kích thước và checksum; force journal.
8. Ghi record COMMIT chứa transaction ID và generation; force journal.
9. Cập nhật manifest/current pointer bằng một lần thay thế nguyên tử nếu provider hỗ trợ.
10. Đồng bộ metadata thư mục nếu cần để xác nhận độ bền của tên manifest.
11. Trả xác nhận cho caller theo mức độ bền đã chọn.
12. Dọn các artifact không còn được tham chiếu ở một bước riêng sau khi retention cho phép.

Trong mô hình này, record COMMIT đã được force là **điểm quyết định commit**: từ đó giao dịch không được abort. CURRENT là **điểm công bố snapshot cho reader**. Nếu crash sau bước 8 nhưng trước bước 9, giao dịch đã commit nhưng reader vẫn có thể đang thấy generation cũ. Startup recovery phải dựng lại hoặc cập nhật manifest/current từ journal trước khi mở kho cho request bình thường. Writer giữ khóa trong toàn bộ khoảng này và chỉ trả xác nhận sau khi đạt mức công bố đã cam kết. Reader chỉ đọc một manifest hoàn chỉnh, không tự ghép từng đường dẫn hiện tại.

Nếu nền tảng không cung cấp cách đồng bộ metadata thư mục cần thiết qua API Java di động, phải giới hạn cam kết theo môi trường được hỗ trợ và kiểm thử riêng. Không khẳng định force trên file dữ liệu tự bảo đảm tên file mới hoặc rename đã bền vững trên mọi filesystem.

## 7. Vì sao dùng artifact bất biến và manifest snapshot?

Nếu ứng dụng ghi đè trực tiếp ba tệp user.dat, permissions.dat và index.dat theo thứ tự, reader có thể thấy một phần phiên bản mới. Dùng tên bất biến theo generation giúp tách dữ liệu khỏi thời điểm công bố:

~~~text
store/
  journal/
    transactions.log
  objects/
    user-g42.dat
    permissions-g42.dat
    index-g42.dat
  manifests/
    snapshot-g41.manifest
    snapshot-g42.manifest
  CURRENT
~~~

Manifest snapshot chứa danh sách artifact tạo nên một trạng thái nhất quán. Ví dụ snapshot-g42.manifest trỏ tới cả ba tệp generation 42.

Quy trình publish:

1. Ghi và force tất cả artifact generation 42.
2. Xác minh artifact.
3. Ghi manifest generation 42 vào tệp tạm.
4. Force tệp manifest tạm.
5. Di chuyển manifest sang tên bất biến snapshot-g42.manifest.
6. Ghi COMMIT trong journal theo thứ tự giao thức.
7. Thay CURRENT bằng một tệp tạm chứa tên manifest đã commit.
8. Force và move CURRENT theo khả năng provider.
9. Reader mở CURRENT một lần, đọc tên manifest, sau đó đọc đúng các artifact mà manifest chỉ định.

Thứ tự commit và manifest phải thống nhất với nguồn sự thật đã chọn. Nếu journal là nguồn sự thật, COMMIT phải được force trước khi CURRENT công bố generation mới. Nếu crash giữa hai bước, recovery sẽ dựng lại CURRENT. Nếu manifest commit là nguồn sự thật, không cần một journal độc lập tuyên bố cùng trạng thái; tránh hai điểm commit cạnh tranh.

Trong cách dùng journal làm nguồn sự thật, manifest bất biến cần chứa đủ thông tin để dựng lại CURRENT và có thể được tạo lại từ PREPARED nếu tên manifest bị mất trước khi bước đồng bộ metadata thư mục hoàn tất. Không ack giao dịch ở mức yêu cầu bền vững cao hơn trước khi các artifact và metadata tên tệp cần thiết đã đạt mức đồng bộ được hỗ trợ trên nền tảng.

Không ghi đè các artifact của generation cũ khi reader có thể còn đang sử dụng. Giữ generation cũ theo chính sách retention và chỉ dọn khi không còn reader hoặc backup cần nó.

## 8. Journal cần có framing và checksum

Journal cũng là một tệp có thể bị cắt giữa lần ghi. Không lưu mỗi trạng thái bằng một dòng văn bản tùy ý rồi giả định dòng cuối luôn hoàn chỉnh.

Một journal frame có thể gồm:

~~~text
+----------+---------+----------+--------------+----------+
| Magic    | Version | Length   | Transaction  | Payload  |
+----------+---------+----------+--------------+----------+
| 4 bytes  | 2 bytes | 4 bytes  | ID / sequence| N bytes  |
+----------+---------+----------+--------------+----------+
| Type     | Checksum                                      |
+----------+----------------------------------------------+
~~~

Mỗi frame cần có:

- Loại record: BEGIN, PREPARED, COMMIT hoặc ABORT.
- Transaction ID.
- Sequence tăng đơn điệu.
- Payload có schema version.
- Length giới hạn.
- Checksum để phát hiện record bị cắt hoặc thay đổi.

Khi quét journal, chỉ chấp nhận frame hoàn chỉnh có checksum hợp lệ. Nếu EOF nằm giữa frame cuối, có thể xác định tail chưa hoàn chỉnh. Nếu checksum sai ở giữa journal, cần xem là corruption nghiêm trọng và dừng recovery hoặc chuyển sang backup; không tự cắt mọi dữ liệu phía sau.

Nếu append COMMIT rồi force gặp lỗi, trạng thái có thể là UNKNOWN. Không trả thành công; khi khởi động lại phải quét journal và xác định COMMIT frame có tồn tại đầy đủ, hợp lệ hay không. Caller retry bằng cùng transaction ID để tránh tạo giao dịch trùng.

## 9. Quy tắc xác định giao dịch chưa hoàn tất sau restart

Sau khi lấy khóa độc quyền, recovery đọc journal từ đầu hoặc từ checkpoint đã xác minh, rồi dựng state machine cho từng transaction ID.

| Bằng chứng trong journal | Artifact | Phân loại | Hành động |
|---|---|---|---|
| Không có BEGIN | Có tệp tạm không được tham chiếu | Orphan staging | Cách ly hoặc dọn theo quy tắc sở hữu |
| BEGIN, không có PREPARED | Thiếu hoặc có một phần artifact | Incomplete preparation | ABORT và dọn staging sau khi ghi nhận |
| PREPARED, không có COMMIT | Tất cả artifact hợp lệ | Prepared but uncommitted | Abort hoặc chờ quyết định theo chính sách; không tự coi là commit |
| COMMIT hợp lệ | Tất cả artifact hợp lệ | Committed | Giữ dữ liệu, rebuild manifest/index nếu cần |
| COMMIT hợp lệ | Artifact thiếu hoặc checksum sai | Committed data corruption | Dừng phục vụ phần dữ liệu liên quan, phục hồi từ backup hoặc replica |
| ABORT hợp lệ | Còn staging | Aborted with leftovers | Dọn staging an toàn |
| COMMIT/ABORT bị cắt ở tail | Artifact có thể đã tồn tại | Commit outcome chưa xác định | Quét tới frame hợp lệ cuối, xác định transaction chưa có commit hợp lệ |
| Journal lỗi ở giữa | Bất kỳ | Journal corruption | Dừng tự động phục hồi và yêu cầu xử lý có kiểm soát |

Bảng này giả định journal là nguồn sự thật. Nếu thiết kế chọn commit manifest làm nguồn sự thật, hãy thay quy tắc tương ứng bằng việc kiểm tra manifest commit và các artifact được tham chiếu.

## 10. Trình tự startup recovery

Recovery cần chạy trước khi mở kho cho request ghi mới. Một trình tự điển hình:

1. Mở kho và lấy khóa độc quyền startup/recovery.
2. Xác minh thư mục gốc, quyền truy cập và các file cấu hình lưu trữ.
3. Đọc checkpoint journal nếu có và xác minh checksum, generation.
4. Quét phần journal sau checkpoint theo sequence.
5. Dựng state machine cho từng transaction ID.
6. Xác minh artifact của mọi transaction COMMITTED.
7. Phân loại transaction chưa commit và staging mồ côi.
8. Roll-forward các cập nhật dẫn xuất từ COMMIT, chẳng hạn CURRENT hoặc index.
9. Abort và dọn staging của giao dịch chưa commit theo chính sách.
10. Ghi checkpoint mới nếu giao thức hỗ trợ.
11. Force các thay đổi recovery cần bền vững.
12. Nhả khóa và mới cho phép request bình thường.

Không để writer mới chạy đồng thời với recovery nếu chúng cùng thay đổi journal, manifest hoặc generation. Nếu startup có nhiều instance, khóa recovery phải là khóa liên tiến trình ổn định để chỉ một tiến trình thực hiện.

## 11. Pseudocode cho replay journal

Đoạn mã dưới đây mô tả cách phân loại trạng thái sau khi journal đã được parse thành các record hợp lệ. Phần đọc frame, checksum và quản lý khóa cần được triển khai riêng.

~~~java
enum TxState {
    BEGUN,
    PREPARED,
    COMMITTED,
    ABORTED
}

final class TxProgress {
    TxState state;
    PreparedDescriptor prepared;
    long lastSequence;
}

static Map<String, TxProgress> replay(List<JournalRecord> records) {
    Map<String, TxProgress> transactions = new HashMap<>();

    for (JournalRecord record : records) {
        TxProgress tx = transactions.computeIfAbsent(
            record.transactionId(),
            ignored -> new TxProgress()
        );

        switch (record.type()) {
            case BEGIN -> {
                if (tx.state != null) {
                    throw new IllegalStateException("BEGIN trùng");
                }
                tx.state = TxState.BEGUN;
            }
            case PREPARED -> {
                requireState(tx, TxState.BEGUN);
                tx.prepared = record.preparedDescriptor();
                tx.state = TxState.PREPARED;
            }
            case COMMIT -> {
                requireState(tx, TxState.PREPARED);
                verifyCommitMatchesPrepared(record, tx.prepared);
                tx.state = TxState.COMMITTED;
            }
            case ABORT -> {
                if (tx.state == TxState.COMMITTED) {
                    throw new IllegalStateException(
                        "Không thể ABORT giao dịch đã COMMIT"
                    );
                }
                tx.state = TxState.ABORTED;
            }
        }

        tx.lastSequence = record.sequence();
    }

    return transactions;
}
~~~

Pseudocode giả định mỗi giao dịch có đúng một BEGIN, tối đa một PREPARED và một kết quả cuối. Hệ thống thực tế cần xác định quy tắc cho duplicate record, sequence bị lặp, transaction ID bị tái sử dụng và record không đúng thứ tự. Không bỏ qua record sai trạng thái rồi tiếp tục như thể journal hợp lệ.

Nếu journal dùng COMMIT_INTENT để roll-forward, hãy thêm trạng thái đó vào state machine và quy định rõ nó phải được force trước mọi bước publish. Không suy ra commit intent từ việc tìm thấy một số artifact đã được ghi.

## 12. Xác minh artifact được manifest tham chiếu

Với mỗi artifact trong PREPARED hoặc manifest, recovery cần kiểm tra:

- Đường dẫn tương đối không thoát khỏi root.
- Tệp tồn tại và là loại tệp được cho phép.
- Kích thước đúng với metadata.
- Header và format version được hỗ trợ.
- Payload parse đầy đủ.
- Checksum khớp.
- Generation bên trong artifact khớp generation trong manifest.
- Các artifact liên quan cùng thuộc một transaction hoặc snapshot.
- Các bất biến nghiệp vụ giữa nhiều artifact vẫn đúng.

Không chỉ kiểm tra file size. Một tệp có đúng kích thước vẫn có thể chứa byte sai. Không chỉ kiểm tra checksum nếu checksum không bao phủ header hoặc metadata quan trọng.

Với tệp lớn, tính checksum theo luồng để tránh nạp toàn bộ nội dung vào heap. Có thể cache kết quả xác minh theo immutable file identity và checksum, nhưng cache phải bị vô hiệu hóa khi artifact có thể bị sửa.

## 13. Quyết định rollback hay roll-forward

Recovery cần có chính sách rõ ràng, không chọn theo cảm tính.

**Rollback hoặc abort staging** phù hợp khi:

- Chưa có COMMIT hợp lệ.
- Không có COMMIT_INTENT được ghi bền vững.
- Giao dịch có thể được thử lại từ đầu bằng transaction ID.
- Các artifact staging chưa được công bố cho reader.

**Roll-forward** phù hợp khi:

- COMMIT đã được ghi bền vững nhưng thao tác publish dẫn xuất chưa hoàn tất.
- Giao thức có COMMIT_INTENT bền vững và quy định recovery phải hoàn thành.
- Tất cả artifact được tham chiếu đều hợp lệ và có thể dựng lại manifest/index.

Không rollback một giao dịch đã COMMITTED chỉ vì CURRENT chưa cập nhật. COMMIT là quyết định logic; CURRENT có thể là chỉ mục dẫn xuất cần được rebuild.

Không roll-forward một giao dịch chỉ có PREPARED nếu giao thức không có commit intent. Làm vậy có thể biến một thao tác mà caller đã hủy thành thay đổi nghiệp vụ được công bố.

## 14. Idempotency khi recovery chạy nhiều lần

Recovery có thể bị crash giữa chừng. Lần khởi động kế tiếp phải chạy lại mà không làm hỏng trạng thái đã phục hồi.

Các thao tác nên idempotent:

- Rebuild manifest generation G từ cùng tập artifact.
- Tạo index nếu chưa có hoặc thay thế bằng index mới đã xác minh.
- Đánh dấu ABORTED nếu giao dịch chưa có trạng thái cuối và chính sách quyết định abort.
- Xóa staging đã được xác định chắc chắn không còn được tham chiếu.
- Ghi checkpoint có sequence và checksum rõ ràng.

Không tạo một generation mới khác nhau mỗi lần recovery cho cùng một COMMIT nếu không có lý do. Dùng generation và transaction ID ổn định để nhận diện kết quả đã áp dụng.

Nếu thao tác cleanup thất bại, ghi nhận để lần sau thử lại. Cleanup không nên làm thay đổi nguồn sự thật commit. Không xóa artifact của một transaction đã commit chỉ vì một index tạm chưa được cập nhật.

## 15. Khóa trong lúc phát hiện và phục hồi

Recovery thay đổi journal, manifest, index và có thể dọn staging. Vì vậy, cần khóa độc quyền trên kho hoặc phạm vi giao dịch.

- Dùng khóa trong JVM để phối hợp các thread của cùng tiến trình.
- Dùng FileLock sidecar ổn định để phối hợp nhiều tiến trình.
- Lấy khóa trước khi replay và giữ trong suốt các bước thay đổi trạng thái.
- Mọi writer bình thường phải tuân theo cùng giao thức khóa.
- Reader chỉ được mở kho sau khi recovery hoàn tất hoặc phải đọc snapshot đã commit độc lập.

Không xóa sidecar lock file khi dọn staging. Không coi sự tồn tại của file .lock là bằng chứng tiến trình trước vẫn giữ khóa. FileLock được quản lý bởi hệ điều hành; tệp sidecar có thể tồn tại sau khi khóa được giải phóng.

Nếu nhiều giao dịch độc lập có thể recovery song song, phải chứng minh chúng không cùng sửa journal hoặc CURRENT. Nếu chưa có thiết kế partition rõ ràng, dùng một khóa kho duy nhất đơn giản và an toàn hơn.

## 16. Checkpoint để giảm thời gian replay

Khi journal dài, replay từ đầu mỗi lần khởi động có thể tốn thời gian. Có thể tạo checkpoint chứa trạng thái giao dịch hoặc generation đã áp dụng tới một sequence xác định.

Một checkpoint nên có:

- Format version.
- Last applied journal sequence.
- Generation hiện tại.
- Snapshot trạng thái cần phục hồi.
- Checksum.
- Transaction ID hoặc thông tin tham chiếu nếu cần.

Quy trình tạo checkpoint:

1. Lấy khóa phù hợp để chặn commit xung đột.
2. Tạo checkpoint tạm từ trạng thái replay hợp lệ.
3. Ghi đầy đủ và force checkpoint.
4. Xác minh checksum.
5. Công bố checkpoint bằng move nguyên tử hoặc commit marker đã thiết kế.
6. Chỉ sau đó mới xem checkpoint là hợp lệ.
7. Giữ journal đủ lâu để phục hồi nếu checkpoint không hợp lệ.

Khi startup, xác minh checkpoint trước rồi replay journal từ sequence tiếp theo. Nếu checkpoint hỏng hoặc sequence không khớp, fallback về checkpoint cũ hoặc replay từ đầu theo chính sách.

Không xóa journal cũ trước khi checkpoint mới được xác minh và có đủ dữ liệu để phục hồi. Nếu cắt journal, cần một giao thức segment/manifest riêng để tránh mất điểm commit.

## 17. Phân loại tệp mồ côi và cleanup an toàn

Một thư mục có thể chứa:

- Artifact của giao dịch COMMITTED.
- Artifact của giao dịch PREPARED chưa commit.
- Tệp tạm do crash trước khi hoàn tất ghi.
- Tệp không được journal hoặc manifest nào tham chiếu.
- Artifact của generation cũ còn được reader hoặc backup sử dụng.

Không xóa chỉ dựa trên suffix .tmp hoặc tuổi file. Cleanup nên dựa trên tập tham chiếu đã dựng từ journal, manifest, reader lease và chính sách retention.

Một quy trình dọn:

1. Lấy khóa cleanup hoặc khóa kho.
2. Xây tập artifact được các snapshot COMMITTED tham chiếu.
3. Loại các artifact còn được reader/backup bảo vệ.
4. Xác định staging của transaction ABORTED hoặc transaction không commit.
5. Di chuyển tệp cần cách ly vào khu vực quarantine nếu cần điều tra.
6. Xóa theo batch nhỏ và ghi log kết quả.
7. Không đụng tới sidecar lock file hoặc journal nguồn sự thật.

Nếu một file không được tham chiếu nhưng transaction state không rõ do journal corruption, giữ lại và báo lỗi. Chi phí giữ thêm dữ liệu thường thấp hơn rủi ro xóa nhầm dữ liệu duy nhất.

## 18. Các cửa sổ crash quan trọng

| Điểm crash | Bằng chứng còn lại | Phân loại sau restart |
|---|---|---|
| Trước BEGIN được force | Có thể chưa có giao dịch trong journal | Yêu cầu chưa được xác nhận; tìm orphan staging nếu có |
| Sau BEGIN, trước khi ghi artifact xong | BEGIN, artifact thiếu hoặc dở | PREPARING; abort/cleanup |
| Sau khi ghi artifact, trước PREPARED | BEGIN và artifact có thể hợp lệ | Chưa commit; kiểm tra rồi abort theo chính sách |
| Sau PREPARED, trước COMMIT | PREPARED và toàn bộ artifact hợp lệ | Prepared but uncommitted |
| Trong lúc ghi COMMIT | Tail journal có thể bị cắt | COMMIT chưa hợp lệ; xử lý như chưa commit |
| Sau COMMIT force, trước CURRENT | COMMIT hợp lệ, CURRENT cũ | Đã commit; rebuild CURRENT |
| Trong lúc thay CURRENT | CURRENT cũ hoặc mới tùy atomic move | Đọc manifest được tham chiếu; recovery sửa nếu cần |
| Sau CURRENT, trước phản hồi caller | Giao dịch có thể đã commit | Caller timeout; retry cùng transaction ID |
| Trong cleanup | Commit vẫn còn, một số staging có thể sót | Chạy cleanup idempotent lần nữa |

Ma trận này chỉ đúng nếu thứ tự ghi và force đúng như giao thức đã định nghĩa. Nếu thay đổi thứ tự, phải xây lại ma trận crash tương ứng.

## 19. Kiểm thử phát hiện giao dịch chưa hoàn tất

Không chỉ kiểm thử trường hợp mọi tệp được ghi thành công. Cần dừng tiến trình ở từng ranh giới và xác nhận recovery phân loại đúng.

| Kịch bản | Cách tạo lỗi | Kết quả mong đợi |
|---|---|---|
| Crash trước BEGIN | Dừng trước journal append | Không có commit; không công bố dữ liệu |
| Crash sau BEGIN | Dừng trước artifact đầu tiên | Giao dịch được nhận diện là chưa hoàn tất |
| Crash giữa artifact | Dừng sau một phần byte | Artifact lỗi không được tham chiếu bởi manifest commit |
| Crash sau force artifact | Dừng trước PREPARED | Artifact hợp lệ nhưng giao dịch chưa commit |
| Crash sau PREPARED | Dừng trước COMMIT | Recovery abort hoặc chờ theo chính sách; không tự commit |
| COMMIT frame bị cắt | Dừng giữa ghi commit record | Parser bỏ frame cuối không hoàn chỉnh |
| Crash sau COMMIT force | Dừng trước cập nhật CURRENT | Recovery roll-forward manifest/current |
| Artifact của COMMIT bị thiếu | Xóa một artifact trong bản sao test | Recovery báo committed corruption, không abort im lặng |
| Checksum sai | Thay byte trong artifact | Artifact bị từ chối |
| Journal tail bị cắt | Cắt file ở giữa frame cuối | Replay tới frame hợp lệ cuối và xử lý tail |
| Journal corruption ở giữa | Thay byte một frame giữa log | Recovery dừng hoặc dùng backup theo chính sách |
| Recovery crash lần hai | Kill trong lúc rebuild CURRENT | Lần tiếp theo chạy lại idempotent |
| Hai startup đồng thời | Khởi động hai tiến trình cùng kho | Chỉ một tiến trình thực hiện recovery |
| Retry transaction ID | Gửi lại yêu cầu sau timeout | Không tạo giao dịch trùng |
| Cleanup thất bại | Từ chối xóa một staging file | Commit state không đổi; cleanup có thể retry |

Dùng thư mục dữ liệu thử nghiệm riêng. Không mô phỏng mất điện hoặc kill tiến trình trên kho dữ liệu thật. Dùng fault injection để tạo lỗi có kiểm soát sau từng bước.

## 20. Quan sát và chẩn đoán

Khi recovery chạy, cần ghi lại:

- Transaction ID và generation.
- Journal sequence cuối cùng được xác minh.
- Số transaction BEGIN, PREPARED, COMMITTED và ABORTED.
- Số artifact được kiểm tra.
- Số checksum mismatch và file missing.
- Offset cuối hợp lệ của journal.
- Số orphan staging được giữ, cách ly hoặc xóa.
- Generation manifest được phục hồi.
- Thời gian replay và thời gian rebuild index.
- Lỗi force, move, directory sync hoặc cleanup.

Không ghi payload nhạy cảm. Dùng transaction ID và đường dẫn tương đối đã chuẩn hóa để chẩn đoán.

Nếu journal hỏng giữa log hoặc artifact của transaction COMMITTED không hợp lệ, trạng thái cần được nâng thành lỗi nghiêm trọng. Không báo startup thành công trong khi kho đang thiếu một phần dữ liệu đã commit.

## 21. Checklist thiết kế trước khi triển khai recovery

- Chọn một nguồn sự thật cho trạng thái commit.
- Định nghĩa state machine và thứ tự chuyển trạng thái hợp lệ.
- Mỗi transaction có ID duy nhất và generation rõ ràng.
- Mỗi artifact có path tương đối, length, version và checksum.
- Ghi và force artifact trước khi ghi PREPARED.
- Ghi và force commit record trước khi trả durable acknowledgement.
- Reader dùng manifest snapshot để thấy một tập nhiều tệp nhất quán.
- Recovery chạy dưới khóa độc quyền trước khi nhận ghi mới.
- Phân biệt PREPARED chưa commit với COMMITTED cần roll-forward.
- Không suy ra commit từ timestamp hoặc file existence.
- Tail journal chưa hoàn chỉnh được xử lý khác corruption ở giữa.
- Artifact thiếu của giao dịch COMMITTED phải được xem là corruption.
- Recovery có thể chạy lại nhiều lần mà không nhân đôi tác động.
- Cleanup dựa trên trạng thái và tập tham chiếu, không dựa riêng vào tuổi file.
- Checkpoint chỉ thay thế replay khi đã được ghi, force và xác minh.
- Kiểm thử từng cửa sổ crash và trạng thái UNKNOWN.

## 22. Những nguyên tắc cần giữ trong mã nguồn

- Một lần atomic move không làm nhiều tệp trở thành một giao dịch nguyên tử.
- Ghi artifact dưới tên bất biến để tránh reader nhìn thấy dữ liệu bị thay thế từng phần.
- Dùng journal hoặc commit manifest làm nguồn sự thật duy nhất.
- Ghi BEGIN/PREPARED/COMMIT theo thứ tự đã định nghĩa và force tại ranh giới cần thiết.
- Chỉ xem COMMITTED là commit khi record/manifest commit hợp lệ theo giao thức.
- Dùng transaction ID để retry và recovery idempotent.
- Xác minh length, checksum, version, generation và quan hệ giữa các artifact.
- Reader mở một manifest snapshot rồi đọc đúng tập artifact của snapshot đó.
- Recovery chạy trước khi writer bình thường tiếp tục.
- Dùng khóa trong JVM và FileLock sidecar khi nhiều thread/process cùng truy cập.
- Không xóa staging hoặc generation còn được tham chiếu.
- Không tự động bỏ qua corruption ở giữa journal hoặc artifact đã commit.
- Phân biệt lỗi chưa commit với dữ liệu đã commit nhưng bị hỏng.
- Kiểm thử crash ở mọi ranh giới ghi, force, commit và publish.
- Ghi rõ giới hạn đồng bộ metadata thư mục của nền tảng triển khai.

Phát hiện giao dịch chưa hoàn tất sau restart là bài toán tái dựng trạng thái từ bằng chứng bền vững. Khi journal có framing, transaction ID, trạng thái commit và checksum; artifact được ghi bất biến; reader dùng manifest snapshot; và recovery chạy dưới khóa độc quyền, ứng dụng có thể xác định giao dịch nào cần abort, giao dịch nào phải roll-forward và giao dịch nào đã commit nhưng cần sửa các cấu trúc dẫn xuất. Nhờ đó, một crash giữa nhiều lần ghi tệp không buộc hệ thống phải đoán trạng thái nghiệp vụ từ những file còn sót lại.

