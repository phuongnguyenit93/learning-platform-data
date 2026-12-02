# Điều kiện phục hồi phiên bản ứng dụng sau khi dữ liệu đã thay đổi

Khi một phiên bản ứng dụng mới đã nhận traffic và ghi dữ liệu, quay lại phiên bản cũ không còn đơn giản là đổi image hoặc chuyển traffic. Dữ liệu mới có thể dùng schema, kiểu giá trị hoặc quy tắc nghiệp vụ mà code cũ không hiểu. Một migration có thể đã xóa cột, chuyển đổi giá trị hoặc phát event mà consumer cũ không xử lý được. Vì vậy, rollback ứng dụng chỉ an toàn khi phiên bản cần khôi phục vẫn tương thích với trạng thái dữ liệu hiện tại hoặc có một quy trình phục hồi dữ liệu đã được kiểm chứng.

**Phục hồi phiên bản ứng dụng** là đưa workload về một phiên bản trước đó hoặc một phiên bản sửa lỗi đã chọn. **Phục hồi dữ liệu** là đưa dữ liệu về trạng thái có thể sử dụng đúng theo mục tiêu phục hồi. Hai hoạt động này liên quan nhưng không đồng nghĩa. Có thể rollback code mà không rollback database; cũng có thể cần sửa dữ liệu hoặc roll-forward thay vì đưa database về snapshot cũ.

## 1. Vì sao dữ liệu đã thay đổi làm rollback phức tạp?

Trước khi triển khai, phiên bản cũ và schema hiện tại thường đã tương thích. Sau khi phiên bản mới chạy, một hoặc nhiều thay đổi có thể xảy ra:

- Code mới ghi thêm cột hoặc bảng mà code cũ không biết.
- Code mới ngừng cập nhật trường cũ, khiến phiên bản cũ đọc giá trị lỗi thời.
- Migration chuyển đổi hoặc xóa dữ liệu theo cách không thể đảo ngược chính xác.
- Producer phát message mới, event mới hoặc enum value mới vào queue dùng chung.
- Cache, search index hoặc file export được ghi theo format mới.
- Một tác vụ nền đã thực hiện side effect như gửi email, tạo hóa đơn hoặc thanh toán.
- Hai phiên bản cùng ghi dữ liệu trong thời gian rolling update với quy tắc khác nhau.

Trong những trường hợp này, đưa binary cũ trở lại có thể khiến ứng dụng lỗi khi đọc dữ liệu, ghi đè thông tin mới hoặc tạo tác động lặp. Một lần rollback chỉ được xem là thành công khi cả code, dữ liệu, dependency và hành vi nghiệp vụ đều ở trạng thái chấp nhận được.

## 2. Phân biệt rollback code, rollback schema và rollback dữ liệu

Ba khái niệm thường bị gộp làm một nhưng có phạm vi khác nhau:

| Hoạt động | Thay đổi gì? | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|---|
| Rollback code | Artifact hoặc phiên bản ứng dụng | Triển khai lại `orders-api:2.4.1` | Code cũ có đọc được dữ liệu hiện tại và tương thích dependency không? |
| Rollback schema | Cấu trúc database hoặc contract | Xóa cột mới, khôi phục tên cột cũ | Có mất dữ liệu được ghi sau migration không? Có consumer còn dùng schema mới không? |
| Rollback dữ liệu | Giá trị bản ghi hoặc trạng thái lưu trữ | Khôi phục snapshot hoặc áp dụng migration ngược | Có mất các cập nhật hợp lệ phát sinh sau thời điểm backup không? |

Trong nhiều lần phát hành, lựa chọn an toàn là rollback code nhưng giữ schema đã mở rộng. Nếu schema mới vẫn tương thích với code cũ, không cần đảo ngược migration. Ngược lại, nếu migration đã phá vỡ tương thích, việc rollback code có thể không khả thi cho đến khi dữ liệu được phục hồi hoặc code cũ được điều chỉnh.

