# Phân biệt tương quan của chỉ số và nguyên nhân cải thiện

Sau khi áp dụng continuous inspection, nhóm thường quan sát thấy một số chỉ số thay đổi: coverage tăng, số finding giảm, duplication thấp hơn, complexity được cải thiện hoặc thời gian xử lý issue ngắn hơn. Những thay đổi này là tín hiệu hữu ích, nhưng chúng chưa tự chứng minh rằng một biện pháp cụ thể đã tạo ra cải thiện.

Ví dụ, sau khi bật quality gate mới, số bug production giảm. Có thể gate đã giúp ngăn lỗi; cũng có thể trong cùng giai đoạn nhóm giảm lượng release, thay đổi quy trình review, bổ sung test thủ công hoặc sản phẩm bước vào mùa ít sử dụng. Nếu chỉ nhìn hai đường biểu đồ cùng đi xuống, ta chưa biết yếu tố nào gây ra thay đổi. Tương tự, coverage tăng có thể đến từ test tốt hơn, nhưng cũng có thể do source scope bị thu hẹp hoặc một nhóm file được loại khỏi mẫu số.

Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** và chương **Đo lường cải tiến**. Mục tiêu là giúp bạn phân biệt tương quan với quan hệ nhân quả, xây dựng giả thuyết có thể kiểm tra, chọn baseline và nhóm so sánh phù hợp, nhận diện yếu tố gây nhiễu, rồi diễn giải kết quả cải tiến bằng nhiều nguồn bằng chứng thay vì dựa vào một metric đơn lẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tương quan (correlation) và quan hệ nhân quả (causation).
- Giải thích vì sao hai chỉ số thay đổi cùng lúc chưa chứng minh chỉ số này gây ra chỉ số kia.
- Xác định can thiệp, kết quả mong đợi, cơ chế tác động và các yếu tố gây nhiễu.
- Phân biệt leading indicators và lagging indicators trong continuous inspection.
- Chọn metric, mẫu số, baseline và khoảng thời gian phù hợp.
- Dùng nhóm so sánh, rollout theo giai đoạn hoặc chuỗi thời gian để tăng độ tin cậy.
- Nhận diện measurement drift, selection bias, seasonality và regression to the mean.
- Đánh giá cải tiến bằng dữ liệu định lượng kết hợp bằng chứng kỹ thuật.
- Viết báo cáo nêu rõ mức độ chắc chắn và giới hạn của kết luận.

## 2. Tương quan và quan hệ nhân quả khác nhau thế nào?

**Tương quan** mô tả việc hai biến có xu hướng thay đổi cùng nhau hoặc có mối liên hệ thống kê. **Quan hệ nhân quả** là khi một thay đổi ở yếu tố này tạo ra thay đổi ở yếu tố kia trong những điều kiện xác định.

Nếu số giờ review tăng cùng lúc với số defect giảm, ta có thể nói hai chỉ số có liên hệ trong dữ liệu đã quan sát. Nhưng chưa thể kết luận tăng giờ review là nguyên nhân duy nhất làm defect giảm. Có thể nhóm vừa tuyển thêm developer senior, giảm độ phức tạp của thay đổi, hoặc chỉ nhận ít PR hơn.

### Ví dụ trong continuous inspection

| Quan sát | Điều có thể nói | Điều chưa thể kết luận |
|---|---|---|
| Coverage tăng và defect giảm. | Hai chỉ số cùng cải thiện trong kỳ quan sát. | Coverage tăng đã trực tiếp làm defect giảm. |
| PR gate được bật và finding nghiêm trọng giảm. | Finding nghiêm trọng giảm sau khi gate được áp dụng. | Gate là nguyên nhân duy nhất của mức giảm. |
| Thời gian CI giảm và merge lead time giảm. | Hai thời gian cùng giảm. | CI nhanh hơn chắc chắn làm toàn bộ lead time giảm. |
| Duplication giảm và tốc độ sửa lỗi tăng. | Các thay đổi xảy ra trong cùng giai đoạn. | Giảm duplication tự nó làm tốc độ sửa lỗi tăng. |
| Số issue đóng tăng và backlog giảm. | Nhiều issue được chuyển sang trạng thái đóng. | Nợ kỹ thuật thực sự giảm nếu chưa xác minh remediation. |

Một kết luận nhân quả cần có lập luận về cơ chế, thứ tự thời gian, các yếu tố thay thế và bằng chứng phù hợp. Mức bằng chứng cần thiết phụ thuộc vào mức độ quan trọng của quyết định.

## 3. Xây dựng chuỗi nhân quả trước khi chọn metric

Trước khi triển khai một biện pháp cải tiến, hãy mô tả cách bạn kỳ vọng nó tạo ra kết quả.

Một chuỗi logic đơn giản:

**Can thiệp → thay đổi hành vi/quy trình → thay đổi đầu ra kỹ thuật → thay đổi kết quả vận hành.**

Ví dụ:

1. Can thiệp: đưa static analysis feedback vào PR và yêu cầu xử lý finding blocking mới.
2. Thay đổi quy trình: developer nhận finding sớm hơn và sửa trước merge.
3. Đầu ra kỹ thuật: số finding nghiêm trọng mới lọt vào nhánh chính giảm.
4. Kết quả vận hành kỳ vọng: ít bug liên quan đến nhóm vấn đề đó xuất hiện sau release.

Chuỗi này tạo ra các giả thuyết có thể kiểm tra. Nếu finding mới giảm nhưng defect production không đổi, có thể gate đang ngăn một loại issue nhưng chưa tác động đến nguyên nhân của incident, hoặc thời gian quan sát chưa đủ dài.

### Ví dụ logic model

```mermaid
flowchart LR
    A[Can thiệp: PR quality gate] --> B[Developer nhận feedback sớm]
    B --> C[Finding blocking được sửa trước merge]
    C --> D[Ít issue thuộc nhóm rule đi vào main]
    D --> E[Ít defect liên quan sau release]
    F[Training, team mix, release volume] --> B
    F --> E
    G[Analyzer/profile changes] --> C
    H[Scope and baseline] --> C
```

Sơ đồ cho thấy còn những yếu tố khác có thể tác động đến kết quả. Khi đánh giá, cần kiểm tra liệu thay đổi quan sát được có đi qua cơ chế dự kiến hay không.

## 4. Định nghĩa rõ can thiệp và kết quả

Một đánh giá nhân quả yếu thường bắt đầu bằng một can thiệp quá mơ hồ, chẳng hạn “cải thiện chất lượng review”. Hãy mô tả điều gì thực sự thay đổi.

Can thiệp nên xác định:

- **Đối tượng:** repository, module, team hoặc loại PR nào chịu tác động?
- **Thời điểm:** bắt đầu áp dụng từ ngày, commit hoặc release nào?
- **Nội dung:** rule/profile/gate, quy trình review hoặc công cụ nào thay đổi?
- **Mức tuân thủ:** bao nhiêu PR thực sự đi qua kiểm tra mới?
- **Đối chứng:** nhóm hoặc giai đoạn nào chưa áp dụng thay đổi?
- **Kết quả chính:** metric nào được kỳ vọng thay đổi và theo hướng nào?
- **Thời gian trễ:** cần bao lâu để tác động xuất hiện?

Kết quả (outcome) cũng cần định nghĩa rõ. “Ít bug hơn” cần nói bug nào, severity nào, thuộc module nào, trong khoảng thời gian nào và tính theo số tuyệt đối hay tỷ lệ trên lượng thay đổi/release.

## 5. Chọn leading và lagging indicators

Một cải tiến thường tạo ra thay đổi ở quy trình trước khi tác động đến kết quả cuối.

| Loại chỉ số | Ý nghĩa | Ví dụ trong continuous inspection |
|---|---|---|
| **Leading indicator** | Tín hiệu sớm cho biết hành vi/quy trình đã thay đổi. | Tỷ lệ PR có scan hoàn tất, thời gian từ finding đến triage, tỷ lệ finding blocking được sửa trước merge. |
| **Intermediate indicator** | Kết quả kỹ thuật gần với can thiệp. | Finding nghiêm trọng mới trên mã mới, branch coverage mã mới, số violation architecture mới. |
| **Lagging indicator** | Kết quả xuất hiện sau một khoảng thời gian. | Defect production, incident, rollback, hotfix hoặc chi phí bảo trì. |

Ví dụ, sau khi thêm required PR checks, leading indicator có thể là tỷ lệ PR được scan thành công. Intermediate indicator là số finding blocking mới được xử lý trước merge. Lagging indicator là số defect production liên quan trong các release tiếp theo.

Nếu chỉ đo lagging indicator, tác động có thể xuất hiện quá muộn để điều chỉnh. Nếu chỉ đo leading indicator, nhóm có thể nhầm việc tuân thủ quy trình với cải thiện chất lượng thực tế. Nên theo dõi cả hai.

## 6. Chọn metric và mẫu số phù hợp

Số tuyệt đối thường bị ảnh hưởng bởi quy mô hoạt động. Một team có 100 PR có thể tạo nhiều finding hơn team có 20 PR, dù tỷ lệ vấn đề thấp hơn.

Hãy cân nhắc các dạng đo:

- Số finding mới trên 100 PR.
- Số defect trên 1.000 lần triển khai hoặc trên một khoảng release ổn định.
- Tỷ lệ PR có finding blocking mới.
- Thời gian trung vị từ phát hiện đến remediation.
- Coverage theo line/branch với source scope cố định.
- Tỷ lệ module có quality gate đạt, kèm số module được đánh giá.
- Số incident thuộc nhóm rủi ro trên tổng số request hoặc transaction nếu phù hợp.

### Ví dụ chuẩn hóa số finding

