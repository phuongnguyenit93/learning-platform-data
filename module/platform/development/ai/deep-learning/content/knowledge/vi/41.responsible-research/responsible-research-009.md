# Tránh thổi phồng năng lực từ benchmark hoặc ví dụ được lựa chọn

Một mô hình có thể đạt điểm rất cao trên benchmark nhưng hoạt động kém khi gặp dữ liệu mới. Một vài ví dụ trình diễn cũng có thể khiến hệ thống trông ấn tượng hơn năng lực thực tế nếu chỉ chọn những đầu vào thuận lợi, bỏ qua lỗi hoặc dùng nhiều lần thử rồi chỉ công bố kết quả tốt nhất. Đây là rủi ro quan trọng trong nghiên cứu học sâu: **kết quả được báo cáo có thể đúng với phép đo đã thực hiện nhưng vẫn tạo ấn tượng sai về phạm vi năng lực của mô hình**.

Benchmark và ví dụ minh họa đều hữu ích. Vấn đề xuất hiện khi người nghiên cứu diễn giải chúng vượt quá điều mà dữ liệu chứng minh. Một điểm số trên một tập test không đại diện cho mọi miền dữ liệu; một lần chạy tốt không mô tả biến thiên giữa seeds; một ví dụ thành công không cho biết tỷ lệ thành công trên toàn bộ workload. Việc dùng test set để chọn prompt, threshold, checkpoint hoặc cấu hình cũng làm mất tính độc lập của phép đánh giá.

Bài học này trình bày cách thiết kế benchmark có giá trị, tránh data leakage và benchmark contamination, kiểm soát cherry-picking và selective reporting, so sánh công bằng, báo uncertainty, chọn ví dụ minh họa có quy tắc và diễn đạt tuyên bố đúng với bằng chứng. Bạn sẽ xây dựng protocol đánh giá có thể tái lập, phân biệt kết quả khám phá với kết quả xác nhận, và dùng các ví dụ Python để tổng hợp nhiều runs cùng so sánh paired trên cùng samples.

Bài học thuộc chương **Trách nhiệm nghiên cứu** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Chỉ tuyên bố điều mà protocol, dữ liệu và uncertainty thực sự hỗ trợ. Công bố cách chọn benchmark, samples, prompts, seeds, baselines và metrics; đưa cả failure cases và giới hạn vào báo cáo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao benchmark score không đồng nghĩa với năng lực tổng quát.
2. Phân biệt construct validity, internal validity và external validity.
3. Nhận diện benchmark contamination, data leakage và test-set overfitting.
4. Thiết kế split và benchmark độc lập với quá trình lựa chọn mô hình.
5. So sánh models bằng protocol, budgets và baselines công bằng.
6. Phát hiện cherry-picking, selective reporting và winner's curse.
7. Kiểm soát nhiều lần thử, nhiều metrics, seeds và comparisons.
8. Báo confidence intervals và practical significance.
9. Chọn ví dụ minh họa bằng sampling protocol có thể giải thích.
10. Báo cáo failure cases và subgroup/domain performance.
11. Đánh giá rủi ro từ prompt selection và evaluator bias.
12. Phân biệt exploratory findings với confirmatory results.
13. Viết claims có phạm vi, điều kiện và mức độ chắc chắn phù hợp.
14. Tạo audit trail để người khác tái lập phép đo.
15. Xây dựng báo cáo benchmark minh bạch và có trách nhiệm.

## 2. Benchmark đo điều gì?

Benchmark là một phép đo được thiết kế để ước lượng một khía cạnh năng lực trong điều kiện xác định. Nó bao gồm dataset, task definition, input/output format, metric, protocol, baselines và cách tổng hợp kết quả.

### 2.1. Benchmark score là kết quả có điều kiện

Một score chỉ có ý nghĩa khi biết:
- Mô hình và checkpoint nào được đánh giá;
- Dataset/version/split nào được sử dụng;
- Preprocessing và input constraints;
- Prompt, decoding hoặc threshold;
- Metric và implementation;
- Hardware/runtime nếu đo hiệu năng;
- Số lần chạy và cách tổng hợp.

Thiếu các thông tin này khiến score khó diễn giải hoặc tái lập.

### 2.2. Benchmark là proxy

Một benchmark đo một phần của construct rộng hơn. Ví dụ, accuracy trên bộ ảnh phân loại không đo đầy đủ robustness ngoài môi trường; điểm trên bộ câu hỏi ngôn ngữ không chứng minh khả năng lập luận trong mọi lĩnh vực; WER thấp không tự chứng minh lời nói được hiểu đúng trong mọi điều kiện.

### 2.3. Phạm vi suy luận

Kết luận phải gắn với population, domain, task và điều kiện mà benchmark đại diện. Nếu test chỉ gồm ảnh studio, không nên tuyên bố mô hình đáng tin cậy trên camera ngoài trời nếu chưa đánh giá điều kiện đó.

### 2.4. Score không phải bản chất cố định của model

Một model có thể đạt score khác khi đổi prompt, decoding, batch, precision, preprocessing hoặc evaluator. Ghi rõ cấu hình là một phần của kết quả, không phải chi tiết phụ.

## 3. Ba loại validity cần xem xét

### 3.1. Construct validity

Phép đo có thực sự đại diện cho khái niệm/năng lực mà nghiên cứu tuyên bố hay không? Nếu tuyên bố “hiểu ngữ cảnh” nhưng metric chỉ đo exact match trên câu hỏi dễ, construct validity có thể yếu.

### 3.2. Internal validity

Chênh lệch quan sát có thực sự đến từ thay đổi đang nghiên cứu hay bị nhiễu bởi data split, compute budget, tuning, preprocessing hoặc phần cứng khác nhau?

### 3.3. External validity

Kết quả có chuyển sang domain, population, thời gian, thiết bị hoặc deployment workflow khác hay không? External validity cần dữ liệu/replication ngoài benchmark ban đầu.

### 3.4. Reporting validity

