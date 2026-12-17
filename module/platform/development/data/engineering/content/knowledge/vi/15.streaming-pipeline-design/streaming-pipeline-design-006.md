# Kết hợp checkpoint với cơ chế ghi đích để phục hồi an toàn

Một job streaming có thể ghi đích thành công rồi dừng trước khi hoàn tất checkpoint. Lần chạy lại thấy checkpoint cũ và xử lý lại cùng input. Nếu sink chỉ append hoặc cộng delta, dữ liệu có thể bị nhân. Nhưng nếu chỉ thấy sink đã ghi rồi nhảy qua batch, state của engine có thể vẫn cũ và làm các batch sau sai.

Phục hồi an toàn cần kết hợp ba loại bằng chứng: phạm vi input được bao phủ, state xử lý tương ứng và hiệu ứng đích đã được xác nhận. Checkpoint là một phần của giao thức đó; nó không tự biến mọi lời gọi ghi ra ngoài thành một giao dịch đầu cuối. Bài này xây dựng cách thiết kế và kiểm chứng sự kết hợp trong pipeline warehouse/lakehouse, với Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt source position, operator state, checkpoint hoàn tất và sink commit.
- Phân tích các khoảng lỗi trước/sau ghi đích và hoàn tất checkpoint.
- Chọn append, upsert, delta hoặc transaction theo semantics đầu ra.
- Dùng identity/ledger/commit metadata để xác minh replay mà không bỏ việc phục hồi state.
- Thiết kế ownership, nhiều đích, restore và retention có thể giải thích.
- Đặt tiêu chí nghiệm thu theo dữ liệu và phạm vi công bố, không chỉ theo trạng thái job.

Các ID, offset, transaction và mã giả là minh họa thiết kế, không phải API hoặc bảo đảm mặc định của một engine hay định dạng bảng cụ thể.

## 2. Checkpoint phải đại diện một trạng thái có thể tiếp tục

### 2.1. Không chỉ có offset

Một checkpoint của pipeline stateful có thể cần những thành phần sau theo cơ chế engine:

```text
Danh tính nguồn, scope và source positions theo partition
State của operator/key/window/join đang xử lý
Thông tin tiến độ thời gian và phần pending liên quan
Schema/state format và phiên bản cấu hình tương thích
Commit/preparation metadata cần phối hợp sink
Checkpoint lineage/generation và dấu hoàn tất theo giao thức
```

Nếu chỉ giữ input position mà mất state tổng hợp/dedup/join, job có thể đọc tiếp đúng chỗ nhưng tạo kết quả sai. Ngược lại, state đúng với input cũ không được ghép tùy ý với offset mới hơn.

### 2.2. Candidate checkpoint khác checkpoint đã hoàn tất

Engine có thể chuẩn bị/lưu một phần state trước khi công bố checkpoint hoàn tất. Sự tồn tại của một file hoặc thư mục không tự chứng minh toàn bộ checkpoint đủ để khôi phục.

Dùng cơ chế chọn checkpoint và commit marker được engine hỗ trợ. Không tự chọn tên file mới nhất hoặc sửa một trường offset trong state nội bộ để thử cho job chạy.

### 2.3. Consistent cut của pipeline

Một checkpoint hợp lệ cần bao phủ một lát cắt nhất quán theo giao thức xử lý: input positions, state và phần ghi/intent được bảo vệ phải tương ứng.

Trong pipeline có nhiều partition/operator, không nhất thiết mọi dữ liệu có cùng timestamp. “Nhất quán” ở đây là đúng quan hệ tiến độ/state theo engine và hợp đồng đầu ra, không phải lấy MAX offset hoặc MAX event time ở mọi nơi.

### 2.4. Checkpoint hoàn tất chưa tự là sản phẩm đã công bố

Một checkpoint có thể xác nhận đầu ra primary hoặc intent bền vững trong khi model downstream còn chờ. Cần định nghĩa ranh giới rõ để không gọi một checkpoint capture/apply là READY của toàn báo cáo.

Giữ metadata phạm vi và version đầu ra để điều phối kiểm tra/công bố. Khi task chạy lại, có thể tiếp tục từ bằng chứng đã có thay vì replay toàn nguồn một cách mù quáng.

## 3. Sink commit bảo vệ hiệu ứng nào

### 3.1. Append history

Nếu mỗi lần xử lý append thêm một hàng, replay cùng event có thể tạo bản sao. Cần event/output identity và cơ chế unique/ledger/commit hỗ trợ tính duy nhất theo phạm vi yêu cầu.

Một cột event_id không tự ngăn hai writer cùng append nếu đích không kiểm tra hoặc phối hợp đúng. Cùng ID nhưng payload mâu thuẫn cũng không được bỏ qua như duplicate bình thường.

### 3.2. Upsert current state

Upsert theo entity key với ảnh đầy đủ có thể chịu replay tốt hơn nếu giữ source version và predicate phù hợp. Bản cũ không được ghi đè bản mới, và delete/tombstone cần đủ state để không bị replay làm sống lại.

Tuy nhiên, từ MERGE không tự có nghĩa idempotent. Một câu lệnh cập nhật `total = total + incoming_delta` vẫn có thể cộng thêm mỗi lần chạy.

### 3.3. Delta/side effect

Phép cộng delta, trừ tồn kho hoặc gọi API có tác động cần identity của operation và cơ chế áp đúng số lần theo hợp đồng. Replay một request chưa rõ kết quả không tự an toàn.

Nếu timeout, đích có thể đã commit. Cần bằng chứng/operation ledger hoặc đường áp lại idempotent thực sự, không coi “chưa nhận ACK” là “chưa xảy ra”.

### 3.4. Ảnh aggregate hoặc phiên bản sản phẩm

Ghi một ảnh tổng hợp tuyệt đối có thể tránh cộng lại delta, nhưng vẫn cần khóa/revision và quyền ghi. Replay ảnh cũ sau ảnh mới không được làm sản phẩm quay về trạng thái trước.

Khi nhiều bảng cùng tạo một phiên bản, cần atomic commit đúng phạm vi hoặc cơ chế staging/manifest/công bố tương ứng. Transaction một bảng không tự tạo transaction nhiều bảng.