| Giai đoạn | Số PR | Finding blocking mới | Finding/100 PR |
|---|---:|---:|---:|
| Trước can thiệp | 40 | 20 | 50 |
| Sau can thiệp | 80 | 28 | 35 |

Số finding tuyệt đối tăng từ 20 lên 28, nhưng số PR tăng gấp đôi và tỷ lệ finding trên 100 PR giảm từ 50 xuống 35. Điều đó cho thấy tỷ lệ có thể đã cải thiện, nhưng vẫn chưa chứng minh can thiệp là nguyên nhân. Cần kiểm tra mix PR, scope scan, analyzer version và các thay đổi đồng thời.

### Chọn mẫu số có ý nghĩa

Mẫu số nên phản ánh cơ hội phát sinh vấn đề. Ví dụ:

- Finding theo PR phù hợp khi PR có quy mô tương đối tương đương; nếu khác biệt lớn, có thể cần chuẩn hóa thêm theo changed LOC hoặc module.
- Defect theo release phù hợp nếu release có quy mô và mức sử dụng tương đối ổn định.
- Defect theo request/transaction phù hợp khi traffic thay đổi đáng kể.
- Coverage phần trăm cần ghi rõ số dòng/nhánh được tính và source scope.

Không có mẫu số chuẩn cho mọi metric. Chọn theo câu hỏi và công bố định nghĩa để người đọc diễn giải đúng.

## 7. Thiết lập baseline trước khi thay đổi

Baseline là dữ liệu tham chiếu trước can thiệp. Nếu không ghi lại baseline, nhóm khó xác định mức thay đổi và có thể chọn mốc có lợi sau khi đã thấy kết quả.

Một baseline tốt cần:

- Khoảng thời gian đủ đại diện cho hoạt động bình thường.
- Metric có định nghĩa và mẫu số rõ.
- Source scope, analyzer version, rule profile và gate policy được ghi lại.
- Commit/release và thời điểm bắt đầu được lưu.
- Dữ liệu thiếu, incident bất thường và thay đổi lớn được chú thích.
- Không chọn riêng một tuần tốt hoặc xấu chỉ để tạo mức chênh lệch lớn.

### Không dùng một snapshot làm baseline nếu dữ liệu biến động mạnh

Nếu defect production thay đổi mạnh theo mùa hoặc số PR mỗi tuần không ổn định, hãy dùng nhiều tuần/tháng để hiểu phân phối thông thường. Có thể dùng trung vị, trung bình có trọng số hoặc khoảng dao động phù hợp thay vì một giá trị duy nhất.

Baseline cũng cần được bảo vệ khỏi measurement drift. Nếu analyzer hoặc rule profile thay đổi, hãy chạy so sánh trên cùng commit hoặc ghi mốc mới, thay vì nối thẳng hai chuỗi dữ liệu không tương đương.

## 8. Nhận diện yếu tố gây nhiễu (confounders)

Confounder là yếu tố có thể ảnh hưởng cả can thiệp và kết quả, khiến mối liên hệ quan sát được bị diễn giải sai.

Ví dụ, team có nhiều senior engineer hơn có thể vừa có khả năng áp dụng quality practices tốt hơn, vừa tạo ít defect hơn. Nếu team này là nhóm đầu tiên bật quality gate, ta có thể nhầm hiệu quả sẵn có của team với tác động của gate.

Các yếu tố gây nhiễu thường gặp:

- Quy mô và độ phức tạp của PR.
- Kinh nghiệm và thành phần nhân sự trong team.
- Thay đổi kiến trúc, framework hoặc dependency.
- Release volume, traffic và mức sử dụng sản phẩm.
- Thay đổi quy trình review, test hoặc deployment.
- Incident lớn, migration hoặc freeze release.
- Analyzer, rule profile, JDK và build plugin version.
- Exclusions, baseline và source scope.
- Flaky tests, runner capacity và tỷ lệ scan hoàn tất.
- Mùa vụ hoặc chu kỳ kinh doanh.

### Lập bảng confounder trước khi kết luận

| Yếu tố | Có thể ảnh hưởng đến | Cách theo dõi/kiểm soát |
|---|---|---|
| PR size/mix | Finding count, review time, defect rate. | Changed LOC, số file, loại thay đổi và module. |
| Team experience | Review quality, remediation và defect. | Team/cohort, thay đổi nhân sự và mức hỗ trợ. |
| Release volume | Incident/defect count. | Release count, deployment frequency và traffic. |
| Analyzer/profile upgrade | Finding count, severity và gate pass rate. | Version, rule/profile revision và dual-run. |
| Source exclusions | Coverage, duplication và issue count. | Exclusion list, LOC/file count bị loại. |
| Test suite changes | Coverage và defect detection. | Test count, test types, skipped/flaky rate. |

Không phải yếu tố nào cũng có thể kiểm soát hoàn toàn. Mục tiêu là ghi nhận các yếu tố quan trọng, đánh giá mức ảnh hưởng và tránh khẳng định quá mức.