## 3. Điều kiện cốt lõi để rollback ứng dụng an toàn

Trước khi chuyển về phiên bản cũ, cần xác minh các điều kiện sau:

1. **Schema tương thích:** phiên bản cũ có thể chạy với schema hiện tại; các cột, bảng, index và constraint mà nó cần vẫn tồn tại.
2. **Dữ liệu tương thích:** giá trị mới không vi phạm giả định của code cũ về kiểu, miền giá trị, nullability, đơn vị hoặc trạng thái.
3. **Đường ghi tương thích:** dữ liệu do phiên bản mới tạo ra vẫn được phiên bản cũ hiểu và không bị ghi đè sai.
4. **Dependency tương thích:** message format, cache serialization, API bên ngoài, file format và protocol vẫn phù hợp.
5. **Tác vụ đang chạy an toàn:** request, transaction, job và message được drain, checkpoint hoặc xử lý theo quy tắc idempotent.
6. **Side effect đã được đánh giá:** giao dịch hoặc thông báo đã phát sinh có cách đối soát/bù trừ nếu cần.
7. **Artifact và cấu hình sẵn có:** phiên bản cũ, config revision và secret reference phù hợp vẫn có thể triển khai.
8. **Phạm vi và người quyết định rõ ràng:** biết instance/tenant nào đã cập nhật, ai có quyền rollback và tiêu chí nào kích hoạt hành động.

Nếu thiếu một điều kiện quan trọng, không nên giả định rollback sẽ an toàn chỉ vì artifact cũ vẫn còn trong registry. Cần đánh giá phương án roll-forward, migration sửa chữa hoặc phục hồi dữ liệu riêng.

## 4. Ma trận tương thích giữa phiên bản và dữ liệu

Trước rollout, hãy lập ma trận cho các phiên bản có thể cùng tồn tại. Ma trận nên xét cả đọc và ghi, không chỉ khả năng khởi động.

| Ứng dụng | Schema cũ | Schema mở rộng | Dữ liệu đã chuyển đổi |
|---|---|---|---|
| Phiên bản cũ | Đã xác minh hoạt động | Chỉ an toàn nếu schema mới giữ cấu trúc cũ và semantics tương thích | Chỉ an toàn nếu dữ liệu mới vẫn thỏa giả định của code cũ |
| Phiên bản mới tương thích | Có thể đọc dữ liệu cũ theo fallback | Trạng thái chuyển tiếp dự kiến | Có thể đọc/ghi cấu trúc mới theo quy tắc đã kiểm thử |
| Phiên bản mới sau contract | Không còn hỗ trợ | Có thể không còn hỗ trợ cấu trúc cũ | Chỉ hỗ trợ schema mới |

Ma trận này giúp xác định rollback window. Khi contract migration đã xóa cấu trúc cũ hoặc dữ liệu mới không thể biểu diễn theo dạng cũ, phiên bản cũ không còn là lựa chọn rollback trực tiếp. Thời điểm contract cần được tách khỏi lần phát hành code ban đầu và chỉ thực hiện sau khi đã hết nhu cầu quay lại.

## 5. Expand-and-contract giữ đường quay lại

Mô hình expand-and-contract giúp duy trì tương thích qua nhiều release:

1. **Expand:** thêm cột/bảng mới mà không xóa cấu trúc cũ.
2. **Deploy compatibility version:** phát hành code hiểu cả dạng dữ liệu cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ theo batch, có checkpoint và bảo vệ cập nhật đồng thời.
4. **Switch:** chuyển dần đường đọc và ghi sang cấu trúc mới.
5. **Observe:** xác minh dữ liệu, consumer, metric và rollback window.
6. **Contract:** xóa cấu trúc cũ trong một release riêng khi không còn consumer hay phiên bản cần nó.