## 4. Các khoảng lỗi cần thiết kế trước

| Điểm dừng | Rủi ro chính | Bằng chứng/đường phục hồi cần có |
|---|---|---|
| Đọc input, chưa giữ state/hiệu ứng | Mất phần chỉ còn trong RAM | Đọc lại từ checkpoint và nguồn/raw còn đủ |
| State candidate đã chuẩn bị, sink chưa commit | Ghép state mới với output thiếu | Engine chọn/rollback/khôi phục đúng checkpoint candidate |
| Gửi sink commit nhưng timeout | Không biết hiệu ứng đã có hay chưa | Query/ledger/commit protocol hoặc apply idempotent được hỗ trợ |
| Sink đã commit, checkpoint còn cũ | Replay có thể nhân hiệu ứng | Nhận diện operation đã commit và phục hồi state tương ứng |
| Checkpoint tiến trước hiệu ứng được bảo vệ | Input bị bỏ trong khi output thiếu | Chỉ hợp lệ nếu có intent/staging bền vững đủ để hoàn tất; nếu không là lỗi thiết kế |
| Primary đã xong, secondary còn thiếu | Sản phẩm nhiều đích chưa đủ | Trạng thái từng đích, intent và điều kiện công bố |
| Checkpoint/apply xong, model chưa công bố | Người dùng còn dữ liệu cũ | Tiếp tục downstream theo phạm vi đã xác nhận |

Không có một thứ tự write đơn giản loại hết mọi rủi ro khi các commit nằm ở nhiều hệ thống. Cần một giao thức với các trạng thái và đường tiếp tục rõ.

## 5. Bộ dữ liệu có hai batch

### 5.1. Phạm vi giả định

Có một nguồn SHOP_A, epoch nguồn S1, một log input có vị trí 1–6 liên tiếp trong giao thức giả. Mỗi record có event ID duy nhất và ảnh after đủ cho current state của một khóa nghiệp vụ.

Amount là VND nguyên. UPSERT tạo/cập nhật trạng thái ACTIVE; DELETE loại khóa khỏi tập ACTIVE và giữ bằng chứng version/xóa theo thiết kế. DELETE trong bài không diễn tả hoàn tiền.

| Position | Event | Key | Version | Operation | Amount sau/giá trị liên quan, VND |
|---:|---|---|---:|---|---:|
| 1 | E1 | K1 | 1 | UPSERT | 80000 |
| 2 | E2 | K2 | 1 | UPSERT | 150000 |
| 3 | E3 | K1 | 2 | UPSERT | 100000 |
| 4 | E4 | K2 | 2 | DELETE | 150000 của trạng thái bị loại |
| 5 | E5 | K3 | 1 | UPSERT | 40000 |
| 6 | E6 | K1 | 3 | UPSERT | 110000 |

Không có nhiều currency, schema change, input duplicate, reference thay đổi hoặc transaction liên key trong bộ chuẩn. Các lần replay giữ nguyên nội dung/event identity.

### 5.2. Batch và checkpoint lineage

Pipeline minh họa có ID `orders-current`, checkpoint lineage `L1`. Trong lineage này, batch input được xác định ổn định:

```text
B100: position 1–3
B101: position 4–6
```

Batch ID gắn với đúng input/rule theo hợp đồng giả định. Engine thật cần bảo đảm tương ứng nếu dùng batch ID làm operation token; không tự lấy số thứ tự loop local để thay thế.

Quy ước next_position:

```text
Checkpoint ban đầu C99: next = 1, state rỗng
Sau B100: C100, next = 4, state S100
Sau B101: C101, next = 7, state S101
```

Các phép cộng vị trí chỉ thuộc giao thức giả. Với source token khác, giữ đúng namespace/serialization và semantics nền tảng.

### 5.3. State và đầu ra sau từng batch

| Mốc | State ACTIVE | Tombstone/xóa cần giữ | Tổng ACTIVE | Active count |
|---|---|---|---:|---:|
| S100 sau B100 | K1 v2 100000; K2 v1 150000 | Chưa có | 250000 | 2 |
| S101 sau B101 | K1 v3 110000; K3 v1 40000 | K2 v2 DELETE | 150000 | 2 |

Có thể giữ ba key state ở S101, trong đó K2 không ACTIVE. Số row state có tombstone không phải số đối tượng được tính amount.

Đầu ra của pipeline gồm bảng current entity và một summary ACTIVE. Việc chúng có tổng khớp tại cutoff là điều kiện cần của sản phẩm trong ví dụ.

### 5.4. Delta của B101

Nếu triển khai summary bằng delta so với S100:

```text
Loại K2: -150000
Thêm K3: +40000
K1 tăng 100000 → 110000: +10000
Delta B101 = -100000 VND
250000 - 100000 = 150000 VND
```

Nếu B101 bị cộng delta hai lần, summary thành 50000, trong khi current entity có thể vẫn đúng 150000 nhờ upsert/version. Vì vậy, fact merge chịu replay không tự chứng minh mọi đầu ra aggregate chịu replay.
## 6. Một giao thức ghi đích có ledger trong cùng transaction

### 6.1. Khả năng giả định

Để minh họa, sink của tình huống hỗ trợ atomic transaction bao phủ:

```text
Bảng current entity
Summary ACTIVE
Ledger operation cùng phạm vi ghi
```

Sink còn có cơ chế unique/conditional write và ownership/isolation đủ để hai writer không cùng áp một operation như mới. Engine có quy trình hợp lệ để replay batch từ checkpoint đã hoàn tất và dựng lại state tương ứng.

Những khả năng đó là điều kiện của ví dụ. Nếu warehouse/lakehouse thực tế không hỗ trợ cùng phạm vi transaction hoặc engine không hỗ trợ recovery cần thiết, không được áp mã giả như một bảo đảm có sẵn.

### 6.2. Operation token ổn định qua restart hợp lệ

Ví dụ token của B101:

```text
orders-current / L1 / B101
```

Ledger còn giữ input scope/positions, rule/schema/reference version liên quan và dấu nhận diện nội dung output intent. Cùng token phải ứng với cùng công việc logic theo hợp đồng.

