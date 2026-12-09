# Xác định mục tiêu mất dữ liệu và thời gian phục hồi chấp nhận được

Một hệ thống lưu trữ bền vững không chỉ cần ghi dữ liệu đúng mà còn phải khôi phục được sau khi process, máy chủ, thiết bị hoặc cả site gặp sự cố. Trước khi chọn lịch backup, số bản sao hay công nghệ replication, tổ chức cần xác định hai giới hạn nghiệp vụ: có thể chấp nhận mất tối đa bao nhiêu dữ liệu và dịch vụ phải hoạt động trở lại trong bao lâu. Hai giới hạn này thường được biểu diễn bằng RPO (Recovery Point Objective) và RTO (Recovery Time Objective).

RPO mô tả độ lùi tối đa của trạng thái dữ liệu có thể chấp nhận sau sự cố. RTO mô tả khoảng thời gian tối đa để khôi phục dịch vụ đến mức hoạt động đã cam kết. Chúng là mục tiêu cần được chuyển thành kiến trúc, quy trình và phép đo. Một lịch backup mỗi giờ không tự chứng minh RPO là một giờ; một bản backup tạo xong trong mười phút cũng không chứng minh RTO là mười phút. Phải biết recovery point thực tế ở đâu và toàn bộ quá trình restore, replay, kiểm tra, cutover mất bao lâu.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Việc đặt RPO/RTO phải gắn với ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, snapshot, backup, log replay và kiểm thử phục hồi để mục tiêu nghiệp vụ có thể đạt được trên filesystem thực tế.

Sau bài học, người học có thể:

- Phân biệt RPO, RTO, MTD/MTPD và thời gian phục hồi công việc.
- Thu thập yêu cầu từ tác động nghiệp vụ thay vì chọn con số tùy ý.
- Đặt mục tiêu riêng cho từng loại dữ liệu và từng kịch bản sự cố.
- Tính actual RPO từ recovery point đã xác minh.
- Phân rã RTO thành phát hiện, quyết định, provision, restore, replay, validate và cutover.
- Hiểu quan hệ giữa lịch backup, WAL/archive lag, replication và recovery point.
- Phân biệt backup với replication và snapshot.
- Ước lượng dung lượng, băng thông và thời gian restore.
- Thiết kế đo lường trong Java và quy trình recovery drill.
- Xác minh mục tiêu bằng thử nghiệm định kỳ và bằng chứng vận hành.

## 1. Hai câu hỏi cần trả lời trước khi thiết kế backup

Khi dữ liệu bị mất hoặc store không thể mở, người chịu trách nhiệm nghiệp vụ cần trả lời:

1. Dữ liệu được khôi phục có thể cũ tối đa bao lâu?
2. Từ khi dịch vụ gián đoạn đến khi người dùng có thể sử dụng lại, tối đa được bao lâu?

Câu hỏi thứ nhất xác định mức mất dữ liệu chấp nhận được. Câu hỏi thứ hai xác định thời gian gián đoạn chấp nhận được. Chúng liên quan nhưng độc lập:

- Có thể khôi phục dữ liệu đến vài giây trước sự cố nhưng cần nhiều giờ để provision máy và restore.
- Có thể khởi động ứng dụng nhanh bằng một bản snapshot cũ, nhưng mất nhiều giao dịch mới hơn mức nghiệp vụ cho phép.

Thiết kế tốt cần đáp ứng cả hai. Không đánh đổi một mục tiêu mà không có quyết định nghiệp vụ rõ ràng.

## 2. RPO là gì?

RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian giữa thời điểm sự cố và thời điểm mới nhất mà dữ liệu có thể được phục hồi một cách nhất quán.

Ví dụ:

- RPO = 0: theo phạm vi sự cố đã định nghĩa, không được mất giao dịch đã được xác nhận commit.
- RPO = 5 phút: sau sự cố, điểm phục hồi không được cũ hơn giới hạn năm phút so với thời điểm sự cố.
- RPO = 24 giờ: có thể chấp nhận trạng thái khôi phục lùi tối đa một ngày.