```mermaid
flowchart TD
    A[Schema cu va app cu] --> B[Expand schema moi]
    B --> C[Deploy code tuong thich]
    C --> D[Backfill va doi soat]
    D --> E[Chuyen doc/ghi sang moi]
    E --> F[Theo doi rollback window]
    F --> G{Con can rollback ve app cu?}
    G -->|Co| H[Giu schema cu va duong ghi tuong thich]
    H --> F
    G -->|Khong| I[Contract schema cu]
```

Điểm quan trọng là giữ lại cả cấu trúc và khả năng duy trì dữ liệu cũ trong khoảng rollback. Chỉ giữ cột cũ nhưng không cập nhật nó có thể vẫn làm rollback thất bại: code cũ khởi động được nhưng đọc dữ liệu cũ đã lỗi thời.

## 6. Xác minh đường ghi trước khi cho phép rollback

Đường ghi thường quyết định phiên bản cũ có thể tiếp tục hoạt động hay không. Nếu code mới chỉ ghi `first_name` và `last_name` trong khi code cũ chỉ đọc `full_name`, việc triển khai lại code cũ sẽ hiển thị tên cũ hoặc giá trị rỗng.

Trong rollback window, có thể cần:

- Tiếp tục duy trì trường cũ theo quy tắc có thể được code cũ hiểu.
- Chọn một nguồn sự thật cho mỗi trường để tránh hai phiên bản ghi đè lẫn nhau.
- Sử dụng transaction khi các trường cần cập nhật nằm trong cùng database và cùng ranh giới transaction.
- Dùng version column hoặc optimistic locking để phát hiện cập nhật đồng thời.
- Có idempotency key cho request hoặc job có thể được retry.
- Đo số lần fallback, số lần dual-write lỗi và số bản ghi không đồng bộ.
- Chạy reconciliation để xác định sai lệch trước khi chuyển phiên bản.

Dual-write không tự bảo đảm nhất quán. Nếu một lần ghi thành công ở nguồn mới nhưng thất bại ở nguồn cũ, cần biết cách phát hiện và sửa. Với database và message broker, transactional outbox hoặc CDC có thể giúp gắn event với thay đổi đã commit.

## 7. Migration nào có thể đảo ngược?

Không phải migration nào cũng có một migration ngược an toàn. Có thể chia migration thành các nhóm:

- **Additive migration:** thêm cột nullable, bảng hoặc index theo cách tương thích. Thường có thể giữ nguyên khi rollback code.
- **Metadata/constraint migration:** thêm hoặc thay constraint, index, default. Khả năng đảo ngược phụ thuộc dữ liệu hiện có và tác động tới writer.
- **Transform migration:** chuyển đổi giá trị, tách/gộp trường hoặc thay encoding. Có thể mất thông tin nếu phép biến đổi không một-một.
- **Destructive migration:** xóa cột, bảng, bản ghi hoặc partition. Không thể khôi phục chính xác nếu không có bản sao hoặc log đủ dữ liệu.
- **Semantic migration:** thay đổi ý nghĩa trạng thái, đơn vị hoặc quy tắc nghiệp vụ. Có thể không có phép chuyển ngược tương đương.

Ví dụ, chuyển số tiền từ đơn vị đồng sang đơn vị xu có thể đảo ngược bằng phép nhân/chia nếu dữ liệu ban đầu chính xác và không có làm tròn. Nhưng nếu chuyển đổi từ số thực sang số nguyên bằng cách cắt phần thập phân, thông tin đã mất và không thể khôi phục chính xác chỉ bằng migration ngược.

Trước khi chạy migration, hãy ghi rõ nó thuộc nhóm nào, có thể chạy lại không, có thể đảo ngược không và cần giữ dữ liệu nguồn bao lâu. Với migration phá hủy, cần tách thành change riêng sau rollback window hoặc chuẩn bị quy trình restore/roll-forward cụ thể.

## 8. Backup, point-in-time recovery và giới hạn của restore

