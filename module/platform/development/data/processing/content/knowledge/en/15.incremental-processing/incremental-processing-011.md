# Ghi nhận phiên bản thuật toán để xác định dữ liệu cần tái xử lý

> **Chương:** Xử lý tăng dần  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Ghi nhận chính xác phiên bản của thuật toán, tham số và những phụ thuộc đã tạo ra kết quả; phát hiện phạm vi dữ liệu bị ảnh hưởng khi quy tắc thay đổi; tái xử lý có chọn lọc thay vì chạy lại vô điều kiện; kiểm chứng tính đầy đủ và khả năng phục hồi của batch, streaming và hệ xử lý phân tán.

Một pipeline tính phí xử lý thanh toán đang dùng **5%** cho mọi sản phẩm. Sau khi thay đổi chính sách, nhóm sản phẩm **A** dùng **6%** kể từ ngày 01/11/2026, trong khi nhóm B và C vẫn giữ **5%**. Nếu một tháng có 100 triệu giao dịch, liệu phải xử lý lại cả 100 triệu dòng, hay chỉ những giao dịch nhóm A thuộc thời gian có hiệu lực?

Câu trả lời phụ thuộc vào điều pipeline có thể chứng minh: **dòng đầu ra nào được tạo bởi quy tắc nào, với input và phụ thuộc nào, và thay đổi mới tác động tới dòng nào**. Một nhãn release như v2 chỉ cho biết có bản phát hành mới; muốn tái xử lý tăng dần an toàn, cần thêm thông tin về **ngữ nghĩa thay đổi** và **lineage của kết quả**.

Bài này gắn việc ghi nhận phiên bản thuật toán với thiết kế normalize, filter, map, join, grouping và aggregate trong Java Collections/Stream API, sau đó mở rộng sang batch, streaming, event time, state, checkpoint, backpressure, lỗi và kiểm chứng.

## 1. Ba câu hỏi phải trả lời trước khi chạy backfill

Đối với bất kỳ artifact đã công bố nào, hãy trả lời:

1. **Nó được tạo bằng cách nào?** Thuật toán, cấu hình, schema, quy tắc làm tròn, bảng tham chiếu, mã triển khai và thời điểm hiệu lực.
2. **Nó phụ thuộc vào dữ liệu nào?** Input snapshot, source offsets, sự kiện logic, partition/ngày, dimension version và nhóm/window.
3. **Nếu một phụ thuộc thay đổi, kết quả nào có thể thay đổi?** Các bản ghi, nhóm tổng hợp, partition ngày, cửa sổ và kết quả downstream cần invalidate hoặc rebuild.

Một phép xử lý tăng dần tốt chỉ bỏ qua dữ liệu khi có **bằng chứng rằng kết quả vẫn tương đương dưới quy tắc mới**, không phải vì file đã được xử lý một lần.

### Kết quả có thể lỗi thời dù input không đổi

Ví dụ một giao dịch 100 USD thuộc nhóm A đã được tính phí 5 USD từ tháng trước. Input vẫn y nguyên, nhưng thuật toán mới cho phí 6 USD. Hệ thống dựa duy nhất vào cột input.updated_at sẽ **không phát hiện** phải tính lại giao dịch ấy.

Ngược lại, một bản phát hành mới chỉ thay log hoặc cải thiện hiệu năng mà không đổi kết quả số học có thể **không cần** backfill dữ liệu nghiệp vụ. Điều này phải được chứng minh qua contract/test, không suy từ việc commit hash thay đổi hay không.

## 2. Phân biệt những loại phiên bản thường bị trộn lẫn

| Loại phiên bản | Câu hỏi | Ví dụ | Khi nào tác động kết quả? |
| --- | --- | --- | --- |
| Algorithm / semantic version | Phép biến đổi nghiệp vụ là gì? | fee-rule-v1, fee-rule-v2 | Khi logic hoặc semantics thay đổi |
| Code/build version | Binary/commit nào đã chạy? | build-20261129-a1 | Có thể đổi code mà kết quả không đổi, hoặc ngược lại nếu phụ thuộc đổi |
| Configuration/parameter version | Tham số nào đã dùng? | rate(A)=0.05 → 0.06 | Khi dữ liệu nằm trong phạm vi tham số thay đổi |
| Input snapshot/version | Dữ liệu nguồn nào đã được đọc? | payments-snapshot-072 | Khi bổ sung, sửa, xóa hoặc backfill nguồn |
| Schema/normalization version | Diễn giải trường và kiểu dữ liệu như thế nào? | amount-v3, units-v2 | Khi phép parse/convert/rounding thay đổi |
| Reference-data version | JOIN với dimension/tỷ giá nào? | catalog-snapshot-44 | Khi khóa và mốc hiệu lực của tham chiếu thay đổi |
| Window/cutoff version | Cửa sổ, timezone, lateness policy nào? | window-rules-v4 | Khi phân bổ sự kiện sang nhóm/window thay đổi |
| Output dataset revision | Bản dữ liệu nào đang được công bố? | fees-daily-r7 | Khi publish, replace hoặc correction |
| Checkpoint/source position | Xử lý đã đi tới đâu? | partition 0 nextOffset 1205 | Phục vụ phục hồi, không đồng nghĩa phiên bản thuật toán |

**Algorithm version khác input version.** Input có thể không đổi trong khi logic thay đổi; logic có thể không đổi nhưng dimension lịch sử được sửa, yêu cầu tái xử lý.

**Build version khác semantic version.** Cùng code binary nhưng cấu hình tỷ lệ khác vẫn có thể tạo kết quả khác. Ngược lại, hai build khác nhau có thể thực hiện đúng cùng một quy tắc.

**Checkpoint khác algorithm version.** Commit offset mới hơn không chứng minh output của quá khứ đã được tính theo luật mới. Tái xử lý lịch sử thường là một quy trình riêng, không phải việc tự lùi consumer chính về offset 0.

## 3. Một bộ dữ liệu kiểm chứng xuyên suốt

Xét các thanh toán đã được chuẩn hóa về **USD**, cùng chính sách làm tròn phí tới hai chữ số theo **HALF_UP** sau khi nhân từng khoản. Một eventId nhận diện một thanh toán logic trong phạm vi nguồn của bài.

| Dòng nguồn | eventId | Ngày UTC | Category | Amount (USD) | Ghi chú |
| ---: | --- | --- | --- | ---: | --- |
| 1 | P01 | 2026-11-26 | A | 100.00 | Hợp lệ |
| 2 | P02 | 2026-11-26 | B | 200.00 | Hợp lệ |
| 3 | P03 | 2026-11-27 | A | 50.00 | Hợp lệ |
| 4 | P04 | 2026-11-27 | C | 80.00 | Hợp lệ |
| 5 | P05 | 2026-11-28 | A | 120.00 | Hợp lệ |
| 6 | P06 | 2026-11-28 | B | 60.00 | Hợp lệ |
| 7 | P07 | 2026-11-28 | A | 30.00 | Hợp lệ |
| 8 | P08 | 2026-11-29 | B | 40.00 | Hợp lệ |
| 9 | P03 | 2026-11-27 | A | 50.00 | Replay dòng 3 |

Ta có **9 dòng nguồn, 8 event logic duy nhất, 1 replay**. Không được tính phí hai lần cho P03.

**Quy tắc v1:** Mọi category A/B/C tính 5% số tiền.

**Quy tắc v2:** Từ ngày 01/11/2026, category A tính 6%; B và C vẫn 5%. Phương thức làm tròn, đơn vị USD, dữ liệu tham chiếu và các thành phần logic khác được giả định **không đổi** trong bài toán cụ thể này.

| eventId | Category | Fee v1 | Fee v2 | Cần tính lại phần tử? |
| --- | --- | ---: | ---: | --- |
| P01 | A | 5.00 | 6.00 | Có |
| P02 | B | 10.00 | 10.00 | Không, nếu chứng minh tương đương |
| P03 | A | 2.50 | 3.00 | Có |
| P04 | C | 4.00 | 4.00 | Không, nếu chứng minh tương đương |
| P05 | A | 6.00 | 7.20 | Có |
| P06 | B | 3.00 | 3.00 | Không, nếu chứng minh tương đương |
| P07 | A | 1.50 | 1.80 | Có |
| P08 | B | 2.00 | 2.00 | Không, nếu chứng minh tương đương |
| **Tổng** | | **34.00** | **37.00** | **4 trong 8 event** |

Chênh lệch tiền phí toàn bộ snapshot là **+3.00 USD**. Tuy nhiên, còn phải xem đầu ra được lưu **theo từng event** hay **theo ngày**; đó là hai mức invalidation khác nhau.

## 4. Phiên bản thuật toán phải gắn với ngữ nghĩa, không chỉ là nhãn

Một tên như **fee-rule-v2** phải dẫn tới đặc tả có thể tái dựng. Ví dụ manifest logic:

~~~yaml
algorithm:
  name: payment-fee
  semanticVersion: fee-rule-v2
  codeBuild: build-example-20261129
  effectiveFrom: "2026-11-01"
  parameters:
    categoryRates:
      A: "0.06"
      B: "0.05"
      C: "0.05"
    rounding: HALF_UP
    scale: 2
  currency: USD
  inputContract: payments-clean-v3
  categoryReference: catalog-snapshot-44
  timezone: UTC

execution:
  inputSnapshot: payments-snapshot-072
  cutoff: "2026-11-30T00:00:00Z"
  runId: fee-backfill-017

output:
  dataset: fees-per-payment
  targetRevision: fees-r7
  publishState: STAGED
~~~

Đây là minh họa manifest; **không phải** metadata YAML của bài học cần sửa. Trong hệ thật, mỗi trường nên lấy từ hệ quản lý cấu hình/artifact có quyền truy cập rõ ràng.

### Những thứ tối thiểu phải ghi lại

- **Tên thuật toán và semantic version:** định danh bộ quy tắc nghiệp vụ.
- **Code artifact/build ID:** biết bản triển khai nào thực sự chạy.
- **Tham số chuẩn hóa:** ngưỡng, hệ số, rounding, precision, timezone và quy tắc lọc.
- **Schema và mapping:** phiên bản parser, unit conversion, event identity, dedup policy.
- **Reference data:** snapshot/version của danh mục, tỷ giá, hệ số hoặc mô hình ML khi join/enrich.
- **Input boundary:** snapshot ID, partition/range, cutoff hoặc source position đúng phạm vi.
- **Output key và revision:** biết artifact nào được tạo, có thay thế cái gì, và đã publish chưa.
- **Lineage:** các fact/partition/reference đã góp phần tạo output.
- **Trạng thái chạy:** planned, staged, validated, published, failed, superseded; cùng lý do tái xử lý.

**Không đưa secret hoặc thông tin người dùng nhạy cảm vào manifest có phạm vi truy cập rộng.** Dùng tham chiếu hoặc ID của artifact, không chép toàn bộ payload hoặc khóa truy cập.

### Fingerprint cần ổn định

Có thể tạo **semantic fingerprint** từ biểu diễn chuẩn của những phần quyết định kết quả: artifact thuật toán, tham số, schema, bảng tham chiếu và quy tắc thời gian. Hash giúp so sánh nhanh và kiểm tra tính toàn vẹn, nhưng không thay thế quản lý version và dependency.

Nếu tạo fingerprint từ JSON/YAML, cần **chuẩn hóa thứ tự key, kiểu số decimal, encoding và định dạng thời gian**; nếu không hai manifest tương đương có thể ra hash khác. Không nhét runId, thời điểm chạy hay đường dẫn tạm vào semantic fingerprint trừ khi chúng thực sự thay đổi kết quả. Dù hash giống, vẫn cần tin cậy cơ chế tạo artifact và contract; không coi hash là một phép chứng minh tuyệt đối về ngữ nghĩa.

## 5. Ghi provenance ở đúng mức hạt (granularity)

Một pipeline có thể có nhiều dạng output:

| Output | Khóa tự nhiên | Provenance cần ghi |
| --- | --- | --- |
| Fee theo event | eventId | input event version, algorithmVersion, category lookup, producedBy |
| Fee tổng theo ngày | day | tập event thuộc ngày, ruleVersion/cutoff, input snapshot |
| Fee theo category và ngày | (day, category) | category version, schema, ngày, tập event |
| Window streaming | (productId, windowStart, windowEnd) | event-time policy, watermark/finality, revision |
| Bảng hiện trạng | entityId | entity version, source, ruleVersion và latest processed event |
| Report nhiều nguồn | reportId/revision | tất cả data source snapshots, join rules, dependencies |

Nếu chỉ gắn algorithmVersion tại **mức toàn bộ dataset**, không thể dễ dàng biết dòng nào tạo từ v1, dòng nào từ v2 khi sử dụng kết quả cũ chưa thay đổi. Ngược lại, nếu chỉ có metadata **theo từng dòng** mà không biết tập đầu vào/cutoff của report, có thể thiếu thông tin về completeness.

### Produced-by khác validated-for

Giả sử P02 nhóm B được tính từ v1 với phí 10.00. Chuyển sang v2, nhóm B không đổi. Ta có hai lựa chọn hợp lệ:

1. **Tính lại P02 bằng v2** và ghi producedBy=fee-rule-v2. Chi phí cao hơn nhưng provenance đơn giản.
2. **Giữ kết quả P02 được sản xuất bởi v1**, kèm bằng chứng phạm vi thay đổi rằng P02 **tương đương với v2**; publish dataset revision v2 có các dòng producedBy hỗn hợp, nhưng manifest phải ghi rõ đường reuse và validatedFor.

**Không ghi sai rằng P02 được tính bởi v2 nếu thực tế chỉ copy nguyên output v1.** Semantic equivalence cho phép reuse, không làm đổi lịch sử thực thi. Khi kiểm toán, cần truy ra cách xác minh sự tương đương và phiên bản gốc đã sinh giá trị.

## 6. Xác định phạm vi ảnh hưởng từ phụ thuộc và phép biến đổi

Một thay đổi có thể ảnh hưởng tới những phần khác nhau của pipeline:

~~~mermaid
flowchart LR
    A["Payment facts + identity"] --> B["Normalize/validate"]
    R["Category reference snapshot"] --> C["Join category"]
    B --> C
    P["Fee rule + parameters"] --> D["Compute fee per event"]
    C --> D
    D --> E["Group by day"]
    E --> F["Daily report"]
    T["Timezone/window policy"] --> E
~~~

Nếu tham số **rate(A)** đổi, ta lần theo:

1. Những event có category A thuộc khoảng hiệu lực.
2. Fee rows tương ứng với các event ấy.
3. Các nhóm theo ngày có chứa những fee rows ấy.
4. Các báo cáo và phép join/aggregation downstream phụ thuộc vào những ngày đó.

Phạm vi bị ảnh hưởng cần được **lan truyền qua đồ thị phụ thuộc**, không chỉ kiểm tra output final một cách rời rạc.

### Mức hạt của output quyết định lượng phải rebuild

Trong fixture:

- **Event-level fee:** 4 event A cần tính lại; 4 event B/C có thể reuse nếu các phụ thuộc khác không đổi.
- **Daily aggregate:** 3 ngày có ít nhất một event A cần xuất bản lại, gồm **26, 27 và 28/11**. Ngày **29/11** chỉ có B nên không bị ảnh hưởng.
- **Global total:** Một con số tổng cho cả khoảng 26–29/11 phải được cập nhật, dù chỉ 4 event bị ảnh hưởng.
- **Report downstream:** Nếu kết quả tổng ngày được dùng bởi report tháng, report tháng cũng phải được cập nhật hoặc nhận delta, ngay cả khi logic của report không đổi.

| Ngày | Total v1 | Total v2 | Cần cập nhật day aggregate? |
| --- | ---: | ---: | --- |
| 26/11 | 15.00 | 16.00 | Có |
| 27/11 | 6.50 | 7.00 | Có |
| 28/11 | 10.50 | 12.00 | Có |
| 29/11 | 2.00 | 2.00 | Không |
| **Tổng** | **34.00** | **37.00** | |

**Lưu ý quan trọng:** Nếu một ngày đã có nhiều category, tính lại daily total phải dựa trên **mọi event hợp lệ của ngày đó**, gồm cả các event B/C không thay đổi, hoặc áp các delta riêng đúng một lần vào aggregate cũ. Không được tính ngày 26 chỉ từ các event A rồi ghi đè kết quả 15.00 bằng 6.00; điều đó làm mất đóng góp của B.

### Khi không thể chứng minh vùng ảnh hưởng nhỏ

Không được bỏ qua bản ghi chỉ vì thuật toán mới có tên gần giống cũ. Ví dụ thay đổi **cách khử trùng lặp**, **timezone để group theo ngày** hoặc **mô hình JOIN** có thể tác động cả những dòng không có category A. Khi không có bằng chứng về phạm vi an toàn, chọn **một superset bảo thủ** rồi tái xử lý rộng hơn, hoặc toàn bộ tập dữ liệu liên quan.

Sai sót nguy hiểm nhất là **under-invalidation**: bỏ sót một artifact thực sự bị ảnh hưởng. Xử lý lại thừa tốn tài nguyên nhưng có thể kiểm soát; bỏ sót làm báo cáo sai mà khó phát hiện.

## 7. Quy trình xác định dữ liệu cần tái xử lý

Có thể tổ chức quy trình thành bảy pha rõ ràng:

~~~mermaid
flowchart TD
    A["Detect: thuật toán/phụ thuộc đổi"] --> B["Compare semantic manifests"]
    B --> C["Find affected inputs + downstream groups"]
    C --> D["Plan: scope, cost, cutoff, safety"]
    D --> E["Recompute into staging"]
    E --> F["Validate against oracle/invariants"]
    F --> G{"PASS?"}
    G -- "Không" --> H["Keep old published revision; investigate"]
    G -- "Có" --> I["Atomically publish target revision"]
    I --> J["Record lineage and monitoring"]
~~~

### Pha 1 — Phát hiện thay đổi

Nhận diện một hoặc nhiều nguyên nhân: thuật toán nghiệp vụ được sửa; tham số, cấu hình, timezone, rounding hoặc schema thay đổi; bảng tham chiếu/dimension thêm, sửa hoặc xóa lịch sử; dữ liệu nguồn bị correction, CDC hay bổ sung muộn; runtime thay đổi hành vi số học hoặc thứ tự xử lý.

Không chỉ quan sát file có timestamp mới. Cần một **change record** có ID, loại thay đổi, phiên bản trước/sau, mốc hiệu lực và chủ sở hữu.

### Pha 2 — So sánh ngữ nghĩa giữa hai phiên bản

Tạo **change impact specification**:

~~~yaml
changeId: fee-policy-change-017
before: fee-rule-v1
after: fee-rule-v2
effectiveFrom: "2026-11-01"
changedInputs:
  - categoryRates.A
affectedPredicate:
  category: A
  transactionDateFrom: "2026-11-01"
unchangedAssumptions:
  - currency-is-USD
  - category-reference-is-pinned
  - input-schema-is-payments-clean-v3
  - rounding-is-HALF_UP-at-event-level
publishPolicy: validate-then-replace
~~~

**Bản spec này là một kết luận cần chứng minh**, không được lấy từ diff text đơn thuần. Nếu Java code thay đổi cách parse category hoặc thời điểm hiệu lực, predicate chỉ category A có thể không đầy đủ.

### Pha 3 — Xây tập dữ liệu ảnh hưởng và đồ thị phụ thuộc

Đặt \(U\) là tập event logic trong snapshot. Với thay đổi từ v1 sang v2, định nghĩa tập nghi ngờ:

\[
A = \{x\in U\mid \mathrm{mayDiffer}(x,v1,v2)\}.
\]

Một predicate an toàn phải bảo đảm rằng:

\[
\mathrm{result}_{v1}(x)\ne\mathrm{result}_{v2}(x)
\ \Longrightarrow\ x\in A.
\]

Chiều ngược lại **không bắt buộc**: A có thể chứa những dòng tính lại nhưng kết quả không đổi. Đây là nguyên tắc **over-invalidation chấp nhận được, under-invalidation không chấp nhận được**.

Từ tập A, tiếp tục tìm output phụ thuộc vào A:

\[
\mathrm{DirtyOutputs}=
\mathrm{DependentsClosure}(A,\mathrm{LineageGraph}).
\]

Ví dụ fee của P01 thay đổi làm ảnh hưởng fee row P01, aggregate ngày 26/11 và report tháng 11 dùng aggregate đó.

### Pha 4 — Chốt ranh giới tính toán

Chốt **input snapshot/cutoff**, rule version, reference snapshots và schema/normalization version. Nếu nguồn tiếp tục thay đổi trong lúc backfill, phải chọn chiến lược:

- Backfill trên snapshot bất biến rồi bắt kịp changelog từ một ranh giới đã ghi nhận.
- Đóng phạm vi ngày/window cũ theo policy rồi chạy lại; nhận correction mới vào revision tiếp theo.
- Phối hợp lịch chuyển phiên bản giữa streaming và batch để tránh dùng hai quy tắc cho cùng một sự kiện logic.

Một ranh giới không rõ có thể vừa **sót dữ liệu mới** vừa **tính hai lần dữ liệu cũ**.

### Pha 5 — Tính lại vào staging có khóa phiên bản

Không ghi đè production từng dòng khi chưa kiểm chứng toàn bộ phạm vi. Dùng staging theo runId/targetRevision; giữ published revision cũ đủ để rollback hoặc đối soát.

Tác vụ cần có khóa idempotency, ví dụ:

~~~text
ReprocessTaskKey =
  (targetDataset, targetSemanticVersion, inputSnapshotId, partitionKey)
~~~

Nếu worker crash rồi retry, cùng task không được cộng tổng thêm lần nữa. Upsert/replace kết quả theo partition hoặc phát revision có kiểm soát, thay vì append vô điều kiện.

### Pha 6 — Kiểm chứng độc lập

Ít nhất kiểm tra:

1. Không mất hoặc nhân bản event logic.
2. Tập event được xác định phải tính lại đầy đủ theo change spec.
3. Phần được tuyên bố reuse thực sự tương đương dưới phiên bản mới.
4. Kết quả per-event và per-group đối soát với bộ dữ liệu chuẩn.
5. Partition không đổi không bị sửa vô cớ; partition bị ảnh hưởng được cập nhật đầy đủ.
6. Output/schema/metadata có version, cutoff và trạng thái publish chính xác.
7. Retry/restart giữ cùng kết quả cuối.

### Pha 7 — Công bố và ghi vết

Publish bằng atomic swap của con trỏ revision, transaction/merge hoặc giao thức tương đương. Ghi lại **đã publish phiên bản nào, phạm vi nào, bao nhiêu dòng được recompute/reuse/invalid** và các phép kiểm chứng. Nếu validation thất bại, để revision cũ tiếp tục phục vụ.

## 8. Java 17: Chọn những event phải tính lại và cập nhật nhóm ngày

Ví dụ sau hiện thực **đúng bộ dữ liệu phần 3**, không kết nối nguồn ngoài. Nó dùng Java record và Collections lưu event, fee rows, day totals; Stream API để dedup, filter, groupingBy và reducing; Rule có version và bảng rate theo category; predicate chọn sự kiện chịu thay đổi; tính lại phí chỉ cho **4 event A** và tổng ngày của **3 ngày bị ảnh hưởng**.

**Giả định demo:** Mọi khoản đều là USD; eventId ổn định; category và input snapshot không đổi; cả hai version giống nhau về parsing, dedup và làm tròn. Nếu code, nguồn tham chiếu hoặc dedup policy đổi, predicate này phải được thiết kế lại.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class AlgorithmVersionBackfillDemo {
    static final LocalDate EFFECTIVE_FROM =
        LocalDate.parse("2026-11-01");

    record Payment(
        String eventId,
        LocalDate day,
        String category,
        BigDecimal amount
    ) {
        Payment {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(day);
            Objects.requireNonNull(category);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || category.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Rule(
        String version,
        Map<String, BigDecimal> categoryRates,
        int scale,
        RoundingMode rounding
    ) {
        Rule {
            Objects.requireNonNull(version);
            Objects.requireNonNull(categoryRates);
            Objects.requireNonNull(rounding);
            categoryRates = Map.copyOf(categoryRates);
            if (scale < 0) {
                throw new IllegalArgumentException("Invalid scale");
            }
        }

        BigDecimal rateFor(Payment payment) {
            // Cả hai version dùng 5% trước ngày hiệu lực.
            if (payment.day().isBefore(EFFECTIVE_FROM)) {
                return new BigDecimal("0.05");
            }
            BigDecimal rate = categoryRates.get(payment.category());
            if (rate == null) {
                throw new IllegalArgumentException(
                    "Unknown category: " + payment.category()
                );
            }
            return rate;
        }
    }

    record FeeRow(
        String paymentId,
        BigDecimal fee,
        String producedBy
    ) {}

    static Payment p(
        String id, String day, String category, String amount
    ) {
        return new Payment(
            id, LocalDate.parse(day),
            category, new BigDecimal(amount)
        );
    }

    static FeeRow compute(Payment payment, Rule rule) {
        BigDecimal fee = payment.amount()
            .multiply(rule.rateFor(payment))
            .setScale(rule.scale(), rule.rounding());
        return new FeeRow(payment.eventId(), fee, rule.version());
    }

    // An toàn CHỈ với ví dụ rate/rounding/scale và input cố định.
    static boolean needsRecompute(
            Payment payment, Rule before, Rule after) {
        if (before.scale() != after.scale()
                || before.rounding() != after.rounding()) {
            return true;
        }
        return before.rateFor(payment).compareTo(
            after.rateFor(payment)
        ) != 0;
    }

    static Map<LocalDate, BigDecimal> totalsByDay(
            Collection<Payment> payments,
            Map<String, FeeRow> feeRows,
            Predicate<LocalDate> includedDay) {

        return payments.stream()
            .filter(payment -> includedDay.test(payment.day()))
            .collect(Collectors.groupingBy(
                Payment::day,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    payment -> feeRows.get(
                        payment.eventId()
                    ).fee(),
                    BigDecimal::add
                )
            ));
    }

    static BigDecimal total(
            Map<LocalDate, BigDecimal> daily) {
        return daily.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> raw = List.of(
            p("P01", "2026-11-26", "A", "100.00"),
            p("P02", "2026-11-26", "B", "200.00"),
            p("P03", "2026-11-27", "A", "50.00"),
            p("P04", "2026-11-27", "C", "80.00"),
            p("P05", "2026-11-28", "A", "120.00"),
            p("P06", "2026-11-28", "B", "60.00"),
            p("P07", "2026-11-28", "A", "30.00"),
            p("P08", "2026-11-29", "B", "40.00"),
            p("P03", "2026-11-27", "A", "50.00") // replay
        );

        // 1. Identity ổn định: cùng ID khác payload => conflict.
        Map<String, Payment> unique = raw.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, duplicate) -> {
                    if (!first.equals(duplicate)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + first.eventId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            )
        );

        Rule v1 = new Rule(
            "fee-rule-v1",
            Map.of(
                "A", new BigDecimal("0.05"),
                "B", new BigDecimal("0.05"),
                "C", new BigDecimal("0.05")
            ),
            2, RoundingMode.HALF_UP
        );
        Rule v2 = new Rule(
            "fee-rule-v2",
            Map.of(
                "A", new BigDecimal("0.06"),
                "B", new BigDecimal("0.05"),
                "C", new BigDecimal("0.05")
            ),
            2, RoundingMode.HALF_UP
        );

        // 2. Giả lập các fee rows đã được tạo bởi v1.
        Map<String, FeeRow> oldFees = new LinkedHashMap<>();
        unique.values().forEach(payment ->
            oldFees.put(
                payment.eventId(), compute(payment, v1)
            )
        );
        Map<LocalDate, BigDecimal> oldDaily =
            totalsByDay(unique.values(), oldFees, day -> true);

        // 3. Xác định sự kiện chịu ảnh hưởng quy tắc mới.
        List<Payment> affected = unique.values().stream()
            .filter(payment -> needsRecompute(payment, v1, v2))
            .toList();

        Set<LocalDate> dirtyDays = affected.stream()
            .map(Payment::day)
            .collect(Collectors.toCollection(TreeSet::new));

        // 4. Chỉ tính lại fee rows cần thiết.
        // Dòng reuse vẫn giữ producedBy=fee-rule-v1.
        Map<String, FeeRow> updatedFees =
            new LinkedHashMap<>(oldFees);
        affected.forEach(payment ->
            updatedFees.put(
                payment.eventId(), compute(payment, v2)
            )
        );

        // 5. Rebuild toàn bộ aggregate ngày bị ảnh hưởng.
        // Các event B/C trong những ngày ấy vẫn được cộng.
        Map<LocalDate, BigDecimal> updatedDaily =
            new TreeMap<>(oldDaily);
        updatedDaily.putAll(
            totalsByDay(
                unique.values(), updatedFees, dirtyDays::contains
            )
        );

        // 6. Kiểm chứng các bất biến của fixture.
        if (raw.size() != 9 || unique.size() != 8
                || affected.size() != 4
                || dirtyDays.size() != 3
                || total(oldDaily).compareTo(
                    new BigDecimal("34.00")
                ) != 0
                || total(updatedDaily).compareTo(
                    new BigDecimal("37.00")
                ) != 0) {
            throw new AssertionError("Unexpected backfill result");
        }

        Map<String, Long> provenance = updatedFees.values()
            .stream()
            .collect(Collectors.groupingBy(
                FeeRow::producedBy,
                TreeMap::new,
                Collectors.counting()
            ));

        System.out.println("raw=" + raw.size()
            + ", unique=" + unique.size()
            + ", replay=" + (raw.size() - unique.size()));
        System.out.println(
            "recomputed=" + affected.size()
            + ", reused=" + (unique.size() - affected.size())
            + ", changedDays=" + dirtyDays.size()
        );
        System.out.println("oldDaily=" + oldDaily);
        System.out.println("newDaily=" + updatedDaily);
        System.out.println("provenance=" + provenance);
        System.out.println("oldTotal=" + total(oldDaily)
            + ", newTotal=" + total(updatedDaily)
            + ", delta=" + total(updatedDaily)
                .subtract(total(oldDaily)));
    }
}
~~~

Đầu ra trọng tâm:

~~~text
raw=9, unique=8, replay=1
recomputed=4, reused=4, changedDays=3
oldDaily={2026-11-26=15.00, 2026-11-27=6.50, 2026-11-28=10.50, 2026-11-29=2.00}
newDaily={2026-11-26=16.00, 2026-11-27=7.00, 2026-11-28=12.00, 2026-11-29=2.00}
provenance={fee-rule-v1=4, fee-rule-v2=4}
oldTotal=34.00, newTotal=37.00, delta=3.00
~~~

### Đọc đúng ý nghĩa

- **recomputed=4:** Có 4 event A thuộc phạm vi thay đổi; cần tính lại phí per-event.
- **reused=4:** Bốn event B/C không đổi rate, rounding hoặc scale trong fixture; có thể reuse theo bằng chứng ngữ nghĩa.
- **changedDays=3:** Các ngày 26, 27 và 28 có event A nên cần cập nhật aggregate.
- **29/11 giữ nguyên:** Ngày ấy chỉ có P08 nhóm B.
- **provenance hỗn hợp:** Dataset revision mới vẫn có bốn FeeRow do v1 sản xuất và bốn FeeRow do v2 sản xuất. Manifest có thể ghi validatedFor=v2 cho bốn bản reuse nhưng không được sửa giả producedBy.
- **delta=3.00:** Chênh lệch sau tái xử lý, không phải lý do để cộng vô điều kiện 3.00 vào mọi sink khi retry.

### Giới hạn của ví dụ

Chương trình giả định metadata category đã được chuẩn hóa, không đổi giữa hai phiên bản, cùng snapshot nguồn và cùng chính sách dedup. Nếu category được JOIN từ dimension sửa hồi tố, tập event cần tính lại phải được tìm theo productId, thời điểm hiệu lực và old/new mapping; lọc category cũ là không đủ.

Chương trình chỉ tính state trong RAM. Chưa có staging bền vững, source offsets, checkpoint, fingerprint lưu trên artifact hoặc transaction publish; những phần này cần workflow backfill thực.

## 9. Các loại thay đổi tạo tập ảnh hưởng khác nhau

| Thay đổi | Những gì cần xem xét | Lý do |
| --- | --- | --- |
| Rate(A) đổi từ ngày D | Event category A từ D và output groups chứa chúng | B/C vẫn dùng công thức cũ |
| Rounding HALF_UP → HALF_EVEN | Các event có phép làm tròn liên quan, có thể toàn bộ | Kết quả ở điểm hòa có thể đổi |
| Timezone UTC → timezone khác | Sự kiện gần ranh giới ngày và cả nhóm cũ/nhóm mới | Phân bổ vào window/day khác |
| Schema hoặc parse amount thay đổi | Các kiểu dữ liệu chịu ảnh hưởng, đôi khi toàn nguồn | Canonical amount có thể đổi |
| Dedup key thay đổi | Tập raw source events, không chỉ tập unique cũ | Output dedup cũ không giữ đủ chứng cứ |
| JOIN ProductCategory thay đổi | Fact theo productId và valid-time bị sửa | Category và các phép tính downstream có thể đổi |
| Average algorithm từ average-of-averages sang sum/count | Các nhóm thiếu trạng thái trung gian đúng | Phải rebuild aggregate từ dữ liệu đủ |
| Percentile/sketch algorithm đổi | Các nhóm phụ thuộc sketch cũ | Không chắc hai sketch merge được với nhau |
| Một event cũ bị sửa/xóa | Output theo event và mọi nhóm chịu tác động | Cần retract/add hoặc rebuild |
| Event đến muộn | Event-time window cũ và các report phụ thuộc | Watermark/offset không chứng minh đã xử lý bằng rule mới |
| Chỉ thêm log/metrics | Có thể không cần chạy lại dữ liệu nghiệp vụ | Cần test chứng minh semantics không đổi |

Khi thay đổi cách tính ngày hoặc window, phải kiểm tra **cả nhóm trước và sau**. Một event chuyển từ ngày D1 sang D2 cần gỡ đóng góp ở D1 và thêm ở D2. Chỉ xây lại D2 sẽ giữ dữ liệu thừa trong D1.

### Thay đổi schema/normalization là thay đổi thuật toán

Một cột amount có thể được parse theo locale khác nhau. Chuỗi “1,000” có thể nghĩa là một nghìn hoặc một giá trị thập phân tùy hợp đồng. Nếu parser, đơn vị đo, timezone, cách xử lý null hoặc canonicalization ID đổi, kết quả downstream có thể đổi dù hàm tính phí vẫn giữ nguyên. Manifest cần bao phủ những bước có ảnh hưởng đầu ra, không chỉ hàm cuối.

## 10. SQL và metadata xác định phạm vi cần làm lại

Một bảng lineage ở mức event có thể chứa:

~~~text
event_id
source_snapshot_id
source_revision
produced_by_algorithm
semantic_fingerprint
reference_snapshot_id
output_revision
processed_at
~~~

Một bảng kế hoạch tái xử lý có thể chứa:

~~~text
plan_id
target_algorithm_version
input_snapshot_id
affected_predicate_version
candidate_event_id
target_partition
status
attempts
last_error
~~~

SQL minh họa chọn các event A bị ảnh hưởng:

~~~sql
SELECT DISTINCT
    p.event_id, p.transaction_date, p.category
FROM payments_clean p
WHERE p.input_snapshot_id = :snapshot_id
  AND p.transaction_date >= DATE '2026-11-01'
  AND p.category = 'A';
~~~

Chọn những partition ngày liên quan:

~~~sql
SELECT DISTINCT transaction_date AS dirty_day
FROM payments_clean
WHERE input_snapshot_id = :snapshot_id
  AND transaction_date >= DATE '2026-11-01'
  AND category = 'A';
~~~

Khi rebuild aggregate của ngày, **không** chỉ cộng những event A, mà phải lấy mọi event hợp lệ thuộc ngày đó từ phiên bản fee rows được chứng minh đúng:

~~~sql
SELECT transaction_date, SUM(fee_amount) AS daily_fee
FROM fees_current_for_target_revision
WHERE transaction_date IN (:dirty_days)
GROUP BY transaction_date;
~~~

Ví dụ SQL chỉ mô tả ý tưởng; cú pháp tham số danh sách và cách triển khai một target revision phụ thuộc database. Nếu category được lấy từ dimension có thay đổi, điều kiện lọc phải sử dụng mapping và lịch sử chính xác tại event time.

### Không chỉ dựa vào algorithm_version khác target

Một câu truy vấn tìm mọi dòng version cũ có thể **tính lại quá nhiều** dòng vốn đã tương đương. Nguy hiểm hơn, nó **bỏ sót** dữ liệu được gắn nhãn target version nhưng bảng tham chiếu hoặc input bị sửa sau đó, và không tìm được các nhóm downstream phải invalidate. Version là **một chiều thông tin của dependency**, không phải toàn bộ kết luận impact.

## 11. Các bất biến khi tái xử lý tăng dần

### Bảo toàn số sự kiện logic

Với fixture:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}=8+1=9.
\]

Thay đổi rate không làm xuất hiện event nghiệp vụ mới. Nếu tổng event tăng từ 8 lên 9, có thể bản replay P03 đã bị đếm lại.

### Phân hoạch sự kiện

Với U là tập event unique của cùng snapshot:

\[
U=U_{\mathrm{recomputed}}\ \dot\cup\ U_{\mathrm{reused}}.
\]

Trong fixture, **8 = 4 + 4**. Mỗi event có một kết luận rõ trong plan, nhưng khi chạy retry cần thêm idempotent task key vì cùng event vẫn có thể được thử nhiều lần ở mức vận hành.

### Bảo toàn tổng các nhóm

\[
\sum_{\mathrm{day}}\mathrm{fee}_{v2}(day)
=\sum_{\mathrm{unique\ event}}\mathrm{fee}_{v2}(event)=37{,}00.
\]

Ngày 26/11 có **16.00** chứ không phải 6.00, vì còn đóng góp 10.00 từ nhóm B. Ngày 29/11 vẫn **2.00**, không bị thay đổi vô cớ.

### Đối soát chênh lệch

\[
\Delta=\sum_{e\in A}(\mathrm{fee}_{v2}(e)-\mathrm{fee}_{v1}(e))=3{,}00.
\]

Chỉ có thể dùng công thức này để kết luận tổng chung nếu mọi event ngoài A đã được **chứng minh tương đương**. Nếu còn đổi JOIN, rounding hoặc dedup, A có thể chưa đủ.

### Kiểm tra với full recompute

Trên một bộ dữ liệu thử đại diện, hãy tính **toàn bộ event theo v2** làm kết quả chuẩn rồi so với incremental recompute+reuse. So từng eventId, từng ngày và mọi khóa downstream, không chỉ tổng 37.00, vì hai nhóm có thể sai ngược chiều mà tổng chung vẫn đúng.

## 12. Batch: Snapshot bất biến và publish an toàn

Một workflow batch hợp lý:

1. Chốt input snapshot, schema, ruleVersion, reference snapshots và cutoff.
2. Lập plan chứa targetVersion, danh sách event và partition cần làm lại.
3. Recompute các event có thể chịu tác động, đồng thời ghi provenance.
4. Tính lại hoặc điều chỉnh những aggregate phụ thuộc.
5. Ghi vào staging theo runId/targetRevision, **không** sửa live revision trước validation.
6. Đối soát số event, ngày, tổng tiền, schema và lineage.
7. Publish nguyên tử hoặc bằng cơ chế thay thế có ranh giới rõ; nếu FAIL vẫn phục vụ revision cũ.
8. Lưu lịch sử plan, validation, attempts, publish pointer và lý do rollback.

Một trạng thái task có thể là:

~~~text
PLANNED -> RUNNING -> STAGED -> VALIDATED -> PUBLISHED
                 |-> RETRYABLE_FAILURE
                 |-> BLOCKED_DATA_QUALITY
~~~

**Đã STAGED không có nghĩa đã PUBLISHED.** Tương tự, một file được tính xong không có nghĩa report phụ thuộc đã được cập nhật.

### Retry một partition không làm tổng tăng

Giả sử worker đã ghi aggregate ngày 28/11 là 12.00 vào staging rồi crash trước khi xác nhận. Nếu chạy lại và append thêm 12.00, downstream có thể thành 24.00. Cần upsert/replace theo khóa (targetRevision, day), hoặc thao tác idempotent tương đương.

### Nguồn tiếp tục thay đổi trong khi backfill

Có thể backfill lịch sử trên snapshot S72, ghi ranh giới changelog tại S72 rồi catch up các sự kiện/correction sau ranh giới bằng v2. Việc chuyển revision cần ngăn khoảng hở hoặc double count giữa **phần lịch sử** và **phần mới**.

Không tự lùi committed offsets của consumer chính để chạy backfill nếu làm ảnh hưởng luồng sản xuất. Job reprocess riêng với input boundary và output revision riêng thường dễ kiểm chứng hơn.

## 13. Streaming: Event time, watermark và hiệu lực thuật toán

Một event streaming có thể cần metadata:

~~~text
eventId
eventTime
sourcePosition
schemaVersion
referenceVersion
algorithmVersionUsed
ruleEffectiveInterval
outputRevision
~~~

**Source position** cho biết vị trí log; **algorithmVersionUsed** cho biết đã áp quy tắc nào. Hai chiều này không thể thay thế nhau.

### Chính sách hiệu lực theo thời gian nào?

- **Event-time policy:** Áp v2 cho sự kiện xảy ra từ 01/11/2026, kể cả nó đến muộn sau deploy.
- **Deployment-time policy:** Áp v2 cho mọi sự kiện xử lý sau thời điểm triển khai, bất kể eventTime.

Đây là hai hợp đồng có thể tạo kết quả khác nhau. Bài toán phí đang dùng **ngày nghiệp vụ của event**, không dùng giờ deploy.

### Late data và cửa sổ cũ

Một giao dịch A có eventTime 27/11 nhưng được ingest ngày 30/11 vẫn thuộc ngày 27 theo event time. Nếu report ngày 27 cho phép sửa, phải cập nhật v2 ở ngày 27. Nếu report đã chốt và policy yêu cầu revision lịch sử, đưa sự kiện vào correction/backfill.

**Watermark** giúp ước lượng tiến độ event time và kích hoạt cửa sổ, không xác nhận output đã tính theo algorithmVersion nào. **Allowed lateness**, **dedup TTL**, **state retention** và **algorithm effective interval** là bốn khái niệm khác nhau.

### Thay code của stateful operator

Nếu logic của JOIN hoặc window aggregate thay đổi, state từ checkpoint cũ có thể không tương thích. Các phương án gồm state migration có schema/invariant rõ, chuyển đổi state representation, rebuild từ log/snapshot, hoặc chạy song song v1/v2 trên cùng ranh giới để so trước cutover.

Không tự nạp checkpoint cũ vào logic mới rồi coi là tái xử lý xong. Partial aggregate cũ có thể đã mất thông tin hoặc làm tròn sớm, nên không còn đủ để sửa metric.

## 14. Phân tán: Lập kế hoạch, partition và dependency propagation

Một pipeline lớn có thể lưu fee rows theo eventId, partition theo ngày và tạo report theo tháng. Khi v2 được phát hành, scheduler cần điều phối đúng các công việc phụ thuộc nhau:

~~~mermaid
flowchart TB
    A["Change record: fee-rate A"] --> B["Candidate events"]
    B --> C["Backfill fee partitions"]
    C --> D["Rebuild dirty daily groups"]
    D --> E["Rebuild monthly summary"]
    E --> F["Validation gate"]
    F --> G["Publish new revision"]
    B --> H["Unchanged rows: reuse with proof"]
    H --> F
~~~

### Lập kế hoạch theo dependency DAG

Mỗi node của DAG biểu diễn một artifact hoặc một công đoạn như fee-per-event, fee-per-day, monthly-report. Mỗi cạnh cho biết phụ thuộc. Chỉ bắt đầu node downstream khi tất cả node upstream cần thiết đã đạt trạng thái hợp lệ.

Nếu report tháng có một số ngày từ v2 và một số ngày từ v1 nhưng chưa có bằng chứng tương đương hoặc metadata phiên bản, việc publish như “report hoàn tất theo v2” có thể sai.

**DAG hữu ích nhưng chưa đủ:** Cần tính đúng phạm vi từng node, không chỉ thứ tự thực thi. Một edge “daily depends on fees” phải được cụ thể hóa thành ngày nào phụ thuộc event nào, hoặc ít nhất partition key và rule đủ bảo thủ.

### Phân vùng và hot keys

Nếu một nhóm sản phẩm A chiếm 90% giao dịch, bộ lọc affected category A có thể làm một số worker quá tải. Có thể:

- Chia theo ngày, shard hoặc hash của eventId để tính per-event.
- Gộp các FeeRow đã tính thành aggregate theo ngày sau khi kết thúc các shard.
- Dùng checkpoint và bounded queues để không phải giữ toàn bộ candidate rows trong RAM.
- Đo tỷ lệ dữ liệu affected, kích thước partition, shuffle volume, thời gian đọc snapshot và lag.

**Không đổi khóa định danh sự kiện** chỉ để phân tải mà làm mất bảo đảm dedup. Chia việc có thể dùng shard xử lý, nhưng output phải có **logical key ổn định** để merge và upsert.

### Backpressure và ưu tiên công việc

Khi nguồn streaming hiện tại đang tải cao, một backfill lớn có thể cạnh tranh tài nguyên. Scheduler cần quota, concurrency limit, queue có giới hạn và ưu tiên theo SLA. Nếu reference store bị quá tải, retry có backoff thay vì tạo bão request.

Có thể xử lý theo những đợt ngày/partition, nhưng **không publish report phụ thuộc** khi mới có một phần kết quả mà không gắn trạng thái provisional hoặc revision chưa hoàn tất. Progress task và độ hoàn chỉnh của dataset là hai khái niệm khác nhau.

### Lease/fencing khi chạy nhiều worker

Hai worker có thể cùng nhận một task sau retry hoặc rebalance. Dùng task key và lease/epoch/fencing token phù hợp để tránh worker cũ ghi đè kết quả của worker mới. Khi một worker mất quyền sở hữu, không cho nó xuất bản revision cũ dù quá trình tính trong RAM đã hoàn tất.

## 15. Lỗi, retry và bảo đảm không áp kết quả hai lần

Tình huống thường gặp:

1. Worker tính lại fee của P05 thành 7.20.
2. Worker ghi staging thành công nhưng chưa ghi task status.
3. Worker crash.
4. Retry chạy lại P05 và ghi tiếp.

Nếu sink dùng **append** không khóa, có thể tạo hai dòng fee của P05 và khiến SUM bị nhân đôi. Cần:

- Khóa output logic như (targetRevision, eventId) cho fee rows.
- Khóa aggregate như (targetRevision, day) cho daily totals.
- Ghi kiểu **replace/upsert** hoặc transaction theo các khóa đó.
- Dùng dedup/unique constraints để xử lý bản phát lại của event nguồn.
- Giữ trạng thái task với attempts, checkpoint và ranh giới commit.

### Bảng lỗi và xử lý

| Tình huống | Hành động | Không nên |
| --- | --- | --- |
| Raw input thiếu eventId | Quarantine/blocked data quality | Tự tạo eventId từ amount và bỏ duplicate |
| RuleVersion không được nhận diện | Dừng plan hoặc yêu cầu metadata hợp lệ | Tự tính theo rule đang deploy |
| Reference snapshot thiếu | Chờ/tải bản đúng hoặc báo blocker | Lấy snapshot hiện tại tùy ý |
| EventId cùng khóa khác payload | Conflict và điều tra | Giữ bản đến đầu mà không báo |
| Worker timeout sau ghi staging | Retry idempotent theo output key | Append một bản nữa |
| Partial aggregate sai | Rebuild nhóm từ FeeRow chính xác | Chỉ sửa tổng theo cảm tính |
| Checkpoint state không tương thích | Migration hoặc replay có kiểm soát | Khôi phục state cũ theo cách không kiểm chứng |
| Snapshot nguồn bị thay đổi | Pin snapshot lại hoặc hủy plan | Tiếp tục công bố như cùng input |
| Validation FAIL | Giữ revision cũ, ghi lý do | Publish trước và sửa sau không có revision |
| Publish xong nhưng ack thất bại | Kiểm tra revision pointer trước khi retry | Publish thêm một revision khác vô điều kiện |

### Exactly-once effect không phải chỉ một checkbox

Một engine có thể checkpoint operator state và source positions, nhưng sink bên ngoài không hỗ trợ commit tương thích. Khi đó một sự kiện hoặc partial result có thể được ghi hai lần dù state bên trong phục hồi đúng.

Cần xác định **phạm vi** bảo đảm: nguồn, dedup, state, staging, output revision, báo cáo downstream và side outputs. Giải pháp có thể là transactional sink, idempotent upsert, outbox/inbox hoặc atomic replacement. Mọi kỹ thuật đều cần test crash ở đúng ranh giới.

## 16. Tính xác định và khả năng tái lập kết quả

Để biết một phiên bản thuật toán đã tạo đúng kết quả nào, cần hạn chế những phụ thuộc ẩn:

| Nguồn không xác định | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Đồng hồ hiện tại | Lọc theo Instant.now trong hàm map | Truyền cutoff thời gian cố định |
| Random không seed | Sampling/hashing ngẫu nhiên | Ghi seed, thuật toán hoặc dùng deterministic key |
| Locale/timezone mặc định | Parse ngày/tiền khác máy | Ghi locale, ZoneId và quy tắc chuyển đổi |
| Floating-point reduction order | Parallel sum double khác theo partition | Chọn kiểu số và tolerance/precision policy |
| Map iteration order | Xuất JSON/list khác nhau | Sort theo khóa có ý nghĩa |
| External lookup live | ProductCategory đổi trong lúc backfill | Pin reference snapshot/as-of join |
| Runtime/library upgrade | Hàm normalize đổi hành vi | Ghi build/dependency version và compatibility test |
| Thời gian xử lý | Rule theo lúc deploy thay vì eventTime | Định nghĩa effective-time rõ |
| Nguồn mutable | File bị thay khi reprocess | Checksum, immutable snapshot, transaction boundary |

**Tái lập** có thể có hai mục tiêu:

- **Semantic reproducibility:** Cùng kết quả nghiệp vụ theo hợp đồng, dù thứ tự serialize hoặc chữ số biểu diễn không quan trọng.
- **Bit-for-bit reproducibility:** Byte đầu ra giống hoàn toàn, cần pin thêm thứ tự, định dạng, runtime và các phụ thuộc serialization.

Phải chọn mục tiêu phù hợp. Nếu dữ liệu tiền có hợp đồng chính xác 2 chữ số thập phân, không chấp nhận sai 0.01 chỉ vì “kết quả gần đúng”. Nếu đo lường khoa học dùng double, có thể yêu cầu sai số trong tolerance đã công bố thay vì byte-for-byte.

### Version sau rollback

Nếu phát hành v2 rồi rollback sang v1, output được publish lại **không tự có cùng revision với bản v1 cũ**: input snapshot có thể đã đổi. Hãy giữ semantic rule version và output revision riêng, ví dụ rule v1 nhưng dataset revision R8 trên snapshot S73. Không sửa nhãn cũ để xóa dấu vết rollback.

## 17. Kiểm thử kế hoạch impact và phạm vi tái xử lý

Một kế hoạch chỉ đúng khi **không bỏ sót tác động**. Bộ kiểm thử cần có cả fixture theo từng event lẫn các trường hợp thay đổi phụ thuộc:

| Test | Kỳ vọng |
| --- | --- |
| Fixture 9 raw, một P03 replay | 8 event unique, không tính lặp P03 |
| Chuyển rate(A) từ 5% lên 6% | Chọn đúng 4 event A |
| B/C không đổi | 4 FeeRow có thể reuse khi assumptions giữ nguyên |
| Fee P01 | 5.00 → 6.00 |
| Fee P03 | 2.50 → 3.00 |
| Fee P05 | 6.00 → 7.20 |
| Fee P07 | 1.50 → 1.80 |
| Day 26/11 | 15.00 → 16.00, vẫn có P02/B |
| Day 27/11 | 6.50 → 7.00 |
| Day 28/11 | 10.50 → 12.00 |
| Day 29/11 | Giữ 2.00 |
| Tổng fee | 34.00 → 37.00; delta=3.00 |
| Input ngày trước mốc hiệu lực | Áp logic cũ theo policy |
| Thay rounding toàn bộ | Predicate phải chọn phạm vi rộng hơn chỉ category A |
| Dimension category đổi hồi tố | Tìm fact theo productId và valid-time, không chỉ category cũ |
| Dedup identity đổi | Reprocess từ raw hoặc nguồn có đủ lineage |
| Timezone đổi | Có thể gỡ khỏi day cũ và thêm day mới |
| Rebuild với thứ tự input đảo | Kết quả chuẩn như nhau khi identity và số học cho phép |
| Reprocess một partition hai lần | Không nhân đôi output |
| Crash sau staging, trước ack | Retry không append tổng lần nữa |
| Tập output v2 thiếu một dirty day | Validation FAIL, chưa publish |
| Tham chiếu snapshot thiếu | Không chọn bản live không được pin |
| Rollback sau publish | Phục vụ revision xác định, không che provenance |

### Test đối chiếu toàn bộ và tăng dần

Trong môi trường kiểm thử, xây một đường **full recompute v2** từ input snapshot và một đường **incremental v2** từ output v1 + affected set. So sánh hai đường trên mọi khóa output sau chuẩn hóa.

Thêm kiểm thử sinh dữ liệu ngẫu nhiên có seed cố định cho các mức rate, amount, category, ngày và số bản replay. Nếu một trường hợp test phát hiện kết quả full/incremental khác nhau, cần điều tra predicate, lineage hoặc cách publish, không nới lỏng assertion một cách tùy tiện.

### Test phạm vi thay đổi

Cố tình đổi thêm một phụ thuộc (ví dụ rounding hoặc category reference) nhưng giữ tên ruleVersion như cũ. Test phải chỉ ra rằng **fingerprint hoặc manifest dependency khác**, và invalidation plan không được coi kết quả cũ là hợp lệ chỉ vì version string giống nhau.

## 18. Quan sát vận hành và kiểm toán

Các metric/cột báo cáo nên có tên và đơn vị rõ:

| Metric | Ý nghĩa |
| --- | --- |
| reprocess_candidates_total | Số event/partition được chọn làm candidate |
| reprocess_recomputed_total | Số logical event đã được tính lại thành công |
| reprocess_reused_total | Số logical event được chứng minh tương đương và reuse |
| reprocess_dirty_partitions | Số partition phải rebuild |
| reprocess_task_attempts_total | Số lần thử, kể cả retry |
| reprocess_task_failures_total{reason} | Số lần lỗi theo reason hữu hạn |
| reprocess_staging_bytes | Dung lượng artifact chưa publish |
| reprocess_validation_failures_total | Số lần kiểm chứng không đạt |
| output_revision_published | Revision hiện hành/metadata tương ứng |
| reprocess_backlog | Số task còn chờ |
| reprocess_lag_seconds | Độ trễ từ sự kiện thay đổi tới publish được kết quả tương ứng |
| checkpoint_duration_seconds | Thời gian checkpoint |
| sink_retry_total | Số lần retry ghi sink |

Không dùng eventId, mã khách hàng hoặc payload làm nhãn metric có cardinality cao. Chi tiết theo event thuộc bảng lineage, log hoặc audit có phân quyền và retention. Counter attempt có thể lớn hơn số logical event, không dùng nó để đối soát số giao dịch.

### Một báo cáo kết thúc job nên có

~~~text
changeId: fee-policy-change-017
inputSnapshot: S72
targetRule: fee-rule-v2
rawMessages: 9
uniqueEvents: 8
replayMessages: 1
recomputedEvents: 4
reusedEvents: 4
dirtyDays: 2026-11-26, 2026-11-27, 2026-11-28
unaffectedDay: 2026-11-29
oldTotalUSD: 34.00
newTotalUSD: 37.00
deltaUSD: 3.00
validation: PASS
publishRevision: R7
~~~

Các giá trị là **fixture minh họa**, không phải kết quả của một job production thực. Báo cáo phải dẫn tới plan, snapshot và bằng chứng validation, không chỉ một dòng “SUCCESS”.

## 19. Bài thực hành theo độ khó tăng dần

### Bài 1 — Phân biệt các loại phiên bản

Cho một thuật toán tính tổng phí có codeBuild thay đổi nhưng ruleVersion giữ nguyên; sau đó cho ruleVersion giữ nguyên nhưng reference category snapshot đổi. Hãy xác định cần ghi metadata nào để nhận diện tình huống.

**Đạt khi:** Nêu được code artifact, semantic rule, config, schema, reference snapshot, input snapshot và output revision là các chiều khác nhau.

### Bài 2 — Tính impact của fixture bằng tay

Từ bảng 8 event duy nhất, tìm các event thuộc rate(A) mới, tính fee v1/v2, tổng từng ngày và delta. Chỉ ra những ngày không cần sửa.

**Đạt khi:** Có 4 event cần recompute, 3 ngày dirty, tổng 34.00 → 37.00 và ngày 29/11 giữ 2.00.

### Bài 3 — Java Collections và Stream API

Chạy ví dụ Java, in thêm danh sách eventId bị ảnh hưởng. Tạo một rule v3 chỉ thay rate(B) thành 7%. Viết predicate chọn dữ liệu ảnh hưởng từ v2 sang v3, sau đó nhóm lại theo ngày.

**Đạt khi:** Predicate không dùng riêng so chuỗi version; daily aggregate còn đủ đóng góp A/C.

### Bài 4 — Cấu hình làm tròn và dữ liệu biên

Tạo các khoản nhỏ có fee nằm đúng điểm hòa khi làm tròn 2 chữ số. Đổi HALF_UP sang HALF_EVEN. So full recompute và incremental plan với predicate chỉ category A.

**Đạt khi:** Chứng minh được vì sao predicate A là thiếu và phải mở rộng phạm vi.

### Bài 5 — Reference version hồi tố

Cho category của một product đổi từ B sang A có hiệu lực trước ngày giao dịch nhưng bản cập nhật dimension đến sau. Dùng temporal join và tìm những event cần tính lại, kể cả những event mà output cũ ghi category B.

**Đạt khi:** Không dựa vào category cũ làm bộ lọc duy nhất, có rút/thêm đóng góp vào nhóm đúng.

### Bài 6 — Batch staging và retry

Tạo plan gồm 3 dirty days; gây crash sau khi ghi ngày 28/11 vào staging nhưng trước khi cập nhật status. Retry task và xác minh không xuất hiện hai kết quả cho ngày 28/11.

**Đạt khi:** Staging idempotent, validation chỉ PASS khi cả 3 ngày đã đủ; live revision cũ không bị trộn.

### Bài 7 — Streaming và phân tán

Thiết kế xử lý event time cùng mốc hiệu lực policy, một late event, một worker rebalance và sink chậm. Dùng checkpoint, task key, replay/backfill và revision.

**Đạt khi:** Kết quả chốt khớp full batch trên cùng snapshot/cutoff; không mất event, không đếm lặp, có provenance version cho mỗi output.

## 20. Checklist trước khi vận hành xử lý tăng dần

- [ ] Ghi semantic rule version, build ID và tham số ảnh hưởng kết quả.
- [ ] Ghi schema, normalization, timezone, rounding và reference snapshot.
- [ ] Ghi input snapshot/cutoff hoặc source positions theo từng nguồn.
- [ ] Ghi output revision và producedBy riêng với validatedFor khi reuse.
- [ ] Không đồng nhất algorithmVersion với checkpoint hoặc business version.
- [ ] Có change impact specification và mốc hiệu lực được kiểm chứng.
- [ ] Candidate predicate bảo thủ: không bỏ sót input có thể thay đổi kết quả.
- [ ] Lan truyền invalidation tới mọi output nhóm/report phụ thuộc.
- [ ] Nếu đổi window/timezone, cập nhật cả nhóm cũ và nhóm mới.
- [ ] Nếu đổi dedup/schema, có nguồn raw đủ để tái dựng dữ liệu.
- [ ] Không âm thầm dùng bảng reference live thay snapshot đã pin.
- [ ] Output từng event và từng nhóm có khóa idempotent.
- [ ] Plan, task, staging và published revision có trạng thái riêng.
- [ ] Chạy lại task không append hoặc cộng tổng hai lần.
- [ ] Validation so full recompute với incremental trên fixture đại diện.
- [ ] Đối soát counts, sum, dirty partitions và lineage ở cùng snapshot.
- [ ] Có checkpoint/recovery và chính sách xử lý late data/correction.
- [ ] Quản lý state migration khi thay stateful operator hoặc ruleVersion.
- [ ] Phân tán có fencing/ownership, giới hạn concurrency và backpressure.
- [ ] Có khả năng rollback về một revision rõ ràng, không sửa provenance cũ.
- [ ] Monitoring phân biệt số event logic và số processing attempts.
- [ ] Không publish khi thiếu dependency hoặc validation chưa PASS.

**Điểm cốt lõi:** Ghi nhận phiên bản thuật toán có ý nghĩa khi nó giúp trả lời chính xác **“kết quả này được tạo từ quy tắc và dữ liệu nào, và thay đổi mới tác động đến kết quả nào?”**. Trong DATA_PROCESSING, muốn xử lý tăng dần đúng phải kết hợp **semantic version, dependency lineage, predicate ảnh hưởng an toàn, kế hoạch rebuild, kiểm chứng và publish idempotent**. Java Collections/Stream API có thể minh họa cách chọn event và aggregate; khi đưa vào batch, streaming hoặc phân tán, còn phải pin snapshot, quản lý event time, state, watermark, backpressure, checkpoint và sink để tái xử lý ít nhất có thể **nhưng không bỏ sót dữ liệu cần sửa**.