Không tạo token random mới mỗi lần retry. Cũng không cho cùng token đại diện batch khác sau khi đổi checkpoint hoặc phạm vi input.

Một dấu fingerprint chỉ có ích khi phần dữ liệu so sánh và cách canonical hóa được định nghĩa đủ. Metadata lần thử như processed_at có thể đổi; dữ kiện ảnh hưởng kết quả không được tùy tiện loại khỏi so sánh.

### 6.3. Quy tắc transaction của sink

Mã giả cho operation B101:

```text
Kiểm tra quyền sở hữu/phạm vi writer theo giao thức hỗ trợ
Bắt đầu transaction sink với mức phối hợp phù hợp

Nếu token B101 đã COMMITTED:
  xác minh input/rule/output intent tương ứng
  nếu cùng công việc: không áp lại dữ liệu hoặc delta
  nếu khác nội dung: conflict, không tự bỏ qua
Nếu token chưa có:
  kiểm tra base/revision đích và điều kiện ghi còn hợp lệ
  áp current entity bằng entity key/source version/delete-state
  áp summary của B101 đúng một lần trong transaction này
  ghi ledger B101 COMMITTED cùng metadata/evidence

Commit transaction sink
```

Việc ledger cùng dữ liệu commit là điều cốt lõi. Nếu ledger ghi “đã làm” ở commit trước còn dữ liệu ở commit sau, crash có thể làm batch bị skip dù hiệu ứng chưa có.

Điều kiện base/revision và ownership ngăn batch/ảnh cũ ghi đè trạng thái mới ngoài thứ tự. Không dùng một token unique như thay thế cho mọi quy tắc version của sản phẩm.

### 6.4. Quan hệ với checkpoint engine

Một lịch xử lý logic có thể là:

```text
Đọc checkpoint hoàn tất C100: next 4, state S100
Đọc input 4–6, tính state mới S101 và output intent B101
Chuẩn bị/giữ candidate state theo giao thức engine nếu cần
Commit sink current + summary + ledger B101
Hoàn tất checkpoint C101: next 7, state S101, commit evidence phù hợp
```

Giao thức cụ thể có thể dùng prepare/commit khác nhau. Cần dùng API và tích hợp engine được hỗ trợ; không tự sửa dấu complete để làm các bước nhìn như đã xong.

## 7. Sự cố chính: sink đã commit, checkpoint còn C100

### 7.1. Trạng thái sau khi tiến trình dừng

Giả sử sink đã commit B101 đúng:

```text
Current: K1 ACTIVE v3 110000, K3 ACTIVE v1 40000; K2 DELETE v2
Summary: 150000 VND, active count 2
Ledger: orders-current/L1/B101 COMMITTED
Checkpoint hoàn tất mới nhất engine thấy: C100, next 4, state S100
```

Đây là khoảng lỗi dự kiến giữa hai nơi commit. Không được giải quyết bằng cách coi sink chắc chưa ghi hoặc checkpoint chắc đã có state mới.

### 7.2. Phục hồi bằng replay và dựng lại state

Một đường phục hồi hợp lệ trong mô hình:

1. Khôi phục C100 đúng scope, gồm next 4 và S100.
2. Xác minh writer mới có ownership hợp lệ và input 4–6 còn đủ.
3. Xử lý lại B101 với cùng input/rule/reference cần thiết để dựng S101.
4. Đối chiếu token/intent với ledger sink.
5. Nếu B101 đã commit đúng, không áp delta -100000 lần nữa.
6. Hoàn tất C101 với next 7 và S101 bằng giao thức engine.
7. Kiểm tra current/summary và phạm vi công bố.

Nếu engine có candidate state/commit protocol cho phép khôi phục trực tiếp cùng phạm vi, có thể dùng đường đó theo hỗ trợ nền tảng. Không chọn thủ công một phần state mới rồi ghép với metadata cũ.

### 7.3. Hai lỗi phục hồi dễ mắc

**Áp delta lại:** summary từ 150000 xuống 50000, còn current merge có thể vẫn đúng. Một bài kiểm tra chỉ nhìn current rows sẽ bỏ lỗi summary.

**Skip batch rồi chỉ nâng next lên 7:** engine vẫn có S100. Các input sau sẽ được xử lý từ state cũ dù sink đang S101. Đây là checkpoint không nhất quán, không phải phục hồi thành công.

Nhận diện “output đã có” chỉ quyết định hiệu ứng sink cần làm gì. Nó không tự trả lời operator state đã được khôi phục tới đâu.

### 7.4. Ví dụ hậu quả của state cũ

Xét một bước tương lai giả định ngoài bộ sáu record: K1 được cập nhật lên v4 120000. Từ S101 đúng, K1 tăng 110000 → 120000, delta là +10000; summary đúng từ 150000 lên 160000.

Nếu một thiết kế lỗi dùng S100 để tính delta K1, nó thấy 100000 → 120000, tính +20000. Áp delta đó vào sink đang 150000 sẽ ra 170000, sai. Những state thiếu K2 DELETE và K3 cũng chưa được khôi phục.

Ví dụ này chỉ làm rõ hậu quả của việc ghép offset mới với state cũ. Record tương lai không được cộng vào cutoff/kết quả cuối của bộ B100/B101.

## 8. Tính xác định và state phải đi cùng phạm vi input

### 8.1. Replay cùng input chưa chắc cùng kết quả nếu phụ thuộc ngoài đổi

Một phép biến đổi có thể đọc current reference, giờ hiện tại, dịch vụ ngoài hoặc giá trị random. Khi replay, cùng input có thể tạo output khác nếu những phụ thuộc đó không được quản lý.

Cần giữ snapshot/version tham chiếu, rule version và các dữ kiện có thẩm quyền phù hợp với hợp đồng. Nếu chủ đích chạy lại bằng quy tắc mới, đó là một version kết quả/cutover cần quản lý, không tự là retry của intent cũ.

Trong bộ chuẩn không có lookup đổi, nên B101 tái tạo S101 và intent tương ứng. Hệ thống thật phải chứng minh điều kiện này cho từng operator cần thiết.