RPO là mục tiêu về dữ liệu, không phải thời gian tạo backup. Nếu snapshot được tạo mỗi ngày nhưng WAL được archive liên tục và có thể replay đến gần thời điểm sự cố, RPO có thể nhỏ hơn chu kỳ snapshot. Ngược lại, backup chạy mỗi năm phút nhưng thường xuyên bị lỗi hoặc archive lag kéo dài thì RPO thực tế có thể lớn hơn năm phút.

## 3. RTO là gì?

RTO (Recovery Time Objective) là thời gian tối đa được phép để khôi phục dịch vụ sau một sự cố đến mức phục vụ đã xác định.

Ví dụ:

- RTO = 15 phút: dịch vụ phải hoạt động trở lại trong vòng 15 phút theo tiêu chí sẵn sàng đã thống nhất.
- RTO = 4 giờ: có thể chấp nhận gián đoạn tối đa bốn giờ.

Phải định nghĩa rõ “hoạt động trở lại” có nghĩa gì:

- Process đã khởi động?
- API health check đã trả thành công?
- Người dùng có thể đọc dữ liệu?
- Người dùng có thể ghi và commit bền vững?
- Toàn bộ dung lượng và hiệu năng bình thường đã trở lại?

Một tiến trình mở được file nhưng chưa xác minh checksum, chưa replay WAL hoặc chưa cho phép ghi an toàn chưa nên được tính là dịch vụ đã phục hồi hoàn chỉnh.

## 4. Phân biệt RPO, RTO, MTD và WRT

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| RPO | Mức mất dữ liệu tối đa chấp nhận được |
| RTO | Thời gian mục tiêu để khôi phục dịch vụ đến mức đã định nghĩa |
| MTD/MTPD | Thời gian gián đoạn tối đa mà nghiệp vụ có thể chịu được trước khi hậu quả trở nên không chấp nhận được |
| WRT | Work Recovery Time: thời gian để xử lý công việc tồn đọng và trở lại vận hành đầy đủ sau khi dịch vụ kỹ thuật đã được phục hồi |

RTO phải nằm trong giới hạn MTD/MTPD và cần có khoảng dự phòng cho WRT nếu định nghĩa RTO chỉ tính đến lúc dịch vụ kỹ thuật hoạt động lại. Một cách lập kế hoạch thường dùng là:

    RTO + WRT <= MTD

Các tổ chức có thể định nghĩa ranh giới thời gian hơi khác nhau. Hãy ghi rõ đồng hồ bắt đầu ở thời điểm nào, kết thúc ở trạng thái nào và WRT có nằm trong RTO hay không. Tránh dùng cùng một từ với hai cách tính khác nhau giữa đội kỹ thuật và nghiệp vụ.

## 5. Bắt đầu từ phân tích tác động nghiệp vụ

Không nên chọn RPO/RTO chỉ vì một công nghệ quảng cáo có thể đạt con số đó. Hãy xác định hậu quả nếu dữ liệu mất hoặc dịch vụ ngừng:

- Thiệt hại tài chính trực tiếp.
- Giao dịch không thể đảo ngược.
- Nghĩa vụ hợp đồng hoặc quy định.
- Ảnh hưởng đến khách hàng và đối tác.
- Ảnh hưởng đến vận hành nội bộ.
- Mất khả năng đối soát hoặc kiểm toán.
- Hiệu ứng dây chuyền lên hệ thống phụ thuộc.

Phân tích tác động nghiệp vụ (Business Impact Analysis - BIA) giúp xếp hạng quy trình và dữ liệu theo mức độ quan trọng, thời gian chịu gián đoạn và hậu quả mất dữ liệu.

Ví dụ, file cache có thể được tạo lại nên RPO có thể không cần chặt. Ledger giao dịch hoặc trạng thái đã xác nhận thanh toán thường cần RPO nghiêm ngặt hơn nhiều. Không áp một cặp RPO/RTO duy nhất cho mọi file trong store nếu mức độ quan trọng khác nhau.

