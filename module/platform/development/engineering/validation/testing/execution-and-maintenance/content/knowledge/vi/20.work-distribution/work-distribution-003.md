# Phân biệt ma trận môi trường với chia nhỏ cùng một suite

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhóm kỹ thuật cần tổ chức các đợt kiểm thử sao cho kết quả có thể tái lập, truy vết và vận hành được trong CI/CD. Khi phân phối công việc cho nhiều runner, hai kỹ thuật thường gặp là **ma trận môi trường (environment matrix)** và **chia nhỏ bộ kiểm thử (test sharding)**. Cả hai đều có thể tạo nhiều job chạy song song, nhưng chúng giải quyết hai câu hỏi khác nhau:

- Ma trận môi trường trả lời: *Phần mềm hoạt động như thế nào trên các tổ hợp môi trường được hỗ trợ?*
- Chia nhỏ suite trả lời: *Làm thế nào để thực thi cùng một phạm vi kiểm thử nhanh hơn bằng cách phân chia test cho nhiều worker?*

Phân biệt đúng hai kỹ thuật giúp nhóm chọn phạm vi kiểm thử phù hợp, dự toán tài nguyên chính xác và tránh nhầm lẫn giữa việc tăng độ bao phủ tương thích với việc giảm thời gian chạy.

## 1. Ma trận môi trường là gì?

Ma trận môi trường tạo nhiều lần thực thi dựa trên các giá trị của một hoặc nhiều chiều cấu hình. Mỗi tổ hợp giá trị tạo thành một môi trường kiểm thử độc lập, chẳng hạn:

- Hệ điều hành: Linux, Windows, macOS.
- Phiên bản runtime: Node.js 20, Node.js 22 hoặc các phiên bản Java được hỗ trợ.
- Trình duyệt: Chromium, Firefox, WebKit.
- Cơ sở dữ liệu: PostgreSQL và MySQL, hoặc các phiên bản được hỗ trợ.
- Phiên bản dịch vụ, cấu hình feature flag, kiến trúc CPU hoặc chế độ triển khai.

Mục tiêu của ma trận là kiểm tra tính tương thích và phát hiện hành vi khác nhau giữa các môi trường. Cùng một test hoặc cùng một tập test được chạy trong các ô ma trận để nhóm có thể so sánh kết quả. Phạm vi test trong mỗi ô không nhất thiết luôn giống nhau: nhóm có thể chạy smoke test trên tất cả tổ hợp, unit test trên một số runtime, và bộ hồi quy đầy đủ trên các môi trường đại diện.

Ví dụ, ứng dụng hỗ trợ ba hệ điều hành và hai phiên bản runtime. Ma trận đầy đủ có sáu tổ hợp:

| Ô ma trận | Hệ điều hành | Runtime |
|---:|---|---|
| 1 | Linux | Runtime 20 |
| 2 | Linux | Runtime 22 |
| 3 | Windows | Runtime 20 |
| 4 | Windows | Runtime 22 |
| 5 | macOS | Runtime 20 |
| 6 | macOS | Runtime 22 |

Nếu mỗi ô chạy cùng bộ 300 test, pipeline thực hiện 6 lần bộ test đó, tương đương 1.800 lượt test thực thi (chưa tính retry). Đây là sự mở rộng phạm vi kiểm tra theo môi trường, không phải việc chia 300 test thành sáu phần khác nhau.

## 2. Chia nhỏ cùng một suite là gì?

Chia nhỏ suite, thường gọi là *sharding*, phân tách danh sách test thành nhiều nhóm nhỏ để các worker thực thi đồng thời trong cùng một cấu hình môi trường. Mục tiêu chính là giảm thời gian hoàn thành của một lần chạy suite.

Ví dụ, một suite có 300 test chạy trong cùng môi trường Linux và runtime 22. Nhóm chia thành bốn shard:

| Shard | Phạm vi test | Số test minh họa |
|---:|---|---:|
| 1 | Nhóm test A | 75 |
| 2 | Nhóm test B | 75 |
| 3 | Nhóm test C | 75 |
| 4 | Nhóm test D | 75 |

Bốn worker chạy đồng thời; hợp nhất kết quả của bốn shard phải đại diện cho toàn bộ 300 test trong suite. Trong ví dụ lý tưởng, nếu các shard có thời lượng bằng nhau và không có chi phí khởi động hay tranh chấp tài nguyên, thời gian có thể tiến gần một phần tư thời gian tuần tự. Thực tế thường chậm hơn do test có thời lượng không đều, setup lặp lại, tải dịch vụ dùng chung và thời gian tổng hợp report.

Sharding không tự tạo thêm độ bao phủ môi trường. Bốn worker cùng chạy trên Linux/runtime 22 vẫn chỉ cung cấp bằng chứng cho cấu hình đó. Muốn kiểm tra Windows hoặc runtime khác, cần thêm ma trận môi trường.

## 3. So sánh trực tiếp hai cách phân phối

| Tiêu chí | Ma trận môi trường | Chia nhỏ cùng một suite |
|---|---|---|
| Câu hỏi chính | Có tương thích trên các môi trường hỗ trợ không? | Có thể hoàn thành suite nhanh hơn không? |
| Đơn vị được nhân bản | Tổ hợp cấu hình môi trường | Nhóm test trong cùng suite |
| Phạm vi mỗi job | Một ô môi trường với tập test được chọn | Một phần test của cùng phạm vi suite |
| Mục tiêu | Độ bao phủ tương thích | Thời gian phản hồi và thông lượng |
| Kết quả cần tổng hợp | Kết quả theo từng tổ hợp môi trường | Kết quả của các shard thành một kết quả suite |
| Rủi ro đặc trưng | Số tổ hợp tăng nhanh, khác biệt môi trường | Mất test, trùng test, shard lệch thời lượng, tranh chấp dữ liệu |
| Cách đánh giá | Môi trường nào đạt hoặc thất bại? | Tổng suite đã chạy đủ chưa, shard nào là nút thắt? |

Hai kỹ thuật không loại trừ nhau. Ma trận phân phối các cấu hình môi trường; sharding phân phối test bên trong mỗi cấu hình đó. Vì vậy, chúng có thể được kết hợp trong một pipeline.

## 4. Hình dung hai chiều phân phối

Sơ đồ sau minh họa cách hai kỹ thuật tạo ra công việc:

```mermaid
flowchart TD
    S[Test suite gồm 300 test]
    S --> M[Ma trận môi trường]
    M --> E1[Linux / Runtime 20]
    M --> E2[Linux / Runtime 22]
    M --> E3[Windows / Runtime 22]
    E1 --> A[Shard 1]
    E1 --> B[Shard 2]
    E1 --> C[Shard 3]
    E1 --> D[Shard 4]
    E2 --> E[Shard 1]
    E2 --> F[Shard 2]
    E2 --> G[Shard 3]
    E2 --> H[Shard 4]
    E3 --> I[Shard 1]
    E3 --> J[Shard 2]
    E3 --> K[Shard 3]
    E3 --> L[Shard 4]
    A --> R[Tổng hợp kết quả theo môi trường]
    B --> R
    C --> R
    D --> R
    E --> R
    F --> R
    G --> R
    H --> R
    I --> R
    J --> R
    K --> R
    L --> R
```

Trong sơ đồ, ba ô môi trường, mỗi ô có bốn shard, tạo thành 12 job test. Nếu mỗi shard chứa 75 test, mỗi môi trường vẫn chạy đủ 300 test. Tổng cộng có 900 lượt test thực thi trên ba môi trường, thay vì mỗi môi trường chỉ chạy một phần suite. Đây là ví dụ kết hợp đầy đủ; thực tế có thể dùng số shard khác nhau theo tài nguyên và thời lượng từng môi trường.

## 5. Khi nào nên dùng ma trận môi trường?

Chọn ma trận khi rủi ro chính liên quan đến sự khác biệt giữa các nền tảng hoặc cấu hình được hỗ trợ. Một số tình huống điển hình:

- Thư viện hoặc ứng dụng phải tương thích với nhiều phiên bản runtime.
- Ứng dụng web cần xác minh trên các engine trình duyệt khác nhau.
- Phần mềm desktop hoặc CLI hỗ trợ nhiều hệ điều hành.
- Hệ thống phải hoạt động với nhiều phiên bản cơ sở dữ liệu hoặc dịch vụ bên ngoài.
- Nhóm cần kiểm tra cấu hình bật/tắt feature flag, chế độ mã hóa hoặc biến thể triển khai.

Không phải mọi test đều cần chạy trên mọi ô. Hãy phân loại test theo mức phụ thuộc môi trường:

| Nhóm test | Phạm vi ma trận phù hợp |
|---|---|
| Unit test thuần, ít phụ thuộc hệ điều hành/runtime | Chạy trên một cấu hình chính hoặc một tập runtime đại diện nếu cần kiểm tra tương thích |
| Kiểm thử API và tích hợp cơ sở dữ liệu | Chạy trên các phiên bản dịch vụ thực sự được hỗ trợ |
| Kiểm thử đường dẫn, quyền file, tiến trình hệ điều hành | Chạy trên các hệ điều hành liên quan |
| UI và browser test | Chạy trên các browser engine và phiên bản được cam kết hỗ trợ |
| Smoke test | Có thể chạy trên mọi ô quan trọng để phát hiện sớm lỗi khởi động/cấu hình |
| Full regression | Chạy trên cấu hình chính và các ô có rủi ro cao; mở rộng theo chính sách phát hành |

Với ma trận lớn, ưu tiên các tổ hợp quan trọng thay vì tích Descartes của mọi giá trị. Có thể chọn cấu hình đại diện, cặp giá trị có tương tác rủi ro cao hoặc dùng kỹ thuật pairwise/combinatorial testing. Tuy nhiên, vẫn phải giữ các tổ hợp bắt buộc theo cam kết hỗ trợ và yêu cầu tuân thủ. Việc giảm số ô cần có lý do dựa trên rủi ro, không chỉ dựa trên giới hạn thời gian CI.

## 6. Khi nào nên chia nhỏ cùng một suite?

Chọn sharding khi suite đã có phạm vi cần chạy trong cùng môi trường nhưng thời gian tuần tự quá dài. Thường phù hợp với:

- Unit test hoặc component test có số lượng lớn và độc lập.
- Integration test có thể tạo dữ liệu và tài nguyên riêng cho mỗi worker.
- Bộ regression có nhiều test thời lượng khác nhau nhưng có thể chia mà không phá vỡ phụ thuộc.
- UI test chạy trên cùng một browser/runtime, với tài khoản, session và dữ liệu được cô lập.

Sharding không phù hợp nếu các test phụ thuộc chặt vào thứ tự, sửa cùng một trạng thái không được cô lập hoặc cần một tài nguyên duy nhất không thể chia sẻ an toàn. Trước khi tăng số shard, nhóm nên sửa phụ thuộc và tranh chấp dữ liệu; nếu không, chạy song song có thể tạo flaky test và làm kết quả khó tái lập.

### 6.1. Các cách phân chia shard

**Chia đều theo số lượng test:** đơn giản, dễ cấu hình, phù hợp khi thời lượng test tương đối đồng đều. Nhược điểm là 75 test ở shard này có thể mất nhiều thời gian hơn 75 test ở shard khác.

**Chia theo thời lượng lịch sử:** dùng thời gian chạy từ các lần trước để phân bổ test sao cho tổng thời lượng dự kiến của mỗi shard gần bằng nhau. Cách này thường cân bằng tốt hơn, nhưng cần dữ liệu lịch sử đáng tin cậy và cơ chế cập nhật khi test thay đổi.

**Chia theo nhóm hoặc component:** gom test theo module, tầng hoặc khu vực nghiệp vụ. Cách này giúp sở hữu và chẩn đoán rõ ràng, nhưng có thể tạo shard lệch nếu một component chứa nhiều test chậm.

**Chia động (dynamic sharding):** bộ điều phối phân test cho worker đang sẵn sàng, thường ưu tiên test có thời lượng dự kiến dài. Cách này có thể cân bằng tốt khi thời lượng biến động, nhưng đòi hỏi cơ chế điều phối và báo cáo phức tạp hơn.

### 6.2. Nguyên tắc chia shard đáng tin cậy

1. **Phân vùng đầy đủ:** mọi test thuộc phạm vi phải được gán vào một shard.
2. **Không trùng ngoài chủ đích:** một test không nên chạy lặp trên nhiều shard nếu mục đích chỉ là phân chia suite; test lặp có chủ đích phải được ghi nhận riêng.
3. **Phân vùng ổn định:** cùng commit, cùng manifest test và cùng thuật toán phân chia phải tạo ra phân công có thể tái hiện.
4. **Cân bằng thời lượng:** dùng dữ liệu lịch sử hoặc phân phối theo thời lượng ước tính để giảm thời gian chờ worker cuối cùng.
5. **Cô lập tài nguyên:** mỗi worker có dữ liệu, schema, thư mục tạm, tài khoản hoặc namespace riêng khi cần.
6. **Tổng hợp kết quả:** pipeline chỉ đánh giá suite hoàn tất khi mọi shard bắt buộc đã chạy và report được hợp nhất.

## 7. Kết hợp ma trận và sharding: tính chi phí trước khi mở rộng

Khi kết hợp hai kỹ thuật, số job có thể tăng theo tích:

\[
N_{jobs} = N_{environments} \times N_{shards\ per\ environment}
\]

Nếu có 6 tổ hợp môi trường và 5 shard trên mỗi môi trường, pipeline tạo 30 job. Nếu mỗi shard cần một container dịch vụ, cơ sở dữ liệu và một nhóm kết nối riêng, tải lên hạ tầng có thể tăng nhanh. Thời gian hoàn thành không nhất thiết giảm theo cùng tỷ lệ vì còn giới hạn số runner đồng thời, quota API, pool kết nối và tài nguyên dùng chung.

Một số biện pháp kiểm soát:

- Đặt giới hạn số job đồng thời (`max parallelism`) theo năng lực runner và dịch vụ phụ trợ.
- Chạy ma trận đầy đủ theo lịch hoặc trước release, còn pull request dùng một tập môi trường đại diện và bộ test nhanh.
- Dùng số shard khác nhau theo môi trường nếu thời lượng hoặc tài nguyên không đồng đều.
- Ưu tiên chạy smoke test trên ma trận rộng và full regression trên cấu hình chính hoặc tổ hợp rủi ro cao.
- Theo dõi queue time, execution time, CPU, RAM, kết nối, chi phí runner và thời gian cleanup.
- Khi một ô môi trường thất bại, giữ log và metadata của ô đó để chẩn đoán riêng; không làm mất kết quả của các ô còn lại.

### Ví dụ ước lượng

Giả sử suite có 600 test, thời gian tuần tự là 60 phút. Nhóm cần kiểm tra ba môi trường và cân nhắc bốn shard mỗi môi trường.

| Phương án | Số môi trường | Shard mỗi môi trường | Tổng job | Phạm vi thực thi |
|---|---:|---:|---:|---|
| A. Một môi trường, tuần tự | 1 | 1 | 1 | 600 test một lần |
| B. Ma trận | 3 | 1 | 3 | 600 test trên mỗi môi trường; tổng 1.800 lượt test |
| C. Sharding | 1 | 4 | 4 | 150 test mỗi shard; hợp nhất thành 600 test trên một môi trường |
| D. Kết hợp | 3 | 4 | 12 | 150 test mỗi shard trên từng môi trường; tổng 1.800 lượt test |

Phương án B mở rộng kiểm tra tương thích, phương án C giảm thời gian chạy suite trên một môi trường, phương án D thực hiện cả hai. Nếu giới hạn CI chỉ cho phép chạy bốn job cùng lúc, 12 job của phương án D sẽ được xếp thành nhiều đợt; thời gian thực tế cần tính cả thời gian chờ. Không nên dự báo thời gian chỉ bằng cách lấy 60 phút chia cho số shard.

## 8. Quản lý dữ liệu, trạng thái và tài nguyên giữa các worker

Ma trận và sharding đều có thể tạo nhiều lần thực thi đồng thời. Tuy nhiên, phạm vi cô lập khác nhau:

- Với **ma trận**, mỗi ô môi trường cần được nhận diện rõ và không dùng nhầm artifact, cấu hình hoặc report của ô khác. Nếu các ô dùng dịch vụ dùng chung, phải kiểm soát ảnh hưởng chéo giữa các phiên bản và dữ liệu.
- Với **sharding**, các worker cùng thuộc một lần chạy suite nên cần phân vùng dữ liệu để không sửa cùng bản ghi, ghi đè cùng file, dùng trùng cổng hoặc tiêu thụ cùng một message ngoài dự kiến.
- Khi **kết hợp**, namespace tài nguyên nên chứa cả mã lần chạy, mã môi trường và mã shard, ví dụ `run-abc-linux-node22-shard-2`. Quy tắc đặt tên phải tránh ký tự không hợp lệ của nền tảng và có giới hạn độ dài phù hợp.

Mỗi job nên khởi tạo tài nguyên của mình, ghi metadata cần thiết và dọn đúng phần sở hữu khi hoàn tất. Cleanup cần an toàn khi job timeout hoặc bị hủy; có thể cần một bước dọn theo run ID để thu hồi tài nguyên còn sót. Không dùng chung một database schema hoặc tài khoản có trạng thái mutable giữa các shard nếu test có thể thay đổi dữ liệu.

## 9. Báo cáo và truy vết kết quả

Report cần cho phép trả lời cả câu hỏi theo môi trường lẫn theo shard. Mỗi kết quả nên chứa:

- Commit, branch/pull request, phiên bản artifact và mã lần chạy.
- Hệ điều hành, runtime, browser, phiên bản dịch vụ và các biến cấu hình quan trọng.
- Tên hoặc chỉ số shard, danh sách test được phân công và thuật toán phân chia.
- Thời gian bắt đầu/kết thúc, worker/runner, retry và trạng thái từng test.
- Log, report test, seed dữ liệu và liên kết artifact cần thiết để tái hiện.

Khi tổng hợp, tạo ít nhất hai góc nhìn:

1. **Theo môi trường:** một ô có đạt hay không, test nào thất bại trên riêng ô đó, và khác biệt giữa các môi trường là gì.
2. **Theo suite:** tất cả shard đã hoàn thành chưa, có test nào bị thiếu hoặc trùng không, thời lượng shard nào dài nhất, và trạng thái cuối cùng của suite là gì.

Không nên chỉ gộp mọi kết quả thành một trạng thái pass/fail. Một lỗi chỉ xuất hiện trên Windows có ý nghĩa khác với một test thất bại ngẫu nhiên trên một shard bất kỳ. Giữ liên kết đến report chi tiết giúp phân biệt lỗi tương thích, lỗi sản phẩm, flaky test và lỗi hạ tầng.

## 10. Xử lý lỗi, retry và flaky test

Nếu một ô ma trận thất bại, trước hết xác định lỗi có gắn với môi trường hay không. So sánh phiên bản runtime, đường dẫn file, quyền, locale, timezone, encoding, browser engine, cấu hình dịch vụ và dữ liệu. Chạy lại có kiểm soát trên cùng ô để xác minh khả năng tái hiện; không kết luận ngay rằng lỗi là do nền tảng.

Nếu một shard thất bại, kiểm tra danh sách test của shard, log theo worker, trạng thái dữ liệu và tài nguyên dùng chung. Một test chỉ thất bại khi chạy cùng test khác có thể chỉ ra phụ thuộc thứ tự hoặc xung đột dữ liệu. Thử chạy test riêng lẻ với cùng seed và sau đó chạy lại cùng nhóm để xác định nguyên nhân.

Retry phải có giới hạn và lưu kết quả lần đầu. Nếu test pass sau retry, vẫn ghi nhận tín hiệu flaky; nếu hạ tầng bị gián đoạn, phân loại riêng và lưu bằng chứng. Không đánh dấu suite thành công khi một shard bắt buộc chưa có report hoặc bị bỏ qua do lỗi điều phối.

## 11. Chọn chiến lược phân phối theo mục tiêu

| Nhu cầu hiện tại | Chiến lược nên ưu tiên | Câu hỏi kiểm chứng |
|---|---|---|
| Xác minh ứng dụng trên nhiều hệ điều hành/runtime | Ma trận môi trường | Các tổ hợp nào nằm trong cam kết hỗ trợ? |
| Suite trên môi trường chính mất quá nhiều thời gian | Chia nhỏ suite | Test có độc lập và dữ liệu có thể cô lập không? |
| Cần cả tương thích rộng và phản hồi nhanh | Kết hợp ma trận và sharding có giới hạn | Tổng số job, quota và chi phí có nằm trong ngân sách không? |
| CI có runner hoặc dịch vụ phụ trợ hạn chế | Ma trận chọn lọc hoặc ít shard hơn | Tổ hợp nào có rủi ro cao nhất và cần chạy trước? |
| Test phụ thuộc thứ tự hoặc trạng thái dùng chung | Sửa thiết kế test trước khi sharding | Có thể loại bỏ phụ thuộc hoặc tạo tài nguyên riêng không? |

Quyết định nên dựa trên dữ liệu thời gian, lỗi theo môi trường, mức độ hỗ trợ sản phẩm và ngân sách CI. Có thể bắt đầu bằng một môi trường chính để ổn định suite, sau đó mở rộng ma trận theo cam kết tương thích. Khi suite trở nên chậm, đo từng nhóm test rồi chọn sharding ở những nhóm độc lập. Sau mỗi thay đổi, so sánh cả thời gian, tỷ lệ chạy sạch, độ bao phủ và mức tiêu thụ tài nguyên.

## 12. Checklist trước khi triển khai

- [ ] Đã xác định rõ mục tiêu là kiểm tra tương thích, giảm thời gian suite hay cả hai.
- [ ] Ma trận chỉ gồm các tổ hợp môi trường có căn cứ từ cam kết hỗ trợ hoặc rủi ro.
- [ ] Phạm vi test cho từng ô ma trận được ghi rõ; không giả định mọi ô phải chạy cùng một tập test.
- [ ] Shard bao phủ toàn bộ test thuộc phạm vi, không bỏ sót hoặc trùng ngoài chủ đích.
- [ ] Cách phân chia shard ổn định, có thể tái lập và cân bằng theo thời lượng khi cần.
- [ ] Test, dữ liệu, tài khoản, file, cổng và dịch vụ được cô lập giữa các worker.
- [ ] Số job đồng thời phù hợp với giới hạn runner, CPU, RAM, kết nối và dịch vụ phụ trợ.
- [ ] Report lưu metadata môi trường, shard, commit, seed, retry và log.
- [ ] Kết quả được tổng hợp riêng theo môi trường và theo toàn bộ suite.
- [ ] Job lỗi, bị hủy hoặc thiếu report không bị tính nhầm là suite đạt.
- [ ] Retry có giới hạn; flaky test và lỗi hạ tầng được ghi nhận riêng.
- [ ] Có kế hoạch xem xét lại ma trận, số shard và ngân sách khi suite hoặc nền tảng thay đổi.

Ma trận môi trường giúp xác minh phần mềm trên các cấu hình được hỗ trợ; sharding giúp chia một phạm vi kiểm thử thành các phần có thể thực thi đồng thời. Khi kết hợp có chủ đích, hai kỹ thuật tạo ra độ bao phủ tương thích và thời gian phản hồi phù hợp. Điều kiện để chúng đáng tin cậy là phân công đầy đủ, cô lập đúng, giới hạn tài nguyên rõ ràng và báo cáo có thể truy vết đến từng môi trường, shard và test.