## 9. Cẩn thận với nguyên nhân ngược và biến trung gian

**Reverse causality** xảy ra khi ta hiểu nhầm chiều tác động. Ví dụ, team có ít incident có thể có nhiều thời gian đầu tư test và refactor; khi đó ít incident có thể giúp tăng thời gian cải tiến, chứ không chỉ cải tiến làm giảm incident.

**Mediator** là biến trung gian nằm trên đường tác động. Ví dụ:

`PR gate → finding được sửa trước merge → defect liên quan giảm`.

Số finding được sửa trước merge là biến trung gian. Nếu muốn biết gate hoạt động qua cơ chế nào, cần đo cả việc gate được thực thi và finding có thực sự được remediation.

Phân biệt mediator với confounder giúp tránh kiểm soát nhầm biến. Nếu mục tiêu là đo tổng tác động của gate, việc loại bỏ ảnh hưởng của một mediator có thể làm đánh giá mất đi một phần chính tác động cần đo. Với đánh giá phức tạp, cần xác định rõ câu hỏi nhân quả trước khi chọn biến để điều chỉnh.

## 10. So sánh trước và sau: hữu ích nhưng chưa đủ

Phương pháp đơn giản là so sánh metric trước và sau khi triển khai cải tiến. Nó dễ thực hiện nhưng dễ bị ảnh hưởng bởi yếu tố khác thay đổi cùng thời điểm.

### Ví dụ

Sau khi bật PR gate, số defect production trong quý giảm từ 18 xuống 11. Ta có thể báo cáo:

- Số defect ghi nhận giảm 7, tương đương khoảng 39% so với quý trước.
- Đây là thay đổi quan sát được sau khi gate được triển khai.
- Chưa thể quy toàn bộ mức giảm cho gate nếu release volume, traffic, team mix hoặc cách phân loại defect cũng thay đổi.

### Khi nào before-after hữu ích?

- Can thiệp và thời điểm bắt đầu rõ ràng.
- Có đủ dữ liệu trước và sau.
- Metric và source scope giữ ổn định.
- Không có thay đổi lớn khác cùng thời điểm hoặc đã ghi nhận được.
- Kết quả được xem như tín hiệu ban đầu, không phải bằng chứng nhân quả cuối cùng.

Nếu có thể, hãy bổ sung nhóm so sánh hoặc chuỗi thời gian dài hơn.

## 11. Dùng nhóm so sánh khi có thể

Một nhóm so sánh giúp ước lượng điều gì có thể đã xảy ra nếu nhóm can thiệp chưa áp dụng thay đổi. Nhóm này không nhất thiết phải là đối chứng hoàn hảo, nhưng cần tương đồng về quy mô, loại công việc, công nghệ và xu hướng trước can thiệp.

Ví dụ, một tổ chức có 8 repository Java. Bốn repository áp dụng PR gate mới trước; bốn repository còn lại tiếp tục quy trình cũ trong một giai đoạn ngắn. Ta theo dõi finding rate, test failure và defect rate ở cả hai nhóm.

### Điều kiện cần xem xét

- Hai nhóm có xu hướng trước can thiệp tương tự không?
- Khối lượng và loại thay đổi có tương đồng không?
- Nhóm so sánh có bị ảnh hưởng gián tiếp bởi can thiệp không?
- Có khác biệt lớn về team experience hoặc criticality không?
- Việc chọn nhóm có tạo selection bias không?

Không nên giữ nhóm so sánh không được bảo vệ chỉ để có dữ liệu. Có thể dùng rollout theo giai đoạn hoặc phương pháp phân tích chuỗi thời gian nếu không thể duy trì đối chứng.

## 12. Rollout theo giai đoạn để học từ dữ liệu

Thay vì bật một policy mới cho toàn bộ repository cùng lúc, có thể triển khai theo nhóm hoặc module:

1. Chọn một nhóm thử nghiệm có owner và scope rõ.
2. Ghi baseline và các metric trước can thiệp.
3. Áp dụng thay đổi, ghi lại mức tuân thủ và lỗi vận hành.
4. So sánh với nhóm chưa áp dụng hoặc giai đoạn trước.
5. Thu thập feedback và điều chỉnh rule/profile.
6. Mở rộng khi kết quả và quy trình đã ổn định.

Rollout theo giai đoạn giúp giảm rủi ro vận hành và tạo cơ hội quan sát. Tuy nhiên, nhóm thử nghiệm có thể khác nhóm còn lại, hoặc các nhóm chia sẻ library và reviewer nên bị ảnh hưởng chéo. Hãy ghi những giới hạn đó trong kết luận.

## 13. Chuỗi thời gian và difference-in-differences

Khi có dữ liệu theo tuần/tháng, chuỗi thời gian giúp phân biệt thay đổi ngắn hạn với xu hướng dài hạn.

### Interrupted time series