## 6. Phân loại dữ liệu trước khi đặt mục tiêu

Một module file persistence có thể chứa nhiều loại dữ liệu:

| Loại dữ liệu | Vai trò | Câu hỏi khi đặt RPO/RTO |
| --- | --- | --- |
| Record nghiệp vụ đã commit | Dữ liệu có giá trị chính | Có thể mất giao dịch đã xác nhận không? |
| WAL/append log | Khôi phục thay đổi sau checkpoint | Log được archive trễ tối đa bao lâu? |
| Snapshot/checkpoint | Điểm bắt đầu phục hồi | Snapshot mới nhất có hợp lệ và đủ metadata không? |
| Manifest/CURRENT | Xác định generation hiện hành | Có thể tái tạo pointer an toàn không? |
| Index/cache dẫn xuất | Tăng tốc truy vấn | Có thể rebuild từ record gốc không? |
| Configuration/schema | Diễn giải dữ liệu | Có giữ đúng version và cấu hình phục hồi không? |
| Encryption key/credential | Mở dữ liệu đã mã hóa | Có thể lấy key trong thời gian RTO không? |
| Backup catalog | Tìm và kiểm tra backup | Có thể xác định chuỗi backup đúng không? |

Mất một file index có thể chỉ làm chậm rebuild. Mất encryption key có thể khiến toàn bộ backup không sử dụng được dù byte backup vẫn nguyên vẹn. Vì vậy mục tiêu phục hồi phải bao gồm metadata và dependency, không chỉ payload chính.

## 7. Đặt mục tiêu theo service và data class

Một dịch vụ có thể có các mục tiêu khác nhau:

| Thành phần | RPO mục tiêu | RTO mục tiêu | Cách phục hồi |
| --- | ---: | ---: | --- |
| Ledger đã commit | 0-1 phút | 30 phút | Replication/log archive và replay |
| Cấu hình vận hành | 1 giờ | 2 giờ | Versioned backup |
| Index có thể rebuild | 24 giờ | 4 giờ | Restore record rồi rebuild index |
| Cache dẫn xuất | Không yêu cầu giữ | 1 giờ | Tạo lại từ nguồn |
| Audit log | 5 phút | 2 giờ | Append log và archive độc lập |

Các con số chỉ là ví dụ để minh họa cách phân loại. Mục tiêu thực tế cần được nghiệp vụ phê duyệt và xác nhận bằng thử nghiệm. Nếu nhiều data class nằm trong cùng một transaction, chúng có thể phải dùng mục tiêu chung để giữ invariant.

## 8. RPO phải tính trên trạng thái nhất quán

Recovery point mới nhất không chỉ là timestamp lớn nhất tìm thấy trong một file. Một snapshot chỉ hợp lệ nếu nó đại diện cho một trạng thái nhất quán:

- Các file thuộc cùng generation hoặc cùng consistent cut.
- Manifest trỏ đến đúng file và checksum.
- Snapshot ghi nhận applied log sequence/checkpoint.
- WAL cần thiết để replay liên tục từ checkpoint đến recovery point.
- Các giao dịch được xác nhận commit có quy tắc durability rõ ràng.

Nếu file A được copy trước một transaction và file B được copy sau transaction, kết quả có thể không tương ứng với bất kỳ trạng thái hợp lệ nào. Timestamp mới hơn không sửa được sự không nhất quán đó.

## 9. Tính actual RPO

Định nghĩa:

    actualRpo = incidentTime - latestVerifiedRecoveryPointTime

Trong đó latestVerifiedRecoveryPointTime phải là thời điểm của trạng thái nhất quán đã xác minh, không phải thời điểm file backup được tạo hoặc upload xong.

Ví dụ:

- Sự cố được xác định tại 10:00.
- Snapshot hợp lệ có checkpoint 08:00.
- WAL liên tục và đã archive đến 09:56.
- Recovery point mới nhất có thể replay và xác minh là 09:56.

Khi đó actual RPO là khoảng 4 phút. Nếu WAL archive có gap hoặc checksum sai ở segment cuối, recovery point có thể phải lùi xa hơn.