Báo cáo có trình bày đủ điều kiện, metrics, exclusions, uncertainty và failures để người đọc hiểu đúng bằng chứng hay không? Một thí nghiệm tốt vẫn có thể bị truyền đạt sai nếu chỉ chọn phần thuận lợi.

## 4. Benchmark design trước khi chạy

### 4.1. Viết research question

Nêu rõ câu hỏi: model nào tốt hơn trên task nào, cho population nào, trong giới hạn compute/latency nào? Câu hỏi cụ thể giúp chọn metric và benchmark phù hợp.

### 4.2. Định nghĩa unit of evaluation

Unit có thể là image, utterance, document, user, session, time series, graph hoặc request. Nhiều rows thuộc cùng entity không phải lúc nào cũng là observations độc lập.

### 4.3. Định nghĩa success criteria

Chọn primary metric, minimum acceptable quality và các operational constraints trước khi xem test results. Có thể có secondary metrics, nhưng phân biệt rõ metric xác nhận và metric khám phá.

### 4.4. Xác định protocol

Ghi split, preprocessing, prompt, decoding, threshold, training budget, tuning budget, seeds, evaluator và rule xử lý invalid outputs. Những lựa chọn này phải được khóa trước khi chạy test xác nhận.

### 4.5. Tạo protocol document

Lưu protocol version, ngày khóa, người phê duyệt và thay đổi sau đó. Nếu protocol thay đổi sau khi xem test results, đánh dấu kết quả mới là exploratory hoặc dùng test set độc lập khác.

## 5. Benchmark contamination và data leakage

### 5.1. Benchmark contamination

Contamination xảy ra khi thông tin từ benchmark evaluation xuất hiện trong dữ liệu pretraining, fine-tuning, retrieval corpus, prompt examples hoặc quá trình phát triển mô hình. Model có thể ghi nhớ câu hỏi/đáp án hoặc mẫu gần giống thay vì thể hiện năng lực tổng quát được kỳ vọng.

### 5.2. Train-test leakage

Leakage xảy ra khi thông tin từ test set ảnh hưởng trực tiếp/gián tiếp đến training hoặc model selection. Ví dụ: duplicate samples qua splits, normalization fit trên toàn bộ data, feature selection dùng test labels hoặc threshold tuning trên test.

### 5.3. Near-duplicate leakage

Dedup exact match chưa đủ. Các bản resize/crop, paraphrase, audio re-encode, cùng subject hoặc các windows chồng lấn có thể khiến cùng nội dung xuất hiện ở train và test.

### 5.4. Temporal leakage

Với time series, random split có thể đưa dữ liệu tương lai vào training khi deployment thực tế chỉ được phép dùng quá khứ. Split phải phản ánh thời điểm dự đoán và horizon.

### 5.5. Entity leakage

Nếu nhiều records của cùng user, patient, device, video hoặc graph source xuất hiện ở nhiều splits, model có thể học identity/source-specific patterns. Dùng group split khi deployment cần generalize sang entities mới.

### 5.6. Leakage từ pipeline

Fit scaler, imputer, vocabulary, feature selector hoặc calibration model trên train only; sau đó áp dụng cho validation/test. Không dùng test set để quyết định preprocessing parameters.

## 6. Phát hiện và giảm benchmark contamination

### 6.1. Kiểm tra nguồn dữ liệu

Ghi nguồn, license, ngày thu thập, public availability và lịch sử sử dụng dataset. Với pretrained models, thu thập thông tin dataset card/model card nếu có, nhưng không giả định mô tả công khai đầy đủ mọi pretraining source.

### 6.2. Exact và fuzzy deduplication

Tìm duplicate bằng hashes, normalized text, perceptual hashes hoặc embedding similarity. Ngưỡng fuzzy match cần được kiểm tra thủ công trên false positives/negatives.

### 6.3. Holdout mới

Tạo một evaluation set mới, được giữ kín trong quá trình development, hoặc thu thập từ thời điểm/domain sau. Hidden set giảm một số rủi ro nhưng không tự bảo đảm không contamination.

### 6.4. Canary/secret tests

Có thể dùng samples/strings được kiểm soát để phát hiện leakage trong pipeline nội bộ, nhưng không nên xem canary pass là chứng minh model không ghi nhớ benchmark công khai.

### 6.5. Hạn chế diễn giải

Nếu không biết đầy đủ pretraining data, nói rõ contamination không thể loại trừ hoàn toàn. Dùng test mới và out-of-domain replication để bổ sung bằng chứng.

## 7. Test-set overfitting và leaderboard chasing

### 7.1. Lặp lại lựa chọn trên test

Mỗi lần dùng test score để chọn architecture, prompt, hyperparameter hoặc threshold, thông tin test dần đi vào quá trình development. Dù không cập nhật weights trực tiếp, model selection vẫn có thể overfit test set.

### 7.2. Leaderboard feedback loop

Khi nhiều nhóm submit liên tục và điều chỉnh theo leaderboard, public test set trở thành một phần của training/development signal. Điểm leaderboard cao hơn không nhất thiết phản ánh generalization tốt hơn.

### 7.3. Giữ test set độc lập

Dùng validation để lựa chọn; chỉ mở test khi đã chốt protocol. Nếu test bị sử dụng lặp lại, tạo một test set mới hoặc đánh giá ngoài domain.

### 7.4. Public/private split

Public leaderboard có thể hỗ trợ iteration, private holdout giúp giảm overfitting. Cần giới hạn submissions, không công bố feedback quá chi tiết và theo dõi việc tái sử dụng test examples.

### 7.5. Benchmark refresh

Benchmark có thể bị bão hòa hoặc lỗi thời. Refresh bằng dữ liệu mới, task variants và hidden test được quản lý tốt; giữ phiên bản cũ để so sánh lịch sử.

## 8. Cherry-picking trong định lượng

Cherry-picking là lựa chọn kết quả, metrics, runs hoặc subsets thuận lợi để trình bày, trong khi không nêu rõ các lựa chọn khác.

### 8.1. Chỉ báo metric tốt nhất