Interrupted time series theo dõi metric qua nhiều điểm trước và sau một can thiệp. Thay vì chỉ so sánh hai snapshot, nhóm xem xét mức và xu hướng thay đổi sau thời điểm áp dụng.

Phương pháp này hữu ích khi:

- Có đủ điểm dữ liệu trước và sau.
- Thời điểm can thiệp xác định được.
- Không có thay đổi khác lớn cùng thời điểm hoặc có thể mô hình hóa.
- Định nghĩa metric ổn định qua chuỗi.

### Difference-in-differences (DiD)

Difference-in-differences so sánh mức thay đổi của nhóm được can thiệp với mức thay đổi của nhóm so sánh.

Ví dụ minh họa:

| Nhóm | Finding/100 PR trước | Finding/100 PR sau | Thay đổi |
|---|---:|---:|---:|
| Áp dụng gate | 50 | 30 | -20 |
| Chưa áp dụng | 45 | 38 | -7 |

Ước lượng DiD đơn giản là `-20 - (-7) = -13` finding trên 100 PR. Có thể diễn giải rằng nhóm áp dụng gate giảm thêm 13 finding/100 PR so với mức thay đổi ở nhóm so sánh trong giai đoạn này.

Đây không tự động là bằng chứng nhân quả chắc chắn. DiD dựa trên các giả định, đặc biệt là **parallel trends**: nếu không có can thiệp, xu hướng của hai nhóm được kỳ vọng tương tự. Cũng cần xem xét thay đổi thành phần nhóm, spillover, thời điểm can thiệp khác nhau và các chính sách đồng thời.

Không cần dùng phương pháp thống kê phức tạp cho mọi cải tiến nhỏ. Nhưng khi quyết định đầu tư lớn hoặc tuyên bố tác động rộng, thiết kế đánh giá cần chặt chẽ hơn.

## 14. Nhận diện Simpson’s paradox và thay đổi thành phần nhóm

Một xu hướng tổng hợp có thể đi ngược xu hướng trong từng nhóm nếu thành phần dữ liệu thay đổi. Hiện tượng này thường được gọi là Simpson’s paradox.

Ví dụ, sau khi thay đổi quy trình, tỷ lệ finding tổng thể giảm vì số PR ở module dễ kiểm tra tăng mạnh, trong khi tỷ lệ ở module rủi ro cao không cải thiện. Nếu chỉ xem tổng, nhóm có thể kết luận sai.

Để giảm nguy cơ:

- Phân tích theo module, loại PR, ngôn ngữ hoặc mức rủi ro.
- Báo cáo cả số tổng và phân tầng.
- Theo dõi thành phần dữ liệu ở từng kỳ.
- Tránh so sánh hai kỳ có mix thay đổi mạnh mà không chuẩn hóa.
- Không chọn riêng nhóm có kết quả tốt để báo cáo thành công.

### Ví dụ phân tầng

| Module | Finding rate trước | Finding rate sau | PR share trước | PR share sau |
|---|---:|---:|---:|---:|
| Module A, rủi ro thấp | 20 | 15 | 30% | 70% |
| Module B, rủi ro cao | 60 | 58 | 70% | 30% |

Mỗi module chỉ cải thiện nhẹ, nhưng tỷ trọng PR của module dễ kiểm tra tăng mạnh nên tỷ lệ tổng có thể giảm nhiều. Báo cáo theo module cho thấy nơi nào thực sự thay đổi và nơi nào vẫn cần hành động.

## 15. Measurement drift có thể giả dạng cải thiện

Measurement drift là thay đổi cách đo hoặc dữ liệu đầu vào khiến metric biến động mà không phản ánh thay đổi tương ứng trong chất lượng.

Các nguyên nhân thường gặp:

- Analyzer hoặc language plugin được nâng cấp.
- Rule/profile, severity hoặc threshold thay đổi.
- Source scope và exclusions được sửa.
- Baseline hoặc định nghĩa new code thay đổi.
- Coverage tool, test suite hoặc compiler thay đổi.
- Generated code được thêm/bỏ khỏi phạm vi.
- Finding fingerprint hoặc cách deduplicate thay đổi.
- Report thiếu hoặc scan không hoàn tất nhưng bị coi như zero.

### Kiểm soát measurement drift

- Lưu toolchain, profile, baseline và source scope cùng report.
- Chạy old/new analyzer trên cùng commit khi nâng cấp.
- Đánh dấu ngày thay đổi cách đo trên dashboard.
- Không nối chuỗi metric không tương đương thành một trend liền mạch.
- Phân biệt `0 findings` với `no report`, `scan error` và `not analyzed`.
- Lưu raw report và manifest để tái kiểm tra.

Nếu định nghĩa thay đổi đáng kể, hãy bắt đầu chuỗi metric mới hoặc cung cấp phương pháp chuyển đổi đã xác minh. Đừng sửa dữ liệu lịch sử để làm cho biểu đồ trông liên tục.

## 16. Regression to the mean và lựa chọn thời điểm