Ghi lại cả target RPO và actual RPO sau mỗi lần diễn tập hoặc sự cố. Chỉ số actual RPO mới cho biết thiết kế và quy trình đang đạt mục tiêu hay không.

## 10. Chu kỳ backup không đồng nghĩa RPO

Nếu chỉ có full snapshot mỗi 30 phút và không có log archive, điểm phục hồi thường có thể lùi gần 30 phút, tùy thời điểm snapshot và tính nhất quán.

Nếu có full snapshot hàng ngày và WAL được archive liên tục, recovery có thể bắt đầu từ snapshot gần nhất rồi replay log đến gần thời điểm sự cố. RPO lúc này phụ thuộc:

- Độ trễ archive WAL.
- Tính liên tục của log.
- Durability của log đã archive.
- Khả năng xác định commit sequence.
- Khả năng đọc được encryption key và metadata.

Một lịch backup dày không có ý nghĩa nếu backup không hoàn tất, không kiểm tra được hoặc không restore được.

## 11. Ước lượng RPO từ log archive lag

Với một hệ thống có base snapshot và WAL archive, có thể đặt mục tiêu cho:

- Maximum archive interval.
- Maximum archive lag.
- Maximum replication lag nếu có replica.
- Thời gian phát hiện và xử lý lỗi archive.
- Khoảng thời gian có thể mất khi một segment chưa được force hoặc upload hoàn chỉnh.

Ví dụ minh họa:

- WAL được đóng segment mỗi 1 phút.
- Archive lag được giới hạn và cảnh báo ở 2 phút.
- Segment chỉ được đánh dấu archived sau khi upload hoàn tất và checksum xác minh.
- Không có gap giữa các segment.

Trong điều kiện các giả định này đúng, recovery point có thể nằm trong khoảng vài phút trước sự cố. Phải đo lag thực tế và thử restore để chứng minh; không lấy chu kỳ segment làm RPO một cách máy móc.

## 12. RPO bằng 0 và các giả định phải công bố

RPO = 0 là mục tiêu nghiêm ngặt. Nó thường yêu cầu mọi transaction đã được xác nhận commit phải tồn tại trên một failure domain còn sống theo định nghĩa hệ thống.

Có thể cần:

- Ghi WAL và force trước khi xác nhận commit.
- Replication đồng bộ đến replica độc lập.
- Replica xác nhận dữ liệu đã bền vững trước khi primary trả thành công.
- Quorum hoặc protocol commit chịu được failure model đã chọn.
- Kiểm thử mất process, host, storage và network partition.

RPO = 0 không thể được khẳng định chỉ vì có hai bản sao. Nếu hai bản sao cùng nằm trên một host, cùng storage array hoặc cùng vùng lỗi, một sự cố chung có thể phá hủy cả hai. Replication cũng có thể sao chép thao tác xóa hoặc corruption; nó không thay thế backup độc lập.

Hãy ghi rõ RPO = 0 áp dụng cho loại sự cố nào, giao dịch nào được coi là acknowledged và những failure domain nào nằm ngoài cam kết.

## 13. RTO phải bao gồm toàn bộ chuỗi phục hồi

Một quy trình phục hồi file store có thể gồm:

    Detect incident
       |
       v
    Declare recovery / assign operator
       |
       v
    Provision host, disk, network and runtime
       |
       v
    Locate backup and encryption keys
       |
       v
    Restore base snapshot
       |
       v
    Replay WAL / incremental chain
       |
       v
    Verify checksum and invariants
       |
       v
    Publish CURRENT / cut over
       |
       v
    Warm critical paths and resume traffic

Nếu mục tiêu RTO tính từ thời điểm sự cố, thời gian phát hiện và quyết định cũng phải được tính. Nếu tổ chức bắt đầu đồng hồ từ lúc incident được declare, cần ghi rõ thời gian phát hiện nằm ngoài phép đo và vẫn có mục tiêu riêng.

## 14. Phân rã RTO thành ngân sách thời gian