### 8.2. State dedup, join và window cũng cần phục hồi

Không chỉ aggregate amount mới có state. Một tập event ID dedup, bộ đệm join, session đang mở hoặc watermark theo cơ chế engine đều có thể ảnh hưởng kết quả sau restart.

Nếu chỉ restore bảng current còn mất dedup state, event cũ có thể tạo side effect lặp. Nếu mất join buffer, một phía đến trước có thể không bao giờ được ghép. Checkpoint hợp lệ cần đúng state của graph đang chạy.

### 8.3. Không suy state từ MAX position của active rows

Active rows không bao phủ delete, event đã bị lọc theo phạm vi, transaction không còn hàng ACTIVE hoặc các khoảng chưa hoàn tất. K1 ở version cao không chứng minh mọi record trước đó đã được xử lý.

Cần checkpoint/state hoặc một đường rebuild có phạm vi và evidence. `MAX(updated_at)` hay `MAX(source_position)` ở current table không tự thay được state của pipeline.

### 8.4. Nguồn replay phải còn đủ

Nếu checkpoint C100 cần input 4–6 mà source/raw đã dọn phần đó, ledger sink B101 tồn tại vẫn chưa tự giúp engine dựng S101. Có thể cần state candidate hợp lệ, backup hoặc rebuild/bootstrap theo thiết kế.

Retention cần được tính cùng mục tiêu restore/replay, không chỉ cùng tốc độ xử lý bình thường. Một token checkpoint chỉ hữu ích khi còn đường đọc/state cần để khôi phục.

## 9. Chọn cơ chế ghi theo loại đích

### 9.1. Database/warehouse có transaction phù hợp

Nếu dữ liệu, aggregate và operation ledger có thể commit trong cùng transaction được hỗ trợ, đó là một cách giữ invariant ở sink. Cần mức isolation/unique/conditional write đúng với writer song song.

Một cursor ứng dụng cũng có thể được giữ cùng dữ liệu trong một thiết kế phù hợp. Nhưng cursor đó không tự chứa mọi operator state của engine. Nếu state ở hệ khác, vẫn cần giao thức khôi phục nhất quán.

Không suy mọi warehouse đều có cùng phạm vi transaction hoặc cùng khả năng áp transaction nhiều bảng.

### 9.2. Lakehouse table commit

Một định dạng/engine có thể cung cấp snapshot/commit metadata, transaction/operation identity hoặc cơ chế retry riêng. Cần hiểu phạm vi từng bảng, catalog, engine và thời hạn giữ evidence.

Nếu fact và summary commit thành hai bảng độc lập, không tự coi chúng atomic chỉ vì cùng một job. Có thể cần staging, version manifest hoặc công bố chỉ khi đủ tập theo một thiết kế cụ thể.

Ghi qua giao thức tương thích với delete/update/metadata bảng. Không đọc hoặc sửa trực tiếp tệp nền để bỏ qua commit semantics.

### 9.3. File/object output

Ghi file với tên mới mỗi lần retry có thể tạo nhiều bản cùng dữ liệu. Tên xác định hoặc file đã tồn tại cũng chưa tự chứng minh tập file đầy đủ, đúng nội dung và đã được công bố nguyên tử.

Có thể cần manifest, commit protocol và cơ chế reader chỉ dùng tập được xác nhận theo engine/sink. Không tự mô phỏng một table transaction bằng vài lệnh file rồi coi mọi reader cùng thấy một snapshot.

### 9.4. API ngoài hoặc hiệu ứng không rollback

Một API gửi thông báo/thực hiện tác động ngoài có thể đã thành công dù caller timeout. Engine checkpoint hoặc abort batch không tự hoàn tác tác động đó.

Cần operation identity, recipient-side idempotency khi có hoặc một workflow/intent bền vững với trạng thái chưa rõ được quản lý. Nếu nền tảng ngoài không cung cấp bảo đảm cần thiết, phải nêu giới hạn thay vì gọi toàn pipeline exactly once.

## 10. Nhiều sink và công bố sản phẩm

### 10.1. Một sink hoàn tất chưa tự đủ toàn tập

Ví dụ current table đã commit nhưng audit hoặc search index chưa xong. Nếu checkpoint đại diện “đã công bố mọi đích”, nó không được tiến chỉ từ current table.

Một kiến trúc khác có thể cho checkpoint đại diện primary effect cùng secondary intent bền vững. Khi đó secondary có tiến độ riêng, và sản phẩm cần nó vẫn pending cho tới khi đủ.

### 10.2. Durable intent/outbox là một cách tách ranh giới

Nếu primary sink hỗ trợ, có thể ghi dữ liệu cùng intent cho secondary trong một transaction. Worker khác thực hiện intent với identity/giao thức chịu retry.

Điều đó không làm secondary xảy ra đồng thời. Nó bảo vệ việc phải làm còn lại và đường tiếp tục. READY/publication phải có điều kiện phù hợp với phần bất đồng bộ.

Không ghi một cờ “sẽ làm” vào RAM rồi advance checkpoint như thể intent đã bền vững.

### 10.3. Staging và manifest phiên bản

Một thiết kế có thể ghi các phần của một output version vào staging rồi công bố manifest chỉ khi đủ tập và kiểm tra đạt. Reader phải tuân thủ version/manifest đó để có ý nghĩa.

Cần xử lý crash trước/sau từng commit, dữ liệu orphan, retry và cleanup. Marker cuối không tự làm các ghi trước atomic nếu reader vẫn đọc staging chưa đủ.

### 10.4. Không dùng transaction hẹp để khẳng định rộng

Broker transaction có thể bao phủ output broker và tiến độ input trong một giao thức được hỗ trợ; nó không tự bao phủ mọi bảng ngoài. Transaction một bảng lakehouse không tự bao phủ hai bảng hoặc API ngoài.

Nêu phạm vi bảo đảm theo effect, identity, state và recovery thực tế. Các phần ngoài cần idempotency/coordination hoặc giới hạn sản phẩm riêng.

## 11. Ownership và writer cũ đang bay