Regression to the mean xảy ra khi một giá trị cực đoan có xu hướng gần mức trung bình hơn ở lần đo tiếp theo, ngay cả khi không có can thiệp.

Ví dụ, một team có số defect tăng đột biến trong tháng có incident lớn. Ngay cả khi không thay đổi quy trình, số defect tháng sau có thể giảm về mức thông thường. Nếu nhóm bắt đầu chương trình cải tiến ngay sau tháng bất thường đó và chỉ so sánh hai tháng, tác động có thể bị phóng đại.

Để tránh:

- Dùng nhiều điểm dữ liệu trước can thiệp.
- Ghi chú incident hoặc sự kiện bất thường.
- Không chọn baseline chỉ vì nó là mức xấu nhất.
- Theo dõi xu hướng sau can thiệp đủ lâu.
- So sánh với nhóm hoặc chuỗi tham chiếu khi phù hợp.

## 17. Chọn cửa sổ thời gian và độ trễ hợp lý

Các metric phản ứng ở tốc độ khác nhau:

- PR feedback time có thể thay đổi ngay sau khi pipeline được tối ưu.
- Finding rate trên mã mới có thể thay đổi sau vài tuần.
- Overall duplication hoặc technical debt cần nhiều sprint để biến động rõ.
- Defect production và incident có thể cần nhiều release để phản ánh tác động.

Chọn cửa sổ quá ngắn dễ bị nhiễu bởi một vài PR hoặc incident. Chọn cửa sổ quá dài có thể trộn nhiều thay đổi khác nhau.

Hãy xác định trước:

- Khoảng baseline.
- Ngày bắt đầu can thiệp.
- Thời gian rollout/learning period.
- Khoảng đo kết quả ngắn hạn và dài hạn.
- Độ trễ dự kiến giữa can thiệp và outcome.
- Điều kiện dừng hoặc đánh giá lại.

Không nên chọn cửa sổ sau khi đã xem kết quả chỉ để tìm khoảng thời gian có con số đẹp nhất. Nếu cần thay đổi cửa sổ, ghi rõ lý do và báo cáo cả kết quả ban đầu.

## 18. Kết hợp metric với bằng chứng kỹ thuật

Một kết luận đáng tin cậy nên có nhiều lớp bằng chứng.

| Bằng chứng | Câu hỏi nó trả lời | Giới hạn |
|---|---|---|
| **Source diff/PR** | Can thiệp có thực sự được áp dụng? | Không chứng minh hành vi sau thay đổi. |
| **CI execution records** | PR có đi qua các check bắt buộc không? | Check pass không bảo đảm không có defect. |
| **Analyzer findings** | Loại issue nào được phát hiện/sửa? | Phụ thuộc rule, scope và tool version. |
| **Test/coverage report** | Test nào chạy và phần code nào được thực thi? | Coverage không đo đầy đủ chất lượng assertion. |
| **Review records** | Developer/reviewer đã xử lý finding ra sao? | Có thể chịu ảnh hưởng chủ quan. |
| **Production incidents** | Kết quả vận hành có thay đổi không? | Chịu ảnh hưởng traffic, release và nhiều yếu tố khác. |
| **Developer feedback** | Quy trình có giảm friction hoặc tăng clarity không? | Cần kết hợp dữ liệu hành vi, không chỉ khảo sát. |
| **Decision records** | Metric, baseline và policy có thay đổi không? | Cần được cập nhật đầy đủ và có owner. |

Ví dụ, để đánh giá PR gate:

1. Xác minh gate đã chạy trên đúng commit và đủ report.
2. Kiểm tra finding blocking có được sửa trước merge hay chỉ suppress.
3. Theo dõi defect liên quan sau release.
4. So sánh với giai đoạn hoặc nhóm tương đồng.
5. Ghi nhận thay đổi khác về team, release volume và analyzer.

Nếu các lớp bằng chứng đồng thuận, mức tin cậy của kết luận tăng lên. Nếu chúng mâu thuẫn, hãy điều tra thay vì chọn metric có lợi nhất.

## 19. Ví dụ: đánh giá tác động của quality gate mới

Một nhóm bật quality gate yêu cầu không có finding nghiêm trọng mới và coverage mã mới đạt ngưỡng. Sau hai tháng, báo cáo cho thấy:

- Tỷ lệ PR có scan hoàn tất tăng từ 82% lên 98%.
- Finding nghiêm trọng mới trên 100 PR giảm từ 14 xuống 8.
- Coverage mã mới tăng từ 71% lên 79%.
- Defect production thuộc nhóm liên quan giảm từ 9 xuống 7.

### Điều có thể kết luận

- Việc thực thi scan trong PR đã tăng rõ trong giai đoạn quan sát.
- Các metric về finding và coverage thay đổi theo hướng mong đợi.
- Defect liên quan cũng giảm, nhưng số lượng còn nhỏ và có thể chịu ảnh hưởng của release volume.

### Điều cần kiểm tra thêm

- Analyzer/profile có giữ nguyên không?
- Exclusions và baseline có thay đổi không?
- PR mix và changed LOC có tương đương không?
- Finding giảm vì remediation hay suppression?
- Test mới có assertion cho behavior quan trọng không?
- Số release và traffic trong hai giai đoạn có giống nhau không?
- Có thay đổi review, staffing hoặc kiến trúc cùng thời điểm không?

### Kết luận phù hợp

“Sau khi triển khai quality gate, tỷ lệ scan hoàn tất tăng và các chỉ số finding mới, coverage mã mới cùng thay đổi theo hướng mong đợi. Kết quả phù hợp với cơ chế dự kiến của gate. Tuy nhiên, dữ liệu hiện tại chưa đủ để quy toàn bộ mức giảm defect production cho gate vì release volume, thành phần PR và các thay đổi đồng thời chưa được kiểm soát hoàn toàn. Nhóm sẽ tiếp tục theo dõi thêm các release và xác minh remediation bằng report cùng test evidence.”

Cách diễn đạt này cho biết điều đã quan sát, điều phù hợp với giả thuyết và điều chưa được chứng minh.

## 20. Tránh các bẫy diễn giải phổ biến

### Chỉ báo cáo metric thuận lợi

Nếu coverage tăng nhưng flaky test và escaped defects cũng tăng, báo cáo cần thể hiện cả hai. Không chọn một metric có lợi rồi bỏ qua các kết quả không thuận.

### Chọn metric sau khi xem dữ liệu

Nếu thử nhiều metric và chỉ báo cáo metric có thay đổi lớn, khả năng tìm thấy kết quả ngẫu nhiên tăng. Hãy xác định outcome chính và metric phụ trước khi đánh giá; nếu thay đổi câu hỏi, ghi lại.

### Nhầm statistical significance với practical significance

Một khác biệt có thể có ý nghĩa thống kê nhưng quá nhỏ để thay đổi quyết định. Ngược lại, một cải thiện thực tế quan trọng có thể chưa đủ dữ liệu để đạt ngưỡng kiểm định thống kê. Hãy xem cả độ lớn tác động, khoảng bất định, chi phí và rủi ro.

### Nhầm absence of evidence với evidence of absence

Không thấy finding không có nghĩa không có vấn đề nếu scan chưa hoàn tất, scope thiếu hoặc rule không được bật. Phải xác minh chất lượng dữ liệu trước khi diễn giải số 0.

### Quy toàn bộ thay đổi cho một sáng kiến

Các chương trình cải tiến thường diễn ra cùng lúc: training, refactor, test automation, thay đổi review và CI. Nếu nhiều can thiệp đồng thời, báo cáo cần nói rõ không thể tách riêng tác động của từng can thiệp nếu thiết kế đánh giá không hỗ trợ.

## 21. Thiết kế báo cáo đánh giá cải tiến

Một báo cáo ngắn nhưng minh bạch nên có các phần:

1. **Question:** câu hỏi cần trả lời và quyết định sẽ dùng kết quả.
2. **Intervention:** điều gì được thay đổi, ở đâu và khi nào.
3. **Mechanism:** vì sao thay đổi được kỳ vọng tạo ra outcome.
4. **Metrics:** outcome chính, leading indicators, metric đối trọng và định nghĩa.
5. **Baseline/comparison:** khoảng trước, nhóm so sánh và điều kiện chọn.
6. **Confounders:** yếu tố đồng thời có thể ảnh hưởng kết quả.
7. **Results:** số tuyệt đối, tỷ lệ, trend và độ bất định.
8. **Evidence:** PR, CI runs, reports, tests và incident data.
9. **Limitations:** dữ liệu thiếu, scope thay đổi, sample nhỏ hoặc giả định chưa kiểm tra.
10. **Decision/next step:** tiếp tục, điều chỉnh, mở rộng hoặc dừng; owner và thời hạn.

### Mẫu báo cáo

```markdown
# Improvement Evaluation — <initiative>

## Question and hypothesis
- Question:
- Intervention:
- Expected mechanism:
- Primary outcome:

## Scope and measurement
- Repositories/modules/teams:
- Baseline period:
- Evaluation period:
- Metric definitions and denominators:
- Analyzer/profile/baseline versions:

## Comparison and confounders
- Comparison group or time series:
- Differences before intervention:
- Concurrent changes:
- Known confounders:

## Results
- Leading indicators:
- Intermediate outcomes:
- Lagging outcomes:
- Absolute values and normalized rates:
- Uncertainty and sample size:

## Evidence and limitations
- PR/commit/CI reports:
- Test and production evidence:
- Measurement changes:
- Missing data or assumptions:

## Conclusion and action
- What is observed:
- What is supported:
- What is not yet established:
- Next action / owner / due date:
```

## 22. Quy trình đánh giá theo từng bước

1. Xác định quyết định cần hỗ trợ và câu hỏi cải tiến.
2. Viết giả thuyết về cơ chế tác động trước khi triển khai.
3. Chọn outcome chính, leading indicators và metric đối trọng.
4. Định nghĩa mẫu số, source scope, baseline và thời gian quan sát.
5. Liệt kê confounders và cách theo dõi.
6. Chọn thiết kế phù hợp: before-after, comparison group, phased rollout hoặc time series.
7. Ghi nhận tool/profile/configuration versions.
8. Thu thập dữ liệu nhất quán và kiểm tra completeness.
9. Phân tích kết quả theo nhóm và kiểm tra thay đổi thành phần.
10. Đối chiếu metric với source, tests, CI reports và production evidence.
11. Diễn giải kết luận theo đúng mức độ bằng chứng.
12. Ghi quyết định, giới hạn và hành động tiếp theo.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Thấy hai metric cùng thay đổi rồi kết luận nhân quả. | Gán tác động sai cho can thiệp. | Viết giả thuyết cơ chế và kiểm tra yếu tố thay thế. |
| Chỉ so sánh một snapshot trước/sau. | Bị ảnh hưởng bởi mùa vụ hoặc sự kiện bất thường. | Dùng nhiều điểm dữ liệu và nhóm so sánh khi phù hợp. |
| Dùng số tuyệt đối khi khối lượng thay đổi. | Nhầm tăng/giảm do quy mô hoạt động. | Chọn mẫu số và tỷ lệ có ý nghĩa. |
| Không ghi analyzer/profile/exclusions. | Measurement drift bị hiểu là cải thiện. | Lưu provenance và chú thích thay đổi cách đo. |
| Chỉ đo leading indicators. | Quy trình tuân thủ tăng nhưng outcome chưa chắc tốt hơn. | Theo dõi thêm intermediate và lagging indicators. |
| Chỉ đo defect production. | Tín hiệu quá trễ và chịu nhiều yếu tố bên ngoài. | Kết hợp leading indicators với outcome dài hạn. |
| Bỏ qua team/PR mix. | Thành phần dữ liệu thay đổi làm kết luận sai. | Phân tầng theo module, loại PR và mức rủi ro. |
| Chọn baseline là giai đoạn tệ nhất. | Regression to the mean bị nhầm thành tác động. | Dùng khoảng baseline đại diện và ghi sự kiện bất thường. |
| Đóng finding được coi là remediation. | Số liệu không phản ánh rủi ro thực đã giảm. | Xác minh commit, test và scan mới. |
| Chỉ công bố kết quả thuận lợi. | Người đọc không thấy giới hạn và kết quả trái chiều. | Báo cáo cả metric đối trọng và uncertainty. |
| Khẳng định quá mức khi sample nhỏ. | Quyết định dựa trên bằng chứng yếu. | Nêu rõ sample size, khoảng bất định và tiếp tục quan sát. |

## 24. Checklist phân biệt tương quan và nguyên nhân cải thiện

### Câu hỏi và giả thuyết

- [ ] Câu hỏi đánh giá và quyết định cần hỗ trợ đã rõ.
- [ ] Can thiệp được mô tả cụ thể về scope và thời điểm.
- [ ] Có giả thuyết về cơ chế tác động.
- [ ] Outcome chính và leading/lagging indicators được xác định trước.

### Đo lường và so sánh

- [ ] Metric có định nghĩa, mẫu số và source scope rõ.
- [ ] Baseline đại diện và khoảng thời gian được ghi.
- [ ] Có nhóm so sánh hoặc chuỗi thời gian khi phù hợp.
- [ ] PR mix, team mix, release volume và các confounders được xem xét.
- [ ] Analyzer/profile/baseline/exclusions không thay đổi âm thầm.
- [ ] Kết quả được phân tầng để tránh thay đổi thành phần nhóm.

### Bằng chứng và kết luận

- [ ] Metric được đối chiếu với PR, test, scan và production evidence.
- [ ] Remediation được xác minh; suppression/accepted risk được tách riêng.
- [ ] Report thiếu, scan error và zero findings được phân biệt.
- [ ] Kết luận tách rõ quan sát, diễn giải và điều chưa được chứng minh.
- [ ] Giới hạn, uncertainty và sample size được công bố.
- [ ] Next actions có owner, thời hạn và tiêu chí đánh giá lại.

Tương quan giúp phát hiện tín hiệu đáng điều tra; nó chưa tự giải thích nguyên nhân. Để đánh giá một cải tiến trong continuous inspection, hãy bắt đầu bằng giả thuyết có cơ chế rõ, định nghĩa metric và baseline trước khi triển khai, theo dõi yếu tố gây nhiễu, rồi đối chiếu kết quả với bằng chứng kỹ thuật và vận hành. Khi kết luận nêu đúng điều đã quan sát, điều được hỗ trợ và điều vẫn chưa chắc chắn, nhóm có thể ra quyết định cải tiến đáng tin cậy hơn mà không biến dashboard thành câu chuyện nhân quả thiếu căn cứ.