Ví dụ:

| Giai đoạn | Ngân sách |
| --- | ---: |
| Phát hiện và xác nhận sự cố | 3 phút |
| Quyết định và gọi đội phục hồi | 4 phút |
| Provision host/storage/runtime | 8 phút |
| Locate backup và key | 3 phút |
| Restore base snapshot | 18 phút |
| Replay WAL | 6 phút |
| Validate checksum/invariant | 5 phút |
| Publish/cutover và smoke test | 3 phút |
| **Tổng** | **50 phút** |

Đây là ví dụ ngân sách nối tiếp. Nếu một số stage chạy song song, thời gian tổng phải tính theo critical path chứ không cộng tất cả duration. Nên để thêm buffer cho sai lệch, retry và tải hệ thống; không đặt tổng ngân sách bằng đúng RTO mà không có dự phòng.

## 15. RTO phụ thuộc tốc độ restore và kích thước dữ liệu

Ước lượng tối thiểu:

    restoreTime ~= bytesToRestore / effectiveThroughput

Ví dụ 600 GiB cần restore qua đường đọc hiệu dụng 200 MiB/s:

    600 * 1024 MiB / 200 MiB/s = 3072 s
    3072 s ~= 51.2 phút

Đây chỉ là thời gian truyền byte lý tưởng. Thực tế còn có mở file, metadata, checksum, giải nén, decrypt, random I/O, tạo directory, replay log và validate.

Đo effective throughput trên môi trường restore thực tế, không dùng thông số đọc tuần tự tối đa của nhà sản xuất làm cam kết RTO.

## 16. RTO và WAL replay

Snapshot thường không chứa các transaction xảy ra sau checkpoint. Để phục hồi đến recovery point mới hơn, cần replay WAL hoặc incremental log.

Thời gian replay phụ thuộc:

- Số byte log.
- Số record/transaction.
- Chi phí parse và checksum.
- Random I/O khi cập nhật state.
- Transaction lớn hoặc index rebuild.
- Mức song song an toàn.

Có thể ước lượng:

    replayTime ~= logBytes / effectiveReplayThroughput

Nhưng throughput replay phụ thuộc record distribution và workload. Một log 5 GiB với nhiều cập nhật ngẫu nhiên có thể chậm hơn một log lớn hơn nhưng tuần tự. Hãy đo trên dữ liệu đại diện.

## 17. RTO và thời gian kiểm tra tính toàn vẹn

Không bỏ qua validation để đạt RTO. Sau restore cần xác minh tối thiểu:

- Manifest và CURRENT trỏ đến generation hợp lệ.
- Checksum file/record đạt.
- WAL liên tục và commit sequence đúng.
- Không có record vượt giới hạn hoặc schema không hỗ trợ.
- Quan hệ giữa các file thỏa invariant.
- Ứng dụng có thể mở store và thực hiện thao tác đọc/ghi kiểm soát.

Nếu chỉ kiểm tra một mẫu record, cần ghi rõ mức bảo đảm. Full checksum scan có thể tốn thời gian nhưng là một phần của RTO nếu phải hoàn tất trước khi phục vụ. Có thể dùng checksum theo block hoặc Merkle metadata để tăng tốc kiểm tra có chọn lọc, nhưng phải giữ protocol integrity phù hợp.

## 18. Degraded service và phục hồi theo cấp độ

Một số tổ chức định nghĩa nhiều mốc:

- Minimum service: chỉ cho phép đọc hoặc tra cứu thiết yếu.
- Critical service: cho phép giao dịch quan trọng.
- Full service: toàn bộ tính năng và hiệu năng bình thường.

Có thể đặt RTO riêng cho từng cấp nếu nghiệp vụ chấp nhận. Ví dụ, API tra cứu có thể trở lại sau 20 phút, còn chức năng ghi đầy đủ cần 60 phút sau khi replay và đối soát.

Phải định nghĩa rõ degraded mode:

- Có cho phép ghi mới không?
- Ghi được vào queue riêng hay phải từ chối?
- Có thể trả dữ liệu stale không?
- Người dùng có được thông báo trạng thái không?
- Khi chuyển từ degraded sang full service, xử lý backlog thế nào?

Không tuyên bố dịch vụ đã phục hồi nếu chỉ health endpoint xanh nhưng thao tác nghiệp vụ chính chưa an toàn.

## 19. Backup, snapshot và replication phục vụ mục tiêu khác nhau

| Cơ chế | Mục tiêu chính | Giới hạn |
| --- | --- | --- |
| Backup độc lập | Khôi phục sau xóa/hỏng/mất thiết bị | Có thể có độ trễ và restore lâu |
| Snapshot | Tạo điểm trạng thái nhất quán nhanh | Có thể phụ thuộc cùng storage hoặc COW |
| Replication | Duy trì bản sao gần thời gian thực | Có thể sao chép corruption/xóa |
| WAL/archive | Replay thay đổi sau checkpoint | Cần log liên tục, đúng thứ tự và đủ key |
| Export định kỳ | Tạo bản dữ liệu di động | Có thể không giữ transaction semantics |

Để đáp ứng RPO thấp, có thể kết hợp snapshot với WAL archive hoặc replication. Để chống xóa nhầm, ransomware hay corruption, cần backup độc lập/immutable và quy trình restore đã thử nghiệm.

## 20. Failure scenario phải gắn với mục tiêu

RPO/RTO phụ thuộc phạm vi sự cố:

| Kịch bản | Rủi ro | Biện pháp thường dùng |
| --- | --- | --- |
| Process crash | Mất dữ liệu chưa force, file tạm dở | WAL, atomic publish, recovery |
| Host mất điện | Cache chưa bền vững, metadata thiếu | fsync/force, backup, test power-loss assumptions |
| Disk hỏng | Mất file hoặc sector | Replica độc lập, backup ngoài thiết bị |
| Xóa nhầm | File bị xóa hợp lệ ở tầng filesystem | Immutable backup, retention, restore |
| Corruption âm thầm | Byte sai nhưng file vẫn mở | Checksum, scrubbing, versioned backup |
| Ransomware/attacker | Backup online bị sửa/xóa | Immutable/offline copy, credential isolation |
| Site outage | Mất host và storage tại site | Offsite copy hoặc site recovery |
| Mất encryption key | Backup không giải mã được | Key backup/escrow và recovery drill |

Một giải pháp đạt RPO/RTO cho process crash chưa chắc đạt mục tiêu khi mất cả site. Hãy ghi failure domain cho từng cam kết.

## 21. Dependency có thể làm RTO dài hơn dự kiến

Để mở lại file store, có thể cần:

- JDK và phiên bản ứng dụng tương thích.
- Schema/format decoder cũ.
- Encryption key và key-encryption key.
- Credential truy cập backup.
- Certificate hoặc secret cho remote storage.
- Manifest, catalog và metadata.
- Filesystem mount, quota và quyền truy cập.
- DNS, network và service discovery.
- Người có quyền phê duyệt cutover.

Nếu key nằm trong cùng site bị sự cố, backup dữ liệu có thể vô dụng. Nếu chỉ một người biết quy trình restore, RTO phụ thuộc lịch làm việc của người đó. Dependency inventory và quyền truy cập khẩn cấp là một phần của kế hoạch.

## 22. RPO/RTO theo tầng lưu trữ tệp

Với một file-based store, mục tiêu cần được ánh xạ vào các tầng:

- Record write: khi nào record được xem là commit?
- WAL: force và archive theo batch nào?
- Snapshot: checkpoint bao phủ sequence nào?
- Manifest: commit pointer như thế nào?
- Backup: giữ bao nhiêu generation và log segment?
- Restore: chọn base snapshot và replay range nào?

Ví dụ, nếu API trả thành công trước khi WAL được force, RPO sau mất điện có thể bao gồm các transaction đã trả thành công. Nếu yêu cầu không mất transaction acknowledged, commit response phải theo durability protocol tương ứng.

Không đặt RPO nhỏ hơn độ trễ mà pipeline ghi/archive thực tế có thể bảo đảm.