### 11.1. Restart không tự dừng hiệu ứng của lần chạy trước

Một worker bị mất kết nối hoặc bị thay owner vẫn có thể còn request sink đang thực thi. Nếu writer mới tiếp tục, hai bên có thể cùng thấy checkpoint cũ và cố áp batch.

Cần cơ chế lease/generation/fencing, transaction, unique operation token và version/revision phù hợp. Một lease hết hạn trong orchestrator không tự ngăn đích nhận một write cũ nếu đích không kiểm tra điều kiện đó.

### 11.2. Version entity chưa bảo vệ mọi output

K1 source version có thể ngăn ảnh v2 ghi đè v3. Nhưng summary tuyệt đối 250000 của B100 vẫn có thể ghi đè summary 150000 của B101 nếu không có product revision/ownership condition.

Idempotency theo token B101 ngăn lặp B101, còn chống bản cũ khác token cần quy tắc thứ tự/cutoff riêng. Hai lớp bổ sung nhau.

### 11.3. Callback/commit cũ phải thuộc đúng owner

Một phản hồi thành công hoặc retry callback có thể về sau khi ownership đã đổi. Không cho metadata cũ tự đánh dấu checkpoint mới hoặc cập nhật trạng thái phạm vi không còn thuộc worker.

Dùng cơ chế phối hợp của engine/sink thay vì một biến local MAX offset. Mỗi nơi cần biết ai còn có quyền commit và đề xuất thuộc lineage/generation nào.

## 12. Checkpoint lineage, reset và tương thích

### 12.1. Batch ID chỉ duy nhất trong phạm vi được bảo đảm

B101 trong lineage L1 không tự là B101 của một pipeline/checkpoint mới. Nếu xóa checkpoint rồi số batch bắt đầu lại, token cũ có thể va chạm với công việc khác.

Ngược lại, tạo lineage/token mới cho cùng input không tự làm ledger cũ chống lặp delta: sink có thể coi đó là operation mới. Reset cần một kế hoạch rebuild/output version hoặc cơ chế business idempotency xuyên lineage phù hợp.

Không dùng “đổi tên checkpoint” như một cách recovery chung.

### 12.2. Thay code/schema/key có thể đổi state semantics

Checkpoint cũ có thể không tương thích khi đổi source scope, operator graph, schema state, key, window hoặc quy tắc chuẩn hóa. Cần quy trình chuyển đổi/rebuild được engine hỗ trợ.

Không giữ token cũ rồi cho nó đại diện output intent khác; ledger phải phát hiện conflict hoặc quy trình cutover phải tách version đúng nghĩa.

### 12.3. Một nguồn sự thật có thể giải thích

Tài liệu vận hành cần nói checkpoint nào là nguồn khởi động lại, sink metadata nào xác nhận hiệu ứng và cách giải quyết khi chúng lệch.

Không chọn mốc lớn nhất giữa engine, broker và sink để “an toàn hơn”. Mốc lớn có thể bỏ state/input cần; mốc nhỏ tạo replay mà sink phải chịu được.
## 13. Retention và restore là một phần của giao thức

### 13.1. Giữ đủ những thứ làm đường phục hồi hoạt động

Phục hồi có thể cần source/raw, checkpoint state, operation ledger, sink commit metadata, schema/rule/reference version và tombstone/entity version. Retention của chúng phải phù hợp với khoảng replay/restore được hỗ trợ.

Nếu raw còn nhưng reference snapshot đã mất, replay có thể không tái tạo intent cũ. Nếu checkpoint còn nhưng source positions đã hết hạn, state chưa chắc dựng tiếp được. Nếu ledger đã dọn, không thể tự suy operation chưa từng xảy ra.

Không chỉ bảo vệ một file checkpoint rồi coi khả năng recovery đã được giữ.

### 13.2. Ledger nhỏ không có nghĩa được xóa tùy ý

Việc batch đã có checkpoint hoàn tất có thể là một điều kiện cho cleanup, nhưng còn phải xét checkpoint backup, mục tiêu restore, replay/backfill và cách sink giữ history theo hợp đồng.

Một bản backup cũ có thể cần replay operation trước mốc live hiện tại. Nếu evidence chống lặp đã bị dọn, kế hoạch restore cần một cơ chế thay thế hoặc một rebuild/version mới, không mặc định đường cũ vẫn an toàn.

Đừng giữ mọi thứ vô hạn chỉ để khỏi quyết định. Định nghĩa thời hạn, owner, phạm vi phục hồi và tiêu chí cleanup có thể kiểm chứng.

### 13.3. Restore sink và restore engine phải tương thích

Nếu engine ở C101/S101 nhưng sink được restore về B100, job đọc từ next 7 sẽ không tự áp lại B101. Nếu sink ở B101 nhưng engine về C99, replay rộng hơn cần idempotency/state rebuild đúng phạm vi.

Ledger, current table và summary cũng cần snapshot tương thích. Ledger nói B101 đã commit trong khi dữ liệu bị restore về trước có thể làm operation bị skip sai nếu không có kế hoạch repair.

Không coi “restore database thành công” hoặc “load checkpoint thành công” là đủ cho toàn pipeline. Cần đối chiếu quan hệ giữa các thành phần.

### 13.4. Source/raw gap cần đường recovery khác

Nếu input cần không còn, xem candidate state hợp lệ, backup/export còn đủ hoặc bootstrap/rebuild theo engine/sink. Snapshot current có thể dựng một projection nhưng không tự phục hồi mọi event history hoặc state của operator khác.

Ghi rõ phần nào khôi phục được và giới hạn nào còn lại. Không nhảy tới latest rồi công bố dữ liệu đầy đủ chỉ vì job hết báo lỗi.

### 13.5. Mục tiêu phục hồi phải theo sản phẩm

Thời gian restart process chưa phải RTO của dữ liệu nếu còn replay, đối soát hoặc model downstream chưa công bố. Phần có thể mất/chưa phục hồi cũng phải gắn với scope dữ liệu/sản phẩm được cam kết.