Một model có thể tăng accuracy nhưng giảm recall class hiếm hoặc calibration. Chỉ công bố metric cải thiện tạo bức tranh không đầy đủ.

### 8.2. Chỉ báo seed tốt nhất

Nếu chạy nhiều seeds nhưng chỉ công bố seed cao nhất, kết quả có thể phản ánh may rủi. Báo số seeds, mean/median, dispersion và best/worst nếu có ý nghĩa.

### 8.3. Chỉ chọn checkpoint tốt nhất sau khi xem test

Chọn checkpoint theo test score là leakage/model selection. Chọn bằng validation theo quy tắc đã định; test dùng một lần để ước lượng kết quả cuối.

### 8.4. Chỉ báo subgroup thuận lợi

Không được chỉ báo các nhóm có kết quả tốt và bỏ nhóm khó. Định nghĩa nhóm trước, công bố group counts và chỉ rõ nhóm không đủ dữ liệu để kết luận.

### 8.5. Chỉ chọn khoảng thời gian thuận lợi

Với time series hoặc deployment monitoring, chọn giai đoạn ít drift hoặc ít lỗi có thể che performance degradation. Báo toàn bộ evaluation window hoặc giải thích tiêu chí loại trừ trước.

## 9. Selective reporting và publication bias

### 9.1. Unreported experiments

Nếu thử 50 configurations và chỉ công bố 3 cấu hình thành công, người đọc không biết xác suất thành công hay tổng compute đã tiêu tốn.

### 9.2. Publication bias

Kết quả dương tính/đột phá dễ được công bố hơn kết quả không khác biệt. Điều này làm literature có vẻ nhất quán và hiệu quả hơn thực tế.

### 9.3. Báo cả kết quả âm tính có giá trị

Không nhất thiết đưa mọi log thô vào main text, nhưng cần tóm tắt số trials, failed runs, exclusions, resource use và lý do dừng. Artifact/supplement có thể lưu chi tiết.

### 9.4. Exclusion rules

Định nghĩa trước các lý do loại sample/run: corrupt input, runtime failure, invalid label, timeout hoặc hardware fault. Báo số lượng và phân bố exclusions theo group/domain.

### 9.5. Distinguish failure types

Phân biệt model failure, data failure, annotation ambiguity, infrastructure failure và protocol violation. Không gộp tất cả thành “outlier” rồi xóa khỏi báo cáo.

## 10. Multiple comparisons và winner's curse

### 10.1. Nhiều cơ hội tìm được kết quả tốt

Khi thử nhiều models, prompts, thresholds, metrics hoặc subsets, một số kết quả cao có thể xuất hiện ngẫu nhiên dù không có cải thiện thật.

### 10.2. Winner's curse

Candidate được chọn vì có score cao nhất thường có estimate lạc quan hơn performance thực. Khi đo lại trên dữ liệu độc lập, score có thể giảm.

### 10.3. Predefine primary endpoint

Chọn một hoặc một số ít primary metrics trước. Các phân tích còn lại được đánh dấu secondary/exploratory và diễn giải thận trọng.

### 10.4. Statistical correction

Tùy câu hỏi, dùng Holm, Bonferroni hoặc false discovery rate. Correction không thay thế thiết kế tốt; cần nêu family of hypotheses và phương pháp.

### 10.5. Independent confirmation

Một cải thiện được phát hiện trên validation nên được xác nhận trên test độc lập hoặc replication. Nếu không thể, nêu kết quả là exploratory.

## 11. Seeds, variance và độ ổn định kết quả

### 11.1. Vì sao seeds quan trọng?

Initialization, data order, augmentation, dropout và nondeterministic kernels có thể làm training results thay đổi. Một run duy nhất không đo được training variability.

### 11.2. Số seeds

Chọn số seeds dựa trên ngân sách, variance pilot và mức chênh lệch cần phát hiện. Nếu chỉ có một seed, ghi rõ và tránh tuyên bố ổn định.

### 11.3. Tổng hợp kết quả

Báo mean và standard deviation hoặc median/IQR; confidence interval phù hợp nếu mục tiêu là suy luận. Không chỉ đưa best run.

### 11.4. Training seed và evaluation seed

Tách randomness trong model training với randomness trong evaluator/decoding/sampling. Với generative models, có thể cần nhiều generation seeds trên mỗi model seed.

### 11.5. Determinism

Deterministic mode có thể giúp tái lập nhưng giảm hiệu năng hoặc không có kernel deterministic cho mọi operation. Ghi setting và giới hạn thay vì tuyên bố “fully deterministic” khi chưa kiểm tra.

## 12. So sánh baseline công bằng

### 12.1. Baseline phù hợp

So model mới với baseline mạnh, liên quan và được triển khai đúng. Baseline yếu hoặc lỗi thời có thể tạo ấn tượng cải thiện giả.

### 12.2. Cùng dữ liệu và splits

Các candidates nên dùng cùng train/validation/test splits, preprocessing và label mapping nếu mục tiêu là so sánh trực tiếp.

### 12.3. Tuning budget

Một model được tune 100 trials và baseline chỉ chạy default config không phải so sánh công bằng. Công bố search space, trial count, compute budget và early stopping rules.

### 12.4. Pretraining và external data

Ghi pretrained weights, external datasets, synthetic data, retrieval corpus và data augmentation. Nếu một model có thêm dữ liệu, không quy toàn bộ lợi thế cho architecture.

### 12.5. Compute budget

Báo GPU-hours/accelerator, wall-clock, hardware, precision và batch size. Có thể báo cả equal-compute và best-achievable settings nếu câu hỏi nghiên cứu cần cả hai.

### 12.6. Runtime parity

Khi so inference speed, dùng cùng hardware, runtime policy, batch/concurrency, warm-up và input distribution. Nếu khác runtime, kết luận là so sánh hệ thống end-to-end, không phải kiến trúc thuần túy.

## 13. Metric selection và metric gaming

### 13.1. Chọn metric theo task

Accuracy, F1, AUROC, mAP, WER, MAE, calibration và ranking metrics đo các khía cạnh khác nhau. Nêu vì sao primary metric phù hợp với task/harm model.

### 13.2. Threshold dependence

F1/accuracy có thể phụ thuộc threshold. Chọn threshold trên validation; không tối ưu threshold trên test rồi báo test score như estimate độc lập.

### 13.3. Class imbalance

Accuracy có thể cao khi model luôn dự đoán majority class. Báo confusion matrix, macro metrics và per-class performance khi class imbalance có ý nghĩa.

### 13.4. Metric implementation

Ghi library/version, averaging method, ignore index, tokenization, interpolation và matching rules. Một thay đổi nhỏ trong implementation có thể đổi score.

### 13.5. Metric gaming

Khi một metric trở thành mục tiêu tối ưu duy nhất, hệ thống có thể cải thiện metric mà không cải thiện mục tiêu thực tế. Dùng một metric chính nhưng kèm guardrail metrics và qualitative review.

## 14. Chọn và trình bày ví dụ minh họa

Ví dụ minh họa giúp người đọc hiểu hành vi model, nhưng không thể đại diện cho tần suất thành công nếu cách chọn không có quy tắc.

### 14.1. Phân biệt demonstration với evidence

Một ví dụ thành công chứng minh model xử lý được trường hợp đó trong điều kiện đã nêu. Nó không cho biết xác suất thành công trên population.

### 14.2. Chọn ví dụ theo protocol

Các lựa chọn hợp lý gồm:
- Random sample từ test set;
- Stratified sample theo class/domain/difficulty;
- Sample theo quantiles của confidence hoặc error;
- Bộ case được định nghĩa trước cho edge cases;
- Failure cases cùng success cases.

Ghi seed, sampling rule và số lượng candidate trước khi chọn ví dụ.

### 14.3. Không chọn chỉ ví dụ đẹp

Nếu trình bày một success case, hãy đặt nó trong ngữ cảnh tổng thể: tổng số samples, tỷ lệ thành công, failure modes và tiêu chí chọn case.

### 14.4. Best-case và typical-case

Best-case hữu ích để minh họa giới hạn có thể đạt; typical-case cho thấy behavior thường gặp. Không gọi best-case là typical-case.

### 14.5. Failure cases

Đưa vào các lỗi điển hình, lỗi nghiêm trọng, trường hợp model không chắc chắn và trường hợp abstain. Phân loại nguyên nhân khi có thể: input quality, domain shift, ambiguity, model limitation hoặc postprocessing.

### 14.6. Không sửa đầu vào/đầu ra để tạo demo

Không âm thầm chỉnh prompt, crop, transcription, output formatting hoặc context sau khi thấy kết quả để biến failure thành success. Nếu có hậu xử lý thủ công, công bố rõ.

## 15. Prompt selection và generative evaluation

### 15.1. Prompt sensitivity

Một model có thể cho kết quả rất khác khi thay wording, examples, system instructions hoặc output format. Đừng chỉ báo prompt tốt nhất tìm được mà không ghi search process.

### 15.2. Prompt development split

Phát triển prompts trên validation set; khóa prompt trước khi chạy test xác nhận. Nếu chọn prompt sau khi xem test, cần test set mới để xác nhận.

### 15.3. Few-shot example selection

Ghi nguồn, số lượng, selection rule và thứ tự demonstrations. Không chọn few-shot examples từ test set hoặc từ các samples gần trùng test.

### 15.4. Decoding settings

Temperature, top-p, beam width, max tokens, stop sequences và random seeds ảnh hưởng output. Báo cấu hình và số generations mỗi prompt.

### 15.5. LLM-as-judge

Evaluator dạng model có thể thiên vị câu trả lời dài, văn phong tự tin, thứ tự trình bày hoặc model family quen thuộc. Cần rubric, blind/randomized order, calibration với human judgments và kiểm tra inter-rater agreement.

### 15.6. Human evaluation

Dùng rubric định nghĩa trước, người chấm không biết candidate identity khi phù hợp, randomize presentation order và báo số evaluators. Báo cả disagreement thay vì chỉ consensus score.

## 16. Báo cáo theo nhóm, domain và difficulty

### 16.1. Aggregate score

Aggregate metric hữu ích nhưng có thể bị nhóm lớn chi phối. Báo group/domain breakdown có ý nghĩa.

### 16.2. Difficulty strata

Có thể chia easy/medium/hard dựa trên tiêu chí độc lập với kết quả model. Nếu định nghĩa difficulty bằng chính model score, phân tích có thể vòng tròn.

### 16.3. Worst-group và tail performance

Báo worst-group metrics, lower quantiles hoặc failure rates nếu phù hợp. Nêu support và uncertainty; worst-group estimate dễ nhiễu khi nhóm nhỏ.

### 16.4. Out-of-domain evaluation

Đánh giá trên source/site/time period khác giúp kiểm tra external validity. Không gộp in-domain và OOD thành một score mà không phân biệt.

### 16.5. Subgroup suppression

Nếu cần bảo vệ privacy, suppress hoặc aggregate các cells nhỏ trong public report nhưng ghi rõ suppression policy. Internal audit vẫn cần phương thức xem xét nhóm rủi ro một cách an toàn.

## 17. Báo uncertainty và ý nghĩa thực tiễn

### 17.1. Confidence intervals

Báo CI cho primary metrics và chênh lệch giữa models. Chọn bootstrap unit phù hợp; với clustered data, resample entity/site thay vì row.

### 17.2. Paired comparison

Khi hai models chạy trên cùng test samples, dùng paired differences để loại bớt variance do sample composition. Báo distribution của per-sample differences.

### 17.3. Statistical significance không phải practical significance

Một chênh lệch rất nhỏ có thể có p-value thấp trên dataset lớn nhưng không đáng kể trong deployment. Nêu minimum practically important difference nếu có thể.

### 17.4. Effect size

Báo chênh lệch tuyệt đối, relative change khi phù hợp, và confidence interval. Không chỉ ghi “improved by 5%” nếu không rõ là 5 percentage points hay 5% tương đối.

### 17.5. Không diễn giải CI như xác suất cho tham số cố định

Giải thích phương pháp CI được dùng và giả định. Bootstrap CI phản ánh uncertainty theo sampling protocol đã chọn, không bao phủ mọi nguồn uncertainty như benchmark contamination hoặc domain shift.

## 18. Reproducibility và audit trail

### 18.1. Lưu đầy đủ cấu hình

Lưu code commit, model/checkpoint hash, dataset version, split IDs, preprocessing, prompts, seeds, runtime, hardware và metrics implementation.

### 18.2. Lưu mọi trial metadata

Ghi cả successful, failed, early-stopped và excluded trials; lý do dừng; compute consumed; validation history và selected checkpoint.

### 18.3. Artifact và logs

Lưu predictions, sample IDs, outputs, scores, error categories và evaluation logs trong vùng kiểm soát truy cập phù hợp. Không lưu dữ liệu nhạy cảm dư thừa.

### 18.4. Re-run protocol

Một người khác cần có thể chạy lại evaluation từ artifact/config và thu kết quả trong tolerance được định nghĩa. Tái lập không nhất thiết đòi bitwise identity nếu runtime nondeterminism được công bố.

### 18.5. Versioned benchmark

Benchmark cần version, changelog, split policy và metric code hash. Khi sửa lỗi dataset/metric, báo score version cũ và mới thay vì âm thầm thay.

## 19. Preregistration và exploratory analysis

### 19.1. Preregister hypotheses

Trước khi mở test, ghi primary hypothesis, metrics, groups, sample exclusions, model candidates và analysis plan. Điều này giảm flexibility sau khi thấy kết quả.

### 19.2. Exploratory results

Khám phá subsets, prompts hoặc metrics mới là một phần hợp lệ của nghiên cứu. Nhưng đánh dấu exploratory và xác nhận trên data độc lập trước khi tuyên bố chắc chắn.

### 19.3. Deviations

Nếu thay protocol vì lỗi hoặc insight mới, ghi ngày, lý do, ảnh hưởng và phần kết quả đã xem trước khi thay đổi.

### 19.4. Negative results

Báo khi giả thuyết không được hỗ trợ hoặc chênh lệch không rõ ràng. Không biến “không tìm thấy khác biệt” thành “hai model tương đương” nếu chưa có equivalence/non-inferiority design.

## 20. Diễn đạt claims đúng với bằng chứng

### 20.1. Claim có phạm vi

Nói “đạt macro-F1 X trên split Y của benchmark Z, với protocol P” thay vì “giải quyết tốt bài toán trong thực tế”.

### 20.2. Claim so sánh

Nói rõ baseline, chênh lệch, uncertainty và điều kiện. Nếu tuning budgets khác nhau, đưa thông tin đó vào claim.

### 20.3. Claim tổng quát hóa

Chỉ tuyên bố generalization sang domain mới khi có evaluation phù hợp trên domain đó. Một benchmark duy nhất không chứng minh broad generalization.

### 20.4. Claim về reliability

Reliability cần evidence qua repeated runs, calibration, robustness, failure rates và monitoring. Một high average score không đủ.

### 20.5. Tránh từ tuyệt đối

Tránh “luôn luôn”, “không lỗi”, “state-of-the-art trên mọi tác vụ”, “hoàn toàn công bằng” nếu không có bằng chứng tương ứng. Dùng mô tả định lượng và điều kiện cụ thể.

## 21. Các ví dụ về báo cáo gây hiểu lầm và cách sửa

| Cách trình bày gây hiểu lầm | Vì sao có vấn đề | Cách trình bày tốt hơn |
|---|---|---|
| “Model đạt 99% accuracy” | Không có benchmark/split/class support | Ghi dataset version, test split, CI, confusion matrix |
| “Model A tốt hơn B” | Không rõ metric, tuning và uncertainty | Báo paired difference, CI, budgets và protocol |
| “Model xử lý được câu hỏi phức tạp” kèm một demo | Một ví dụ không đại diện tần suất | Báo success rate trên bộ test và chọn demo có quy tắc |
| “Best result qua 20 seeds” | Che variance và winner's curse | Báo mean/std, n seeds và best như supplementary |
| “Không có bias” | Một aggregate score không đo mọi nhóm/harm | Báo group metrics, support, CI và giới hạn |
| “Tốc độ nhanh hơn 2 lần” | Có thể dùng hardware/runtime khác | Ghi device, batch, precision, latency boundary và warm-up |
| “Generalizes to real-world data” | Chỉ có in-domain random split | Đánh giá temporal/site/external holdout |
| “Human preference cao hơn” | Evaluator có thể không blind hoặc rubric mơ hồ | Mô tả sampling, rubric, blinding, order và agreement |

## 22. Python — tổng hợp nhiều training seeds

Ví dụ dùng pandas để tổng hợp kết quả theo model. Mỗi row là một independent training run; không thay thế phân tích paired nếu các seeds/splits được ghép cặp.

~~~python
import pandas as pd

def summarize_seed_results(
    results,
    model_col="model",
    metric_col="macro_f1",
):
    summary = (
        results.groupby(model_col)[metric_col]
        .agg(["count", "mean", "std", "median", "min", "max"])
        .reset_index()
    )
    summary = summary.rename(columns={
        "count": "n_runs",
        "mean": "mean_score",
        "std": "std_score",
        "median": "median_score",
        "min": "min_score",
        "max": "max_score",
    })
    return summary
~~~

Bảng phải hiển thị n_runs. Với một run, standard deviation không xác định; không thay bằng zero. Nếu mỗi model có tuning/search budget khác nhau, báo budget đó cùng bảng.

## 23. Python — paired bootstrap cho chênh lệch giữa hai models

Giả sử y_true, pred_a, pred_b là arrays theo cùng thứ tự sample IDs. Ví dụ dưới đây bootstrap accuracy difference (A trừ B) trên independent rows.

~~~python
import numpy as np

def paired_bootstrap_accuracy_difference(
    y_true,
    pred_a,
    pred_b,
    n_bootstrap=5000,
    random_state=17,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("All arrays must have equal length")
    if len(y_true) == 0:
        raise ValueError("Evaluation set must not be empty")

    correct_a = (pred_a == y_true).astype(float)
    correct_b = (pred_b == y_true).astype(float)
    observed = float(np.mean(correct_a - correct_b))

    rng = np.random.default_rng(random_state)
    n = len(y_true)
    estimates = np.empty(n_bootstrap, dtype=float)

    for index in range(n_bootstrap):
        sampled = rng.integers(0, n, size=n)
        estimates[index] = np.mean(
            correct_a[sampled] - correct_b[sampled]
        )

    low, high = np.quantile(estimates, [0.025, 0.975])
    return {
        "accuracy_a": float(correct_a.mean()),
        "accuracy_b": float(correct_b.mean()),
        "difference_a_minus_b": observed,
        "ci_95": (float(low), float(high)),
        "n_samples": n,
        "n_bootstrap": n_bootstrap,
    }
~~~

Nếu nhiều rows thuộc cùng entity/site/session, thay row bootstrap bằng cluster bootstrap. Nếu test set được thiết kế theo strata/weights, bootstrap cần phản ánh sampling design đó. Đây là CI cho paired accuracy difference, không tự điều chỉnh multiple comparisons.

## 24. Python — kiểm tra sample selection và coverage

Ví dụ sau tạo bảng tỷ lệ thành công theo strata và kiểm tra xem demo IDs có thuộc evaluation set. Trong báo cáo thực tế, lưu selection rule và seed cùng danh sách IDs.

~~~python
import pandas as pd

def success_rate_by_stratum(
    frame,
    stratum_col,
    success_col="success",
):
    return (
        frame.groupby(stratum_col, dropna=False)[success_col]
        .agg(["count", "mean", "sum"])
        .rename(columns={
            "count": "n",
            "mean": "success_rate",
            "sum": "successes",
        })
        .reset_index()
    )


def validate_demo_ids(evaluation_ids, demo_ids):
    evaluation_ids = set(evaluation_ids)
    demo_ids = list(demo_ids)

    unknown = [
        sample_id for sample_id in demo_ids
        if sample_id not in evaluation_ids
    ]

    duplicates = (
        pd.Series(demo_ids)
        .value_counts()
        .loc[lambda counts: counts > 1]
        .to_dict()
    )

    return {
        "demo_count": len(demo_ids),
        "unknown_ids": unknown,
        "duplicate_ids": duplicates,
        "all_ids_from_evaluation": len(unknown) == 0,
    }
~~~

Kiểm tra membership không chứng minh ví dụ được chọn ngẫu nhiên. Cần ghi sampling mechanism: random, stratified, predefined edge-case hoặc best/worst case. Nếu là best-case, phải ghi nhãn rõ ràng.

## 25. Python — paired metrics và failure coverage

Một báo cáo có trách nhiệm nên cho biết cả success và failure. Hàm dưới đây tóm tắt outcome labels và category counts; category phải được định nghĩa trước hoặc được gán theo rubric có thể audit.

~~~python
def failure_summary(
    frame,
    outcome_col="outcome",
    category_col="failure_category",
):
    total = len(frame)
    outcome_counts = (
        frame[outcome_col]
        .value_counts(dropna=False)
        .rename_axis("outcome")
        .reset_index(name="count")
    )
    outcome_counts["share"] = (
        outcome_counts["count"] / max(total, 1)
    )

    failures = frame[frame[outcome_col] == "failure"]
    category_counts = (
        failures[category_col]
        .value_counts(dropna=False)
        .rename_axis("failure_category")
        .reset_index(name="count")
    )
    if len(failures):
        category_counts["share_of_failures"] = (
            category_counts["count"] / len(failures)
        )

    return {
        "total_samples": total,
        "outcomes": outcome_counts,
        "failure_categories": category_counts,
    }
~~~

Không gán category sau khi nhìn kết quả theo cách có lợi cho một model. Có thể dùng multi-label failure tags nếu một sample có nhiều nguyên nhân; khi đó tỷ lệ category có thể cộng vượt 100%, cần ghi rõ.

## 26. Ví dụ minh họa: từ demo đến bằng chứng

Giả sử một text classifier được đánh giá trên 5.000 samples. Model trả lời đúng 4.400 samples, tương ứng accuracy 88%. Nhóm nghiên cứu chọn 3 ví dụ đúng nhất để trình bày trong slide.

Ba ví dụ có thể minh họa khả năng của model, nhưng không đủ để chứng minh accuracy 88% hoặc behavior điển hình. Cách báo cáo phù hợp hơn:

1. Công bố accuracy 88% trên 5.000 samples cùng split/version và CI;
2. Báo confusion matrix, per-class recall và các subgroup/domain metrics;
3. Nêu selection rule của 3 demo, chẳng hạn random sample trong nhóm dự đoán đúng;
4. Bổ sung ví dụ lỗi được chọn theo failure taxonomy;
5. Cung cấp tổng số failures và các failure categories;
6. Giữ nguyên input/output, không chỉnh sửa thủ công mà không công bố.

Nếu 3 demo được chọn là “best-case”, vẫn có thể trình bày, nhưng caption cần ghi rõ đó là best-case examples và không đại diện cho phân phối.

## 27. Checklist trước khi công bố benchmark

**Thiết kế**

- [ ] Research question, population, task và intended use được định nghĩa.
- [ ] Primary metrics và quality thresholds được chọn trước.
- [ ] Unit of evaluation và split policy phù hợp deployment.
- [ ] Validation dùng cho model selection; test độc lập được giữ kín.
- [ ] Baselines và tuning/compute budgets được xác định công bằng.

**Data integrity**

- [ ] Kiểm tra exact/near duplicates và leakage.
- [ ] Kiểm tra entity/site/temporal leakage.
- [ ] Ghi nguồn, version, preprocessing và exclusions.
- [ ] Xem xét benchmark contamination và giới hạn pretraining knowledge.
- [ ] Test set không được dùng lặp lại để chọn prompt/checkpoint/threshold.

**Phân tích**

- [ ] Báo số seeds, trials và failed/early-stopped runs.
- [ ] Báo mean/median, dispersion và confidence intervals.
- [ ] Kiểm soát multiple comparisons hoặc đánh dấu exploratory.
- [ ] Có subgroup/domain/difficulty breakdown phù hợp.
- [ ] Có failure analysis và sensitivity checks.

**Ví dụ và truyền thông**

- [ ] Ghi rule/seed khi chọn qualitative examples.
- [ ] Không chỉ trình bày success cases mà bỏ failure cases.
- [ ] Phân biệt best-case, typical-case và random examples.
- [ ] Không chỉnh prompt/input/output âm thầm.
- [ ] Claims nêu rõ benchmark, split, conditions và giới hạn.
- [ ] Không suy rộng quá phạm vi dữ liệu đã đánh giá.

**Tái lập**

- [ ] Lưu code/config/checkpoint hash và dataset version.
- [ ] Lưu prompt/decoding/evaluator settings.
- [ ] Lưu trial metadata và compute budget.
- [ ] Version hóa metric implementation và benchmark protocol.
- [ ] Cung cấp cách tái lập hoặc nêu rõ giới hạn truy cập.

## 28. Các lỗi thường gặp

1. **Đồng nhất benchmark score với năng lực tổng quát:** score chỉ có phạm vi theo task/data/protocol.
2. **Chọn test score cao nhất qua nhiều lần thử:** tạo test-set overfitting và winner's curse.
3. **Báo best seed:** che variance và làm kết quả trông ổn định hơn.
4. **Không tính tuning budget:** so sánh candidates không công bằng.
5. **Bỏ qua pretrained/external data:** không rõ nguồn lợi thế.
6. **Không kiểm tra duplicates:** tạo leakage giữa train/test.
7. **Random split cho temporal/entity data:** đánh giá quá lạc quan.
8. **Chỉ báo aggregate metric:** che class, group hoặc domain failures.
9. **Chọn metric sau khi xem kết quả:** tạo flexibility và selective reporting.
10. **Thử nhiều metrics nhưng không kiểm soát:** tăng false discoveries.
11. **Chỉ công bố successful trials:** bỏ qua failure/compute cost.
12. **Chọn demo tốt nhất rồi gọi là typical:** gây ấn tượng sai.
13. **Không báo failure cases:** người đọc không biết giới hạn.
14. **Prompt tune trên test set:** làm test không còn độc lập.
15. **LLM-as-judge không blind:** có thể thiên vị style, length hoặc order.
16. **Không báo confidence intervals:** chênh lệch nhỏ bị diễn giải quá mức.
17. **Nhầm statistical significance với practical value:** p-value không mô tả lợi ích triển khai.
18. **Bỏ qua benchmark version:** score không so được khi dataset/metric thay đổi.
19. **Tuyên bố generalization từ một domain:** thiếu external validation.
20. **Dùng “state-of-the-art” thiếu điều kiện:** không nêu benchmark, version, budget và protocol.
21. **Không ghi exclusions:** có thể xóa mất các failure quan trọng.
22. **Không phân biệt exploratory với confirmatory:** kết quả khám phá bị trình bày như kết luận đã xác nhận.

## 29. Bài tập thực hành

### Bài 1 — Best seed và variance

Một model được chạy 10 seeds. Macro-F1 của 9 seeds nằm trong khoảng 0,81–0,84; một seed đạt 0,91.

1. Vì sao chỉ báo 0,91 gây hiểu lầm?
2. Nên báo những thống kê nào?
3. Khi nào có thể trình bày best seed?

### Bài 2 — Test-set overfitting

Một nhóm thử 40 prompts trên cùng test set rồi chọn prompt có score cao nhất.

1. Vì sao score test sau lựa chọn không còn là estimate độc lập?
2. Nên dùng split nào để chọn prompt?
3. Cách xác nhận kết quả cuối?

### Bài 3 — Benchmark contamination

Một benchmark public được dùng rộng rãi trước khi model được huấn luyện. Model đạt score rất cao.

1. Có thể kết luận model đã contamination không?
2. Cần kiểm tra dữ liệu và nguồn pretraining nào?
3. Thiết kế evaluation bổ sung để kiểm tra generalization.

### Bài 4 — Demo selection

Một bài trình diễn cho thấy 5 câu hỏi khó đều được trả lời đúng, nhưng evaluation set có 2.000 câu và success rate 72%.

1. 5 demos chứng minh điều gì?
2. Chúng không chứng minh điều gì?
3. Hãy viết caption minh bạch cho các demos.

### Bài 5 — Multiple comparisons

Nhóm nghiên cứu thử 8 models, 5 metrics và 4 subgroups rồi chỉ báo metric/subgroup có improvement lớn nhất.

1. Có bao nhiêu combinations được xem xét nếu thử toàn bộ?
2. Vì sao kết quả tốt nhất có thể là false discovery?
3. Đề xuất primary endpoint và confirmation plan.

### Bài 6 — So sánh baseline

Model mới dùng external data và 100 tuning trials; baseline chỉ dùng training set chính và default config.

1. So sánh score trực tiếp có công bằng không?
2. Cần báo những khác biệt nào?
3. Thiết kế hai loại comparison để người đọc hiểu lợi ích architecture và lợi ích dữ liệu/tuning.

### Bài 7 — Paired bootstrap

Hai classifiers được đánh giá trên cùng 1.000 samples. Accuracy A = 0,91, B = 0,90, nhưng 95% CI của paired difference là [-0,004, 0,024].

1. Ước lượng point difference là bao nhiêu?
2. CI nói điều gì?
3. Có thể tuyên bố A chắc chắn tốt hơn B không?

### Bài 8 — Viết lại claim

Claim ban đầu: “Mô hình mới giải quyết chính xác và đáng tin cậy mọi bài toán nhận dạng ảnh trong thực tế, vượt trội các phương pháp hiện có.”

Viết lại claim sao cho nêu rõ task, benchmark, metric, protocol, uncertainty và phạm vi tổng quát hóa.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Một seed cao bất thường có thể là biến thiên ngẫu nhiên hoặc run đặc biệt; không đại diện expected performance. Báo n=10, mean, standard deviation, median, range và CI phù hợp. Best seed có thể trình bày như best observed run nếu ghi rõ selection và không thay thế summary; checkpoint cuối cùng phải được chọn theo validation rule.

**Bài 2.** Test score đã ảnh hưởng prompt selection nên prompt được chọn overfit feedback từ test. Dùng validation/development split để phát triển prompt; khóa prompt rồi chạy một test set độc lập hoặc newly collected holdout để xác nhận. Nếu test cũ đã được dùng nhiều, không gọi kết quả đó confirmatory.

**Bài 3.** Score cao không tự chứng minh contamination; cũng không loại trừ contamination. Kiểm tra pretraining/fine-tuning sources, exact/near duplicates, retrieval corpora và exposure lịch sử. Dùng hidden/newly collected temporal hoặc domain holdout, dedup và kiểm tra performance trên tasks có cấu trúc khác.

**Bài 4.** 5 demos chứng minh model xử lý được đúng 5 inputs đó trong conditions đã trình bày. Không chứng minh success rate, typical behavior hoặc reliability. Caption mẫu: “Năm ví dụ dưới đây được chọn làm case minh họa; chúng không phải random sample. Trên evaluation set gồm 2.000 câu theo protocol X, model đạt success rate 72%; xem bảng failure categories và subgroup metrics để biết phạm vi còn lại.”

**Bài 5.** 8 x 5 x 4 = 160 combinations. Khi thử nhiều combinations, xác suất tìm thấy một kết quả cao do chance tăng. Chọn primary metric/group/hypothesis trước; đánh dấu phân tích còn lại exploratory; correction phù hợp và xác nhận trên test độc lập/replication.

**Bài 6.** Không công bằng nếu kết luận chênh lệch chỉ do architecture. Công bố external data, tuning trials, compute, pretrained weights, preprocessing và search space. Có thể chạy (a) equal-data/equal-budget comparison để cô lập architecture, và (b) best-achievable system comparison với toàn bộ resources disclosed.

**Bài 7.** Point difference 0,91 - 0,90 = 0,01, tức 1 percentage point. CI [-0,004, 0,024] gồm zero nên dữ liệu chưa cho thấy khác biệt rõ ở mức CI đã chọn; không thể tuyên bố A chắc chắn tốt hơn. Cần cân nhắc practical threshold, sample design và thêm dữ liệu nếu cần.

**Bài 8.** Ví dụ: “Trên test split version V của benchmark X, classifier mới đạt accuracy A và macro-F1 B (95% CI ...), cao hơn baseline C một mức chênh lệch D theo paired evaluation. Các mô hình dùng cùng split/preprocessing và tuning budget được báo tại protocol P. Kết quả hiện chỉ hỗ trợ kết luận cho distribution của benchmark này; cần external validation trước khi suy rộng sang môi trường triển khai khác.”

</details>

## 30. Checklist đánh giá và truyền thông benchmark có trách nhiệm

**Benchmark validity**

- [ ] Nêu construct, task, population và intended use.
- [ ] Chọn primary metrics và protocol trước khi mở test.
- [ ] Đánh giá construct/internal/external validity.
- [ ] Version hóa dataset, split, metric code và benchmark.
- [ ] Kiểm tra exact/near duplicates, entity và temporal leakage.
- [ ] Xem xét benchmark contamination và pretraining uncertainty.

**Fair comparison**

- [ ] Dùng baseline phù hợp và triển khai đúng.
- [ ] Công bố external data, pretraining, tuning và compute budgets.
- [ ] Cố định preprocessing, hardware/runtime và inference conditions.
- [ ] Báo số seeds, trials, failed runs và exclusions.
- [ ] Kiểm soát multiple comparisons và winner's curse.

**Evidence quality**

- [ ] Báo aggregate, per-class, subgroup và domain metrics phù hợp.
- [ ] Báo confidence intervals, effect sizes và practical significance.
- [ ] Có paired analysis khi models dùng cùng samples.
- [ ] Phân biệt exploratory với confirmatory results.
- [ ] Có failure analysis và limitations.

**Examples and claims**

- [ ] Ghi selection rule/seed cho ví dụ.
- [ ] Phân biệt best-case, typical-case và random examples.
- [ ] Trình bày failures cùng successes.
- [ ] Không chỉnh sửa prompt/input/output mà không công bố.
- [ ] Claims giới hạn theo benchmark, split, protocol và domain.
- [ ] Không dùng từ tuyệt đối vượt quá bằng chứng.

**Reproducibility**

- [ ] Lưu code/config/checkpoint hash và dataset version.
- [ ] Lưu prompts, decoding, evaluator và runtime settings.
- [ ] Lưu predictions/sample IDs và trial metadata an toàn.
- [ ] Có protocol changelog và audit trail.
- [ ] Cung cấp cách tái lập hoặc nêu rõ giới hạn truy cập.

Một benchmark tốt không chỉ tạo ra điểm số cao; nó cho biết điểm số đó đo điều gì, áp dụng cho dữ liệu nào, nhạy với lựa chọn nào và chưa chứng minh được điều gì. Việc công bố nhiều seeds, baselines, budgets, uncertainty, failure cases và quy tắc chọn ví dụ giúp người đọc đánh giá đúng phạm vi bằng chứng. Trong **AI_DEEP_LEARNING**, tránh thổi phồng năng lực không làm giảm giá trị kết quả; nó giúp kết quả có thể kiểm chứng, tái lập và được sử dụng đúng với giới hạn thực tế.