## 23. Ví dụ tính mục tiêu từ yêu cầu nghiệp vụ

Giả sử nghiệp vụ xác định:

- Giao dịch đã xác nhận không được mất.
- Có thể chấp nhận gián đoạn tối đa 90 phút.
- Dịch vụ đọc quan trọng cần trở lại trong 30 phút.
- Dữ liệu cache có thể rebuild trong 4 giờ.

Chuyển thành mục tiêu:

| Data/service class | RPO mục tiêu | RTO mục tiêu |
| --- | ---: | ---: |
| Giao dịch acknowledged | 0 trong failure domain đã nêu | 60 phút |
| API đọc thiết yếu | Theo recovery point của giao dịch | 30 phút |
| Cache/index rebuild | Có thể tái tạo | 4 giờ |

Nếu MTD là 90 phút và WRT để đối soát/backlog là 20 phút, RTO full recovery không nên vượt 70 phút nếu WRT nằm ngoài RTO. Phải thống nhất cách tính trước khi phê duyệt.

Mục tiêu RPO = 0 cần replication/commit protocol tương ứng; backup hàng giờ không thể đáp ứng một mình.

## 24. Đo RPO và RTO trong Java

Ghi lại thời điểm commit/recovery point theo một nguồn thời gian thống nhất và sequence bền vững. Timestamp giúp báo cáo, còn sequence/LSN giúp xác định thứ tự log chính xác.

Một record metadata có thể chứa:

    snapshotId
    checkpointSequence
    snapshotCreatedAt
    lastArchivedSequence
    lastArchivedAt
    manifestVersion
    checksum

Không dùng timestamp làm thay thế sequence nếu đồng hồ có thể lệch hoặc hai transaction có cùng timestamp. Với mỗi backup, ghi rõ checkpoint và log range bao phủ.

Đo duration bằng System.nanoTime(); ghi timestamp UTC/Instant để tương quan sự kiện giữa hệ thống. Hai mục đích này khác nhau: nanoTime phù hợp duration trong một JVM, Instant phù hợp mốc thời gian có thể lưu và trao đổi.

## 25. Ví dụ Java: đo thời gian các stage phục hồi

    static <T> T measureStage(
            String stage,
            Callable<T> action) throws Exception {

        long start = System.nanoTime();
        try {
            T result = action.call();
            metrics.recordStageSuccess(
                stage, System.nanoTime() - start
            );
            return result;
        } catch (Exception e) {
            metrics.recordStageFailure(
                stage, System.nanoTime() - start
            );
            throw e;
        }
    }

    RestoreResult result = measureStage(
        "restore-base",
        () -> restoreBaseSnapshot(backup)
    );

Ví dụ dùng Callable<T> để có thể trả kết quả và ném exception. Metrics implementation cần thread-safe, ghi outcome và operation ID. Không nuốt exception để chỉ lấy duration; recovery thất bại phải được ghi nhận rõ.

## 26. Ví dụ Java: xác định actual RPO từ recovery point

    static Duration actualRpo(
            Instant incidentTime,
            Instant verifiedRecoveryPoint) {

        if (verifiedRecoveryPoint.isAfter(incidentTime)) {
            throw new IllegalArgumentException(
                "Recovery point nằm sau incident time"
            );
        }
        return Duration.between(
            verifiedRecoveryPoint,
            incidentTime
        );
    }

Hàm chỉ tính khoảng thời gian. Caller phải bảo đảm verifiedRecoveryPoint thực sự là một trạng thái nhất quán đã restore/validate được. Không truyền thời điểm upload backup nếu checkpoint trong backup cũ hơn.

## 27. Recovery drill là cách xác minh mục tiêu

Một kế hoạch trên giấy không chứng minh RPO/RTO. Cần diễn tập:

- Restore full backup vào môi trường cô lập.
- Replay WAL đến recovery point đã chọn.
- Kiểm tra checksum, record count và invariant.
- Mở ứng dụng bằng phiên bản runtime/schema phù hợp.
- Chạy smoke test đọc/ghi.
- Đo thời gian từng stage.
- Ghi actual RPO và actual RTO.
- Ghi sự cố quy trình, quyền truy cập và dependency thiếu.