Backup hoặc snapshot có thể hỗ trợ phục hồi dữ liệu, nhưng restore về thời điểm cũ có thể làm mất các cập nhật hợp lệ được ghi sau thời điểm đó. Với database có point-in-time recovery (PITR), nhóm có thể khôi phục tới một mốc thời gian xác định, nhưng vẫn cần đối soát transaction phát sinh sau mốc đó.

Trước rollout có rủi ro dữ liệu, cần xác minh:

- Backup bao phủ đúng database, bảng, volume hoặc object cần phục hồi.
- Thời điểm backup và retention đáp ứng yêu cầu RPO.
- Thời gian restore thực tế đáp ứng RTO.
- Snapshot hoặc backup nhất quán theo transaction và có thể đọc/restore.
- Quyền, encryption key và quy trình truy cập backup vẫn khả dụng.
- Đã thử restore vào môi trường cô lập và kiểm tra invariant nghiệp vụ.
- Có cách xử lý dữ liệu mới phát sinh sau thời điểm backup.

Không nên restore đè production như phản xạ đầu tiên khi phiên bản mới có lỗi. Trước tiên cần xác định phạm vi dữ liệu bị ảnh hưởng, liệu lỗi nằm ở code hay dữ liệu, và có thể sửa bằng roll-forward hay không. Restore toàn bộ có thể gây mất giao dịch hợp lệ của người dùng và làm phát sinh sai lệch với hệ thống bên ngoài.

## 9. Phân biệt rollback, roll-forward và compensation

Khi dữ liệu đã thay đổi, có ba hướng phục hồi thường gặp:

| Hướng | Cách làm | Khi phù hợp |
|---|---|---|
| Rollback code | Triển khai lại phiên bản ứng dụng trước, giữ dữ liệu hiện tại | Phiên bản cũ tương thích với schema, dữ liệu và dependency hiện tại |
| Roll-forward | Giữ schema/dữ liệu mới và triển khai bản sửa tiếp theo | Dữ liệu không thể chuyển ngược an toàn hoặc schema mới đã được sử dụng |
| Compensation | Thực hiện thao tác nghiệp vụ bù trừ cho side effect đã xảy ra | Đã gửi thanh toán, thông báo, giao dịch hoặc thay đổi ở hệ thống bên ngoài |

Các hướng có thể kết hợp. Ví dụ, rollback code về phiên bản cũ nhưng giữ schema mở rộng; sau đó chạy một job compensation cho các giao dịch bị tính phí sai. Hoặc giữ code mới và triển khai bản sửa roll-forward nếu dữ liệu mới không thể được code cũ đọc.

Compensation không xóa lịch sử như chưa từng xảy ra. Nó tạo một hành động mới để đưa trạng thái nghiệp vụ về kết quả chấp nhận được, chẳng hạn hoàn tiền hoặc phát thông báo đính chính. Cần lưu audit và liên kết hành động bù trừ với giao dịch gốc.

## 10. Điều kiện quyết định rollback hay tiếp tục roll-forward

Quyết định nên dựa trên dữ liệu và khả năng phục hồi, không chỉ dựa vào việc release mới có lỗi hay không.

**Có thể ưu tiên rollback code khi:**

- Phiên bản cũ vẫn chạy với schema và dữ liệu hiện tại.
- Dữ liệu mới không vi phạm giả định của code cũ.
- Các writer mới vẫn duy trì trường hoặc message cũ trong rollback window.
- Không có migration phá hủy hoặc side effect chưa được xử lý.
- Artifact, config và dependency của phiên bản cũ còn khả dụng.

**Nên cân nhắc roll-forward hoặc phục hồi dữ liệu riêng khi:**

- Schema cũ đã bị xóa hoặc thay đổi không tương thích.
- Dữ liệu mới chứa trạng thái mà code cũ không thể hiểu.
- Migration đã làm mất thông tin hoặc thay đổi ý nghĩa nghiệp vụ.
- Event/message mới đã được phát và consumer cũ không thể xử lý.
- Restore snapshot sẽ làm mất nhiều cập nhật hợp lệ hơn phạm vi lỗi.
- Side effect bên ngoài đã xảy ra và cần compensation.