Tính cả khôi phục state, xác minh sink, đọc lại nguồn/raw, catch-up, kiểm tra và công bố. Dự báo cần khả năng xử lý mới so với tải nguồn tiếp tục phát, không chỉ tốc độ đọc lại khi nguồn đứng yên.

## 14. Runbook khi checkpoint và sink không khớp

### 14.1. Thu thập đúng identity và mốc quan sát

Xác định pipeline, source/epoch/scope, checkpoint lineage, checkpoint hoàn tất mới nhất và sink/output version. Kiểm tra rule/schema/reference compatibility và thời điểm evidence được đọc.

Ghi ownership/run hiện tại cùng những writer cũ có thể còn đang bay. Không bắt đầu replay hoặc advance cursor khi chưa biết ai có quyền commit phạm vi đó.

### 14.2. Xác định trạng thái thực của hiệu ứng

Đọc ledger/operation/commit metadata authoritative theo khả năng đích. Phân biệt chưa có, đã commit cùng intent, conflict và chưa rõ do lỗi quan sát.

Một SELECT lỗi do quyền/network không chứng minh operation chưa có. Một dòng log “write sent” không chứng minh đã commit.

Nếu commit timeout, dùng đường recovery được hỗ trợ hoặc idempotent apply đủ mạnh. Không tự chọn replay append mới hoặc skip toàn batch dựa trên suy đoán.

### 14.3. Chọn đường phục hồi khớp state

Nếu sink chưa commit và checkpoint chưa hoàn tất, replay từ checkpoint hợp lệ theo giao thức. Nếu sink đã commit nhưng checkpoint cũ, khôi phục state tương ứng bằng replay/candidate state được hỗ trợ rồi ngăn hiệu ứng sink lặp.

Nếu checkpoint đã tiến nhưng sink thiếu, kiểm tra có intent/staging bền vững bảo vệ phần còn phải làm không. Nếu không, đó là một phạm vi cần repair/rebuild có evidence, không phải chỉ tiếp tục đọc input mới.

Nếu cùng token khác intent, dừng xử lý phạm vi conflict để tìm nguyên nhân lineage, batch mapping, rule/reference hoặc dữ liệu mâu thuẫn. Không tạo token mới chỉ để tránh kiểm tra conflict.

### 14.4. Áp giới hạn trong lúc điều tra

Giới hạn input/in-flight hoặc tạm dừng phạm vi theo cơ chế được hỗ trợ nếu cần bảo vệ state, sink và evidence. Giữ đường replay còn đủ; theo dõi source/raw retention cùng dung lượng checkpoint/ledger.

Backpressure có thể chuyển phần chờ về broker/nguồn. Một queue RAM nhỏ hơn không tự làm tổng backlog ít hơn hoặc retention an toàn hơn.

Nếu phải thay cấu hình/ownership, ghi lý do và phạm vi để phản hồi cũ không làm tiến độ mới bị ghi đè.

### 14.5. Hoàn tất bằng đối soát dữ liệu và phạm vi

Với bộ chuẩn, cần kiểm tra:

```text
Checkpoint hoàn tất: C101, next 7, state S101 theo giao thức engine
Current: K1 v3 110000 ACTIVE, K3 v1 40000 ACTIVE
Delete-state: K2 v2 không ACTIVE, đủ để chống bản cũ phát lại
Summary: 150000 VND, active count 2
Operation B101: committed đúng input/rule/intent, không áp lại delta
Output publication: chỉ READY theo các điều kiện downstream đã định nghĩa
```

Không kiểm tra mỗi summary hoặc mỗi checkpoint. Cả dữ liệu đích, state và phạm vi input phải cùng giải thích được một kết quả.

## 15. Quan sát tiến độ phối hợp

### 15.1. Các nhóm metric/evidence

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Source head/read/raw/applied positions | Công việc đang chậm ở ranh giới nào? |
| Checkpoint candidate/completed và tuổi mốc | Engine đã có state phục hồi hợp lệ tới đâu? |
| Checkpoint duration/size/failure | State/checkpoint có là nút thắt hoặc bị lỗi không? |
| Sink operation prepared/committed/unknown | Hiệu ứng đích đã được xác nhận tới đâu? |
| Ledger duplicate/conflict | Replay cùng intent hay token đang bị dùng sai? |
| In-flight/retry/backpressure | Có bao nhiêu phần đang bay và tài nguyên được giới hạn không? |
| State recovery/rebuild/catch-up | Job mới chạy lại hay đã thực sự bắt kịp? |
| Oldest pending và khoảng chưa giải thích | Có phần cũ bị che bởi tiến độ lớn nhất không? |
| Entity version/delete và aggregate checks | Dữ liệu có giữ đúng trạng thái/đóng góp không? |
| Retention/headroom | Các đường cần cho recovery còn đủ không? |
| Published cutoff/freshness | Người dùng đã nhận phạm vi nào? |
| Metric sample age/scope coverage | Kết luận dựa trên dữ kiện mới và đầy đủ đến mức nào? |

Các tên/khả năng metric cụ thể phụ thuộc engine và sink. Thiếu số đo cần được đánh dấu là không biết, không thay bằng 0 hoặc một trạng thái an toàn giả.

### 15.2. Không dùng MAX để che phần chưa hoàn tất

Checkpoint mới nhất được gửi yêu cầu không tự là checkpoint hoàn tất. Operation token lớn nhất trong ledger không tự chứng minh các batch trước đủ; entity version lớn nhất không tự là source frontier.

Cần trạng thái hoàn tất và quan hệ phạm vi theo giao thức. Với nhiều partition, giữ vector/checkpoint cut và các khoảng pending phù hợp.

Một summary tổng khớp cũng chưa thay evidence từng operation. Hai lỗi có thể bù nhau hoặc state mới có thể che một event chưa được xử lý theo hợp đồng.

### 15.3. Evidence cần có lineage và độ mới

Ghi run/attempt, pipeline/lineage, batch/operation, source scope, rule/reference version và ownership ở hệ thống log/trace phù hợp. Không biến mọi event/token thành metric label có cardinality không giới hạn.

Đặt deployment, reset, restore, cleanup và backfill cạnh timeline. Nếu progress nhảy sau reset, cần biết đó là xử lý đủ hay đổi phạm vi.