Diễn tập nên dùng dữ liệu có kích thước gần production và thiết bị/băng thông gần môi trường thực. Một test với 100 MiB không dự đoán đáng tin restore 10 TiB.

## 28. Kiểm thử theo failure injection

Tạo kịch bản:

- Process chết khi đang ghi WAL.
- Host restart sau khi force file nhưng trước khi publish manifest.
- Backup upload bị gián đoạn.
- Một WAL segment bị thiếu hoặc checksum sai.
- Encryption key không truy cập được.
- Disk đầy trong lúc restore.
- Snapshot có schema version cũ.
- Replica lag vượt ngưỡng.
- Site chính không truy cập được.

Với mỗi kịch bản, ghi:

- Failure được phát hiện sau bao lâu.
- Recovery point nào được chọn.
- Actual data loss/RPO.
- Các stage và thời gian phục hồi.
- Actual RTO đến minimum/critical/full service.
- Dữ liệu nào cần đối soát hoặc nhập lại.

Không chỉ kiểm tra đường đi thành công. Failure injection cho biết mục tiêu có chịu được điều kiện bất lợi hay không.

## 29. Cảnh báo khi mục tiêu không đạt

Tạo alert cho:

- WAL/archive lag vượt ngân sách RPO.
- Backup thất bại hoặc backup age quá lớn.
- Checksum/restore verification thất bại.
- Replication lag vượt ngưỡng.
- Backup catalog hoặc key service không sẵn sàng.
- Restore throughput thấp hơn mức cần cho RTO.
- Restore drill quá hạn.
- Dung lượng backup hoặc retention sắp hết.

Alert phải có owner và runbook. Một metric vượt ngưỡng mà không có người xử lý không làm giảm rủi ro. Nếu mục tiêu bị vi phạm, ghi nhận exception và quyết định nghiệp vụ về chấp nhận rủi ro hoặc thay đổi kiến trúc.

## 30. Checklist xác định RPO/RTO

- [ ] Thực hiện BIA và xếp hạng quy trình nghiệp vụ.
- [ ] Phân loại record, log, snapshot, index, config, key và backup metadata.
- [ ] Định nghĩa failure domain cho từng cam kết.
- [ ] Chọn RPO cho từng data class.
- [ ] Chọn RTO cho minimum, critical và full service nếu cần.
- [ ] Định nghĩa MTD/MTPD và WRT.
- [ ] Ghi rõ thời điểm bắt đầu/kết thúc đồng hồ RTO.
- [ ] Xác định recovery point nhất quán bằng checkpoint/sequence.
- [ ] Tính archive/replication lag và backup gap.
- [ ] Xác định base snapshot, WAL range và dependency.
- [ ] Ước lượng restore, replay, validate và cutover.
- [ ] Bao gồm key, credential, runtime và network trong kế hoạch.
- [ ] Đặt ngân sách thời gian có buffer.
- [ ] Đo actual RPO/RTO bằng recovery drill.
- [ ] Lặp lại drill khi dữ liệu, hạ tầng hoặc format thay đổi.
- [ ] Gắn alert, owner và runbook cho mọi ngưỡng quan trọng.

RPO và RTO biến yêu cầu phục hồi thành những giới hạn có thể đo và kiểm chứng. RPO chỉ có ý nghĩa khi recovery point là trạng thái nhất quán đã xác minh; RTO chỉ có ý nghĩa khi tính toàn bộ chuỗi từ phát hiện, chuẩn bị môi trường, restore, replay đến validate và phục vụ lại. Khi đặt mục tiêu theo tác động nghiệp vụ, phân loại dữ liệu, đo actual values và diễn tập trên môi trường gần production, hệ thống file persistence có thể chọn backup, snapshot, WAL và replication phù hợp mà vẫn giữ được tính toàn vẹn và khả năng phục hồi.