Nếu chưa rõ trạng thái dữ liệu, bước đầu tiên là dừng mở rộng rollout, bảo toàn log/audit, xác định writer đang hoạt động và đo phạm vi ảnh hưởng. Không nên thực hiện một migration ngược hoặc restore hàng loạt khi chưa biết tác động.

## 11. Trình tự rollback code sau khi phiên bản mới đã ghi dữ liệu

Khi đã xác nhận phiên bản cũ tương thích, có thể dùng trình tự sau:

1. **Dừng rollout:** không tạo thêm instance mới hoặc tăng tỷ lệ traffic vào phiên bản lỗi.
2. **Ghi nhận trạng thái:** lưu artifact/config revision, schema version, thời điểm và phạm vi instance đã cập nhật.
3. **Kiểm tra dữ liệu:** xác nhận migration, backfill, dual-write và message mới đã chạy tới đâu.
4. **Ngừng writer không an toàn:** tạm dừng job hoặc tính năng đang tạo dữ liệu không tương thích nếu cần.
5. **Drain workload mới:** ngừng nhận request/message mới ở instance cần thay và xử lý công việc đang chạy theo quy tắc.
6. **Triển khai phiên bản cũ:** dùng đúng artifact đã xác minh, cấu hình và secret reference tương thích.
7. **Giữ schema chuyển tiếp:** không xóa cấu trúc mới hoặc chạy migration ngược nếu chưa cần.
8. **Xác minh runtime:** readiness, error rate, latency, dependency và capacity đạt.
9. **Xác minh nghiệp vụ/dữ liệu:** đọc và ghi thử theo kịch bản an toàn; đối soát bản ghi hoặc event có rủi ro.
10. **Theo dõi và ghi nhận:** lưu quyết định, kết quả, việc còn mở và điều kiện cho lần phát hành tiếp theo.

Nếu rollback cần thay đổi dữ liệu, thực hiện bước đó theo kế hoạch riêng với backup, checkpoint và tiêu chí xác minh. Không gộp việc rollback code với restore database nếu hai hành động không cần thiết phải xảy ra cùng nhau.

## 12. Xử lý message, cache và tác vụ nền trong rollback

Database không phải nguồn state duy nhất. Khi phiên bản mới đã hoạt động, có thể còn dữ liệu ở queue, cache, search index, file hoặc job scheduler.

- **Queue/message:** xác định event version mới đã phát, backlog cũ còn bao nhiêu, consumer cũ có đọc được không và có cần adapter hoặc replay không.
- **Background job:** dừng lịch chạy tạo dữ liệu mới nếu job không tương thích; lưu execution ID/checkpoint để tránh chạy trùng khi khởi động lại.
- **Cache:** phiên bản cũ có đọc được serialization format mới không? Nếu không, dùng namespace riêng hoặc xóa cache theo cách có thể tái tạo, không xóa dữ liệu bền vững nhầm lẫn.
- **Search index:** giữ index cũ nếu cần chuyển alias trở lại; xác minh dữ liệu mới đã được đồng bộ hoặc có thể reindex.
- **Object/file format:** xác định code cũ có đọc file mới không; nếu không, giữ reader tương thích hoặc chuyển đổi file theo batch.
- **Session:** session tạo bởi phiên bản mới có thể được phiên bản cũ đọc không? Cần hỗ trợ format cũ/mới hoặc có kế hoạch hết hạn/re-authentication.

Với message đã được consumer xử lý, rollback code không tự đưa message về queue. Nếu cần replay, phải có idempotency và cách xác định message đã tạo side effect để tránh xử lý trùng.

## 13. Side effect bên ngoài không được hoàn tác bằng đổi phiên bản