### 15.4. Cảnh báo gắn với hành động

Phân biệt checkpoint failure, sink commit unknown, ledger conflict, retention risk, state recovery chậm và product freshness. Chúng cần owner và hành động khác nhau.

Ngưỡng phải xét thời gian phát hiện/điều tra/recovery trước khi mất nguồn/evidence hoặc chạm tài nguyên. Không chỉ chọn một số phút job chưa checkpoint mà bỏ qua lượng input/in-flight và replay budget thực.

## 16. Spark, dbt, lakehouse và DataOps

### 16.1. Spark và tích hợp sink được hỗ trợ

Khi dùng Spark hoặc engine stateful tương tự, xác minh cách nguồn, operator state, checkpoint và sink được phối hợp trong chế độ thực tế. Một hàm ghi do ứng dụng tự gọi có thể cần idempotency/transaction riêng.

Không suy engine retry task đồng nghĩa mọi lời gọi SQL/API bên trong chỉ có hiệu ứng một lần. Cũng không tự skip batch đã thấy ở đích nếu engine chưa có cách khôi phục state tương ứng.

Nếu dùng batch ID/operation token do engine cung cấp, hiểu phạm vi duy nhất, vòng đời checkpoint và điều kiện reset. Nâng cấp graph/schema/state cần quy trình compatibility của engine.

### 16.2. Lakehouse table protocol và nhiều bảng

Dùng engine/giao thức bảng/catalog tương thích cho append/upsert/delete và commit. Operation identity hoặc commit metadata, nếu có, phải được hiểu đúng phạm vi và thời hạn giữ.

Một snapshot committed của fact table không tự chứng minh summary table đã commit cùng batch. Nếu không có transaction chung, cần versioning/staging/publication design và reader tuân thủ nó.

Không trực tiếp sửa file nền hoặc marker nội bộ để ghép các version thành một kết quả trông đúng. Recovery cần đi qua giao thức được hỗ trợ.

### 16.3. dbt và downstream theo phạm vi đã xác nhận

Các model dbt có thể bắt đầu từ current/event history/aggregate đã áp. Cần biết input cutoff và phần pending, không dùng checkpoint capture làm cờ đủ toàn bộ model.

Khi recovery/redrive sửa một phạm vi cũ, incremental model cần nhận affected scope hoặc commit/revision tương ứng. Chỉ lọc business timestamp mới hơn lần chạy trước có thể bỏ bản sửa.

Model cũng phải biết đầu vào là ảnh aggregate hay delta. Append mọi ảnh summary rồi SUM sẽ nhân đóng góp ngay cả khi checkpoint/sink upstream đều đúng theo hợp đồng của họ.

### 16.4. Điều phối và DataOps

Quản lý owner của source/raw, engine state, sink, ledger và sản phẩm. Live, backfill và restore cần phối hợp quyền ghi và ngân sách, không chỉ có tên job khác nhau.

Lưu cấu hình, compatibility, reset/restore procedure và tiêu chí dữ liệu cho từng đường recovery. Lineage nối output với input/state/operation evidence giúp điều tra sự cố giữa hai commit.

Automation có thể thu thập evidence và thực hiện thao tác trong phạm vi được phép. Không dùng một quy tắc “checkpoint lỗi” tự xóa state, đổi lineage hoặc commit latest để làm job xanh.

## 17. Bộ tình huống nghiệm thu

Các ca sau là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả thực nghiệm đã chạy. Mỗi ca cần trạng thái đầu, lịch thao tác, điểm dừng, kỳ vọng và cách khôi phục môi trường.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Dừng sau đọc, trước state/hiệu ứng bền vững | Replay từ checkpoint hợp lệ còn đủ input |
| Candidate state có nhưng sink chưa commit | Không chọn state mới như đã hoàn tất tùy ý |
| Sink timeout chưa rõ | Xác minh/áp lại theo protocol, không tự coi chưa ghi |
| Sink B101 commit, checkpoint C100 | State được dựng thành S101, sink không áp delta lần hai |
| Chỉ skip B101 ở output | Không advance next 7 với S100 còn cũ |
| Fact merge chịu replay nhưng summary dùng delta | Invariant current/summary phát hiện double delta |
| Replay bản cũ sau DELETE | K2 không ACTIVE trở lại |
| Hai writer tranh cùng operation | Unique/transaction/fencing giữ đúng phạm vi commit |
| Writer cũ gửi summary B100 sau B101 | Product revision/ownership ngăn rollback kết quả |
| Một trong nhiều sink thất bại | Pending/intent được giữ, sản phẩm không READY ngoài hợp đồng |
| Restore engine và sink lệch mốc | Recovery đối chiếu và sửa đúng state/dữ liệu/cursor |
| Xóa checkpoint hoặc lineage mới | Không mặc định batch token cũ/mới có cùng semantics |
| Reference/rule đổi khi replay | Intent conflict hoặc version cutover được xử lý rõ |
| Input/evidence đã hết retention | Phát hiện giới hạn recovery, không nhảy latest rồi báo đủ |

Bộ chuẩn cần có C101/next 7/S101 nhất quán, current ACTIVE 150000 với K1/K3 đúng version, K2 DELETE v2 và summary 150000/count 2. Ledger B100/B101 chỉ cho phép hiệu ứng mỗi operation đúng hợp đồng dù số lần thử có thể tăng.

Nếu giữ event history, sáu source event logic vẫn là sáu sự kiện; replay attempts không tạo phát sinh mới. Raw/read attempts có thể được ghi thêm tùy kiến trúc, nên không dùng count attempt thay count business.

Kiểm thử hữu hạn không thay bảo đảm của engine/sink hoặc chứng minh mọi lịch lỗi và đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Checkpoint chứa gì

Vì sao chỉ giữ next_position không đủ cho một pipeline aggregate/join/dedup có state? Candidate checkpoint khác checkpoint hoàn tất thế nào?

Có được lấy một file state mới nhất rồi ghép với offset ở broker dashboard để khôi phục không?

### Bài 2: Tính dữ liệu chuẩn