Một phiên bản mới có thể đã gửi email, SMS, webhook, thanh toán, hoàn tiền, tạo hóa đơn hoặc cập nhật hệ thống đối tác. Những tác động này đã rời khỏi ranh giới của ứng dụng.

Trước khi rollback, cần kiểm kê:

- Request hoặc transaction nào đã hoàn tất trước thời điểm dừng?
- Có operation ID hoặc idempotency key để xác định thao tác đã thực hiện không?
- Hệ thống bên ngoài có API truy vấn trạng thái hoặc cơ chế hủy/bù trừ không?
- Có callback hoặc webhook đang trên đường về không?
- Có thể phát sinh tác động trùng khi phiên bản cũ retry không?
- Ai phê duyệt và đối soát compensation?

Ví dụ, nếu phiên bản mới đã thu tiền thành công nhưng response timeout khiến client retry, việc rollback code không tự hoàn tiền và cũng không ngăn giao dịch trùng. Cần đối chiếu payment provider theo idempotency key, xác định giao dịch thực tế rồi mới thực hiện compensation nếu cần.

## 14. Ví dụ: rollback API sau khi cột mới đã nhận dữ liệu

Giả sử phiên bản `3.1` thêm hai cột `first_name` và `last_name`, còn phiên bản `3.0` chỉ đọc `full_name`. Trong rollback window, phiên bản `3.1` vẫn duy trì `full_name` mỗi khi ghi khách hàng.

Khi phát hiện lỗi ở `3.1`, nhóm có thể:

1. Dừng rollout và tắt feature flag liên quan nếu việc đó ngăn phát sinh thêm dữ liệu mới.
2. Xác minh `full_name` vẫn được cập nhật và không có bản ghi chỉ chứa hai cột mới.
3. Kiểm tra worker, báo cáo và job có ghi trực tiếp vào các trường mới không.
4. Triển khai lại artifact `3.0` với config tương thích.
5. Kiểm tra phiên bản `3.0` đọc được các bản ghi đã tạo trong thời gian `3.1` hoạt động.
6. Chạy kiểm tra nghiệp vụ và đối soát số bản ghi, tên bị thiếu hoặc sai khác.
7. Giữ hai cột mới và migration expand; không xóa chúng trong quá trình rollback.
8. Điều tra lỗi và chuẩn bị release sửa tiếp theo.

Trong tình huống này, rollback code có thể an toàn vì cấu trúc cũ vẫn được duy trì. Nếu `3.1` đã ngừng ghi `full_name`, nhóm cần khôi phục khả năng biểu diễn tương thích trước khi đưa `3.0` trở lại. Nếu dữ liệu mới không thể chuyển ngược chính xác, roll-forward có thể an toàn hơn.

## 15. Ví dụ: vì sao restore database có thể gây mất dữ liệu hợp lệ

Giả sử snapshot được tạo lúc 10:00. Phiên bản mới chạy từ 10:05 đến 10:30 và tạo 500 đơn hàng hợp lệ, nhưng cũng có một lỗi tính phí vận chuyển ở một nhóm đơn. Restore toàn bộ database về 10:00 sẽ loại bỏ cả các đơn hợp lệ phát sinh sau snapshot, không chỉ các bản ghi sai.

Các lựa chọn cần đánh giá:

- Xác định chính xác tập đơn bị tính sai và sửa bằng migration có điều kiện.
- Dùng audit log hoặc event log để tái dựng thay đổi hợp lệ sau snapshot nếu cần restore.
- Dùng PITR vào một database tách biệt, so sánh trạng thái rồi hợp nhất dữ liệu có chọn lọc theo quy tắc nghiệp vụ.
- Thực hiện compensation cho giao dịch bên ngoài liên quan.
- Nếu dữ liệu không thể khôi phục chọn lọc an toàn, phối hợp owner dữ liệu để chọn phương án phục hồi có kiểm soát và ghi nhận phần mất mát theo RPO.

Không nên khôi phục snapshot production chỉ để đưa code cũ chạy được nếu có cách sửa code hoặc dữ liệu với phạm vi nhỏ hơn. Restore là thao tác có tác động rộng và cần rehearsal, quyền phê duyệt cùng kế hoạch đối soát.

## 16. Checklist trước khi cho phép rollback

**Tương thích ứng dụng và dữ liệu**

- [ ] Đã xác định artifact/config revision cần quay lại.
- [ ] Phiên bản cũ đọc được schema và dữ liệu hiện tại.
- [ ] Đường ghi mới vẫn duy trì dữ liệu mà phiên bản cũ cần trong rollback window.
- [ ] Không có migration phá hủy chưa được xử lý.
- [ ] API, event, cache, file và session format tương thích.

**Trạng thái và tác động**

- [ ] Đã dừng rollout và xác định chính xác instance/tenant đã cập nhật.
- [ ] Đã kiểm kê writer, consumer, backlog, job và transaction đang chạy.
- [ ] Đã xác định side effect bên ngoài và trạng thái thực tế của chúng.
- [ ] Có idempotency, checkpoint hoặc compensation phù hợp.

**Phục hồi dữ liệu**

- [ ] Đã xác định rollback code có cần rollback schema/data hay không.
- [ ] Backup/PITR phù hợp và restore đã được kiểm tra nếu cần sử dụng.
- [ ] Đã đánh giá dữ liệu hợp lệ phát sinh sau thời điểm backup.
- [ ] Có phương án roll-forward nếu dữ liệu không thể đảo ngược an toàn.

**Xác minh sau rollback**

- [ ] Readiness, error rate, latency và capacity đạt.
- [ ] Kiểm tra nghiệp vụ đọc/ghi theo kịch bản an toàn đạt.
- [ ] Đã đối soát dữ liệu, queue và tác vụ nền có rủi ro.
- [ ] Đã ghi lại quyết định, người phê duyệt, bằng chứng và việc còn mở.

## 17. Những sai lầm thường gặp

- **Đồng nhất rollback code với rollback database:** thay image cũ không đưa dữ liệu về trạng thái trước.
- **Giả định artifact cũ luôn chạy được:** schema hoặc message format có thể đã thay đổi.
- **Chỉ giữ cột cũ mà ngừng cập nhật nó:** code cũ đọc được cột nhưng nhận dữ liệu lỗi thời.
- **Chạy migration ngược ngay khi rollback:** có thể xóa dữ liệu mới hoặc làm mất cập nhật hợp lệ.
- **Restore snapshot toàn bộ mà không tính giao dịch mới:** dữ liệu hợp lệ sau snapshot có thể biến mất.
- **Bỏ qua queue và job nền:** consumer cũ có thể gặp message mới hoặc job có thể chạy lại side effect.
- **Không kiểm kê tác động bên ngoài:** giao dịch, email hoặc webhook đã gửi không tự biến mất khi đổi phiên bản.
- **Không kiểm tra phiên bản consumer ít hoạt động:** batch job hoặc đối tác có thể chỉ chạy sau nhiều giờ/ngày.
- **Không định nghĩa rollback window:** contract schema diễn ra khi vẫn còn khả năng cần quay lại.
- **Không có tiêu chí roll-forward:** nhóm cố rollback trong khi dữ liệu hiện tại chỉ tương thích với phiên bản mới.

Rollback sau khi dữ liệu đã thay đổi cần được quyết định dựa trên khả năng tương thích và phạm vi phục hồi thực tế. Hãy giữ schema chuyển tiếp đủ lâu, xác minh cả đường đọc lẫn đường ghi, kiểm kê message và side effect, rồi chọn rollback code, roll-forward, compensation hoặc restore theo bằng chứng. Khi các điều kiện này được chuẩn bị trước rollout, nhóm có thể khôi phục dịch vụ mà không vô tình làm mất dữ liệu hợp lệ hoặc tạo thêm sai lệch nghiệp vụ.