Sau B100, current ACTIVE và tổng là gì? Sau B101, key nào còn ACTIVE, key nào cần delete-state, tổng và active count là bao nhiêu?

Tính delta B101 từ các thay đổi. Nếu delta đó bị áp hai lần vào summary từ mốc 250000 thì kết quả sai là bao nhiêu?

### Bài 3: Sink xong, checkpoint cũ

Sink đã commit B101, ledger đúng, checkpoint hoàn tất mới nhất là C100. Cần làm những việc nào để tiếp tục an toàn?

Vì sao không được chỉ áp output lần nữa? Vì sao cũng không được chỉ skip B101 rồi nâng next từ 4 lên 7 mà giữ S100?

### Bài 4: Token và conflict

Token `orders-current/L1/B101` đã committed nhưng lần thử mới tạo output intent khác. Có được coi là duplicate rồi bỏ qua không? Có nên tạo token random mới để vượt conflict không?

Xóa checkpoint rồi batch ID bắt đầu lại có thể làm token sai thế nào? Tạo lineage mới cho cùng input có tự chống delta lặp không?

### Bài 5: Ranh giới atomic

Giả sử current, summary và ledger không thể commit cùng transaction ở nền tảng đang dùng. Có được áp nguyên giao thức giả của bài như bảo đảm atomic nhiều bảng không?

Có thể xem xét những kiến trúc thay thế nào? Nếu primary data và secondary intent cùng bền vững nhưng secondary chưa thực hiện, checkpoint và READY nên diễn tả khác nhau ra sao?

### Bài 6: Restore lệch mốc

Engine ở C101/S101 nhưng sink restore về sau B100. Nếu chỉ đọc tiếp từ next 7 thì phần nào không tự trở lại?

Sink ledger restore khác mốc với dữ liệu có thể gây lỗi gì? Cần phối hợp những thành phần nào và đối soát theo scope nào?

### Bài 7: Downstream và giám sát

Checkpoint/apply đã đủ nhưng một model downstream chưa xử lý correction ở kỳ cũ. Có đủ nói sản phẩm đã READY không?

Nêu các bằng chứng cần quan sát để phân biệt source chậm, state chưa phục hồi, sink commit chưa rõ và publication còn pending. Vì sao metric thiếu không được thay bằng lag 0 hoặc trạng thái COMPLETE?

## 19. Gợi ý tự đối chiếu

**Bài 1:** State giữ thông tin các key, aggregate, bộ đệm join, dedup, tiến độ thời gian hoặc metadata cần cho kết quả tiếp theo. Offset đúng mà state sai vẫn cho dữ liệu sai. Candidate có thể mới là một phần/chuẩn bị; phải dùng dấu hoàn tất và recovery protocol của engine. Không ghép thủ công file/offset khác mốc chỉ vì tên hoặc số trông mới hơn.

**Bài 2:** B100 có K1 ACTIVE v2 100000 và K2 ACTIVE v1 150000, tổng 250000/count 2. B101 có K1 v3 110000 và K3 v1 40000 ACTIVE; K2 DELETE v2 cần giữ evidence, tổng 150000/count 2. Delta là `-150000 + 40000 + 10000 = -100000`. Áp hai lần cho summary từ 250000 ra 50000, sai dù current merge có thể vẫn đúng.

**Bài 3:** Khôi phục đúng C100/S100 và ownership, đọc/replay B101 hoặc candidate state hợp lệ theo hỗ trợ để dựng S101, xác minh ledger/intent và không tạo thêm hiệu ứng sink, rồi hoàn tất C101 với next 7 cùng S101. Áp delta lại làm summary sai; chỉ skip output/input làm state cũ không khớp offset và ảnh hưởng batch tương lai. Nhận diện sink đã commit không thay việc phục hồi state.

**Bài 4:** Cùng token khác intent là conflict cần điều tra source scope/batch mapping/rule/reference/lineage; không bỏ qua hoặc tạo token mới để che lỗi. Batch ID có thể chỉ duy nhất trong lineage nên reset có thể va chạm với operation cũ. Lineage mới lại có thể làm cùng input thành token mới và delta bị áp lại nếu không có rebuild/output version hoặc business idempotency phù hợp.

**Bài 5:** Không được khẳng định transaction rộng hơn khả năng nền tảng. Có thể cân nhắc sink protocol được hỗ trợ, staging/manifest phiên bản, primary transaction cùng durable intent/outbox hoặc thiết kế idempotent/coordination có phạm vi rõ. Checkpoint có thể khẳng định primary và intent đủ bền vững; sản phẩm cần secondary vẫn pending tới khi secondary/công bố đạt điều kiện.

**Bài 6:** B101 ở input 4–6 sẽ không tự được áp lại nếu chỉ đọc từ 7, nên sink còn current/summary cũ. Ledger nói đã làm trong khi dữ liệu thiếu có thể làm replay bị skip; dữ liệu có mà ledger cũ có thể gây áp lặp nếu không bảo vệ. Cần snapshot sink, ledger, checkpoint state, source/raw, rule/reference/schema version, ownership và replay cutoff tương thích; đối soát key/version/delete, summary và phạm vi input/state.

**Bài 7:** Chưa đủ nếu model/correction là phần bắt buộc của sản phẩm. Cần source/read/raw/applied scope, checkpoint hoàn tất và state recovery, sink operation/commit evidence, pending/unknown, retention cùng published cutoff/freshness. Metric thiếu là không biết trạng thái hiện tại, không phải đã hoàn tất; thay bằng 0/COMPLETE có thể che đúng phần đang lỗi hoặc chưa được quan sát.

## 20. Ghi nhớ

Checkpoint, operator state và sink commit phải cùng giải thích được một phạm vi input. Replay sau khi sink đã ghi cần vừa ngăn hiệu ứng lặp vừa đưa state xử lý tới mốc tương ứng; chỉ làm một trong hai vẫn có thể sai.

Chọn cơ chế ghi theo semantics đầu ra và khả năng engine/sink thực tế. Giữ identity, ownership, ledger/commit evidence, retention và quy trình restore để job không chỉ chạy lại được mà dữ liệu cũng tiếp tục đúng sau sự cố.