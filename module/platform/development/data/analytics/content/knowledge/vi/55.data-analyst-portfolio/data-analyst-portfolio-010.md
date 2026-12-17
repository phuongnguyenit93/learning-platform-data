# Tự đánh giá hồ sơ theo độ đúng, khả năng tái lập và tính khả thi của khuyến nghị

> **Mục tiêu:** Kiểm tra xem portfolio có đưa ra kết luận đúng với dữ liệu và phương pháp, có thể được người khác tái tạo, và có đề xuất hành động thực hiện được trong điều kiện thực tế hay không. Một dự án chỉ nên được giới thiệu là hoàn chỉnh khi cả ba phần đều có bằng chứng.

Bài học thuộc chương **Hồ sơ năng lực Data Analyst** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này cung cấp quy trình tự đánh giá để người làm phân tích kiểm tra chất lượng hồ sơ trước khi chia sẻ với người tuyển dụng, người quản lý hoặc cộng đồng chuyên môn.

**Phạm vi ví dụ:** Dự án checkout, số liệu, rubric, chi phí và kết quả minh họa đều là giả định hoặc dữ liệu tổng hợp để học tập. Chúng không mô tả hiệu quả thực tế của Rental App hay doanh nghiệp nào. Không dùng tài liệu nội bộ, dữ liệu cá nhân, credentials hoặc kết quả chưa được phép công bố làm bằng chứng portfolio.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích ba trụ cột đánh giá portfolio: độ đúng, khả năng tái lập và tính khả thi của khuyến nghị.
2. Phân biệt độ đúng của dữ liệu, metric, phép tính, phương pháp và diễn giải.
3. Xác định bằng chứng cần có để hỗ trợ từng phát biểu trong case study.
4. Kiểm tra grain, mẫu số, thời gian, missingness, duplicate, bias và tính nhất quán của dữ liệu.
5. Tái chạy dự án bằng dữ liệu, code, cấu hình và môi trường được ghi phiên bản.
6. Đánh giá liệu người khác có thể hiểu và tái tạo kết quả hay không.
7. Kiểm tra khuyến nghị có owner, nguồn lực, thời hạn, chỉ số và phương án dự phòng.
8. Dùng rubric có trọng số nhưng vẫn áp dụng điều kiện chặn khi có lỗi nghiêm trọng.
9. Ghi nhận phát hiện, phân loại lỗi và ưu tiên sửa chữa.
10. Trình bày trung thực mức độ chắc chắn, giới hạn và phần việc cá nhân.

## 2. Vì sao cần đánh giá theo ba trụ cột?

Một portfolio có thể trông chuyên nghiệp nhưng vẫn không đáng tin nếu số liệu sai, notebook không thể chạy lại hoặc khuyến nghị không thể triển khai.

| Trụ cột | Câu hỏi cốt lõi | Dấu hiệu đạt |
|---|---|---|
| **Độ đúng (correctness)** | Kết quả có đúng với dữ liệu, định nghĩa và phương pháp không? | Metric rõ, phép tính đối soát được, phương pháp phù hợp, kết luận không vượt quá bằng chứng |
| **Khả năng tái lập (reproducibility)** | Người khác có thể hiểu và chạy lại phân tích không? | Có dữ liệu hoặc cách lấy dữ liệu hợp lệ, phiên bản, môi trường, lệnh chạy, kiểm tra và output |
| **Tính khả thi (feasibility)** | Người nhận khuyến nghị có thể thực hiện và đo kết quả không? | Có owner, phạm vi, nguồn lực, phụ thuộc, KPI, guardrail, rủi ro và mốc review |

Ba trụ cột hỗ trợ lẫn nhau:

- Phân tích đúng nhưng không tái lập khiến người khác khó xác minh.
- Phân tích đúng và tái lập nhưng khuyến nghị không có owner hoặc vượt quá nguồn lực thì chưa giúp ra quyết định.
- Khuyến nghị có vẻ dễ thực hiện nhưng dựa trên metric sai có thể khiến tổ chức chọn sai hành động.

Không nên gộp mọi thứ thành một nhận xét như “portfolio tốt”. Hãy chỉ ra phần nào đã được kiểm chứng, phần nào mới ở mức hợp lý và phần nào còn thiếu bằng chứng.

## 3. Độ đúng: kiểm tra từ dữ liệu đến kết luận

Độ đúng không chỉ là code không báo lỗi. Một chương trình có thể chạy thành công nhưng vẫn tính sai mẫu số, lọc sai thời gian hoặc diễn giải nhầm mối liên hệ thành nguyên nhân.

### 3.1. Kiểm tra câu hỏi và định nghĩa metric

Trước tiên, đọc lại câu hỏi nghiệp vụ và xác nhận:

- Người ra quyết định là ai?
- Họ cần chọn hành động nào?
- Đơn vị phân tích (grain) là user, session, order, event hay ngày?
- KPI chính có tử số, mẫu số, điều kiện lọc và cửa sổ thời gian rõ không?
- Các trạng thái bị loại có được giải thích không?
- Metric có cùng định nghĩa giữa các bảng, biểu đồ và phần kết luận không?

Ví dụ, checkout-to-confirmation conversion có thể được định nghĩa:

\[
\text{Conversion}=
\frac{\text{Số session có checkout start và booking confirmed hợp lệ}}
{\text{Số session đủ điều kiện có checkout start}}
\]

Định nghĩa này khác với tỷ lệ booking confirmed trên tất cả session có service detail view. Cả hai có thể hữu ích, nhưng không được dùng thay thế cho nhau mà không ghi rõ mẫu số.

Một data dictionary tốt cần ghi tên metric, ý nghĩa, grain, tử số, mẫu số, bộ lọc, timezone, nguồn, owner và ngày cập nhật.

### 3.2. Kiểm tra chất lượng dữ liệu

Tối thiểu, kiểm tra các nhóm sau:

| Nhóm | Câu hỏi kiểm tra | Ví dụ lỗi |
|---|---|---|
| Completeness | Trường bắt buộc có bị thiếu không? | Session không có device hoặc timestamp |
| Uniqueness | Khóa/grain có bị trùng không? | Một event bị ingest hai lần |
| Validity | Giá trị có thuộc miền hợp lệ không? | Quantity âm, status lạ |
| Consistency | Các bảng có khớp nhau không? | Order total khác tổng dòng hàng |
| Timeliness | Dữ liệu đã đủ mới và đủ kỳ chưa? | Ngày gần nhất chưa backfill xong |
| Referential integrity | Khóa ngoại có bản ghi cha không? | Payment tham chiếu order không tồn tại |
| Event order | Sự kiện có đúng thứ tự thời gian không? | Confirmation trước checkout start |

Không chỉ báo số lượng lỗi. Hãy cho biết lỗi ảnh hưởng bao nhiêu bản ghi, phân khúc nào, kỳ nào và quyết định có thể bị tác động ra sao.

### 3.3. Kiểm tra phép tính và đối soát độc lập

Với mỗi KPI quan trọng, nên có ít nhất một cách kiểm tra độc lập:

- tính lại bằng truy vấn hoặc code thứ hai;
- đối chiếu tổng ở grain chi tiết với bảng tổng hợp;
- kiểm tra tổng nhóm có bằng tổng chung không;
- đối chiếu với một nguồn hoặc báo cáo đã được xác nhận;
- dùng dữ liệu nhỏ tự tạo để kiểm tra công thức ở các trường hợp biên.

Ví dụ, nếu doanh thu thuần theo giao dịch được định nghĩa là tiền thanh toán thành công trừ tiền hoàn thành công, phải lọc trạng thái giao dịch trước khi cộng. Không lấy tổng amount của mọi lần thử thanh toán hoặc mọi yêu cầu refund.

### 3.4. Kiểm tra phương pháp

Hãy tự hỏi:

- Phương pháp có trả lời đúng câu hỏi không?
- Các giả định quan trọng có được nêu và kiểm tra không?
- Có leakage từ tương lai sang quá khứ không?
- Có selection bias, survivorship bias hoặc confounding không?
- Baseline nào được dùng để so sánh?
- Cỡ mẫu có đủ cho mức phân tích đang trình bày không?
- Có kiểm tra độ nhạy hoặc phân tích theo phân khúc không?
- Mức bất định có được truyền đạt đúng không?

Không phải dự án nào cũng cần kiểm định thống kê hoặc mô hình dự báo. Một phân tích mô tả có thể là lựa chọn đúng nếu quyết định cần hỗ trợ là mô tả hiện trạng. Điểm đánh giá nằm ở sự phù hợp giữa câu hỏi, dữ liệu, phương pháp và kết luận.

### 3.5. Kiểm tra ngôn ngữ kết luận

Dùng đúng mức phát biểu:

| Bằng chứng hiện có | Cách diễn đạt phù hợp | Cách diễn đạt quá mức |
|---|---|---|
| So sánh quan sát | “Nhóm A có tỷ lệ cao hơn nhóm B trong mẫu này.” | “A làm tỷ lệ tăng.” |
| Mô hình dự báo | “Mô hình ước tính khoảng…” | “Kết quả chắc chắn sẽ là…” |
| Thử nghiệm được thiết kế và phân tích đúng | “Ước lượng tác động trong phạm vi thử nghiệm là…” | “Tác động sẽ giống hệt ở mọi nhóm và mọi thời điểm.” |
| Phân tích mô tả | “Dữ liệu cho thấy xu hướng…” | “Yếu tố này gây ra xu hướng…” |

Khi chưa có thiết kế nhân quả, không tuyên bố tác động nhân quả. Khi khoảng tin cậy hoặc khoảng dự báo rộng, không chỉ trình bày giá trị trung tâm như một kết quả chắc chắn.

## 4. Khả năng tái lập: kiểm tra người khác có thể chạy lại không

Một dự án có thể chạy trên máy của tác giả nhưng thất bại trên máy khác do thiếu thư viện, đường dẫn cục bộ, quyền truy cập, dữ liệu thay đổi hoặc thứ tự chạy không được ghi.

### 4.1. Năm lớp cần tái lập

| Lớp | Cần lưu | Câu hỏi tự kiểm |
|---|---|---|
| Dữ liệu | Nguồn, snapshot/version, schema, phạm vi thời gian, quyền sử dụng | Người khác có biết chính xác dữ liệu nào đã được phân tích không? |
| Code | SQL, script, notebook, entry point, thứ tự chạy | Có thể chạy từ đầu đến output không? |
| Môi trường | Python/R version, package versions, system dependencies | Có cài lại được môi trường tương thích không? |
| Cấu hình | Seed, tham số, timezone, filters, paths, model settings | Các lựa chọn có được lưu ngoài code hoặc mô tả rõ không? |
| Kết quả | Output, logs, validation, model/report version | Có thể đối chiếu lần chạy mới với kết quả đã công bố không? |

### 4.2. Các mức tái lập

Không phải dự án nào cũng có thể tạo lại từng byte giống hệt.

- **Exact reproducibility:** cùng đầu vào, môi trường và cấu hình tạo output giống hệt.
- **Analytical reproducibility:** output có thể khác nhỏ do thứ tự xử lý, phiên bản hệ thống hoặc ngẫu nhiên, nhưng kết luận và sai số nằm trong dung sai đã định nghĩa.
- **Reproducibility có điều kiện:** cần quyền truy cập nguồn dữ liệu hoặc hệ thống không công khai; hướng dẫn và kiểm tra vẫn đủ để người có quyền tái chạy.
- **Không tái lập được:** thiếu nguồn, phiên bản, code hoặc điều kiện thiết yếu.

Hãy nói rõ mức nào áp dụng cho dự án. Không tuyên bố exact reproducibility nếu chỉ có ảnh dashboard hoặc một file output đã xuất.

### 4.3. Cấu trúc repository gợi ý

```text
portfolio-project/
├── README.md
├── data/
│   ├── README.md
│   └── sample/              # Chỉ dữ liệu giả lập hoặc được phép chia sẻ
├── sql/
│   ├── 01_extract.sql
│   └── 02_metrics.sql
├── src/
│   ├── validate.py
│   └── analysis.py
├── notebooks/
│   └── analysis.ipynb
├── config/
│   └── example.yaml
├── outputs/
│   ├── summary.csv
│   └── figures/
├── tests/
│   └── test_metrics.py
└── requirements.txt
```

Đây là cấu trúc tham khảo. Với dự án R, có thể dùng ``renv.lock``, ``DESCRIPTION`` hoặc cấu trúc project tương ứng. Với dự án dùng nhiều công cụ, ghi entry point cho từng phần.

Không đưa credentials, token, connection string, dữ liệu cá nhân hoặc file nội bộ chưa được phê duyệt vào repository. Nếu dữ liệu gốc không thể chia sẻ, cung cấp schema, dữ liệu tổng hợp, quy trình truy cập có kiểm soát và output đã được phép công bố.

### 4.4. README tái lập cần có gì?

README nên hướng dẫn người xem:

1. Dự án trả lời quyết định nào.
2. Dữ liệu đến từ đâu và có được phép chia sẻ không.
3. Cần phiên bản Python/R và thư viện nào.
4. Cách cài môi trường.
5. Cấu hình cần điền và seed nào được dùng.
6. Lệnh chạy theo thứ tự.
7. Output được tạo ở đâu.
8. Kiểm tra nào phải PASS.
9. Các kết quả nào có thể khác nhẹ giữa môi trường.
10. Giới hạn và phần không thể tái tạo công khai.

Ví dụ lệnh chạy nên cụ thể và tương đối với thư mục dự án:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python -m src.validate
python -m src.analysis
```

Nếu dùng notebook, ghi rõ thứ tự chạy và cách xóa state cũ trước khi chạy lại. Notebook chạy được do biến còn sót trong kernel không phải là bằng chứng tái lập.

### 4.5. Kiểm tra tính xác định và seed

Nếu có bước ngẫu nhiên như lấy mẫu, train/test split, bootstrap hoặc mô phỏng, hãy lưu seed. Tuy nhiên, seed không tự bảo đảm tái lập nếu:

- dữ liệu đầu vào đã thay đổi;
- phiên bản thư viện hoặc thuật toán thay đổi;
- code phụ thuộc thời gian hiện tại;
- thao tác song song không xác định thứ tự;
- có nguồn dữ liệu bên ngoài cập nhật liên tục.

Cần lưu cả seed, dữ liệu, cấu hình và phiên bản môi trường. Nếu nguồn dữ liệu là snapshot, ghi timestamp hoặc version; nếu là API/live query, ghi điều kiện lấy dữ liệu và thời điểm trích xuất.

### 4.6. Kiểm tra output sau khi chạy lại

Không chỉ xem script kết thúc với exit code 0. Hãy xác minh:

- file output có tồn tại và không rỗng;
- schema và row count đúng kỳ vọng;
- KPI quan trọng đối soát được;
- biểu đồ và bảng dùng cùng filter;
- không có cảnh báo hoặc lỗi bị bỏ qua;
- output mới khớp với expected result trong dung sai đã nêu.

Nếu kết quả khác, ghi lại nguyên nhân. Có thể đó là thay đổi hợp lệ do dữ liệu mới, không nhất thiết là lỗi; nhưng phải phân biệt rõ.

## 5. Tính khả thi: kiểm tra khuyến nghị có thể thực hiện không

Một khuyến nghị không khả thi thường có một trong các vấn đề:

- không có người chịu trách nhiệm;
- không rõ hành động cụ thể;
- vượt ngân sách hoặc năng lực;
- phụ thuộc vào hệ thống/nhóm chưa đồng ý;
- không có cách đo thành công;
- bỏ qua rủi ro, tác dụng phụ hoặc quy định;
- thời gian thực hiện không phù hợp với thời điểm cần quyết định.

### 5.1. Chuyển khuyến nghị thành kế hoạch hành động

Một khuyến nghị nên trả lời:

| Thành phần | Câu hỏi |
|---|---|
| Hành động | Cụ thể cần làm gì? |
| Owner | Ai chịu trách nhiệm quyết định và thực hiện? |
| Phạm vi | Nhóm người dùng, quy trình hoặc hệ thống nào bị ảnh hưởng? |
| Thời hạn | Khi nào cần bắt đầu và hoàn tất? |
| Nguồn lực | Cần bao nhiêu người, thời gian, ngân sách hoặc công suất? |
| Phụ thuộc | Cần dữ liệu, phê duyệt hoặc thay đổi nào trước? |
| KPI | Đo kết quả chính bằng chỉ số nào? |
| Guardrail | Chỉ số nào không được xấu đi? |
| Rủi ro | Điều gì có thể khiến hành động thất bại hoặc gây hại? |
| Trigger/rollback | Khi nào dừng, quay lại hoặc đổi hướng? |

Nếu chưa biết owner hoặc nguồn lực, hãy ghi đó là điều kiện cần xác nhận. Không tự gán một phòng ban hoặc ngân sách giả định như thể đã được phê duyệt.

### 5.2. Phân biệt mong muốn, khuyến nghị và cam kết

- **Ý tưởng:** phương án đáng nghiên cứu.
- **Khuyến nghị:** phương án có bằng chứng hỗ trợ và điều kiện rõ.
- **Kế hoạch đã thống nhất:** có owner, nguồn lực, lịch và phê duyệt.
- **Kết quả đã triển khai:** có bằng chứng thực hiện và đo lường.

Portfolio không nên biến ý tưởng thành kế hoạch đã duyệt hoặc biến khuyến nghị thành tác động đã đạt được. Ghi đúng trạng thái để người xem đánh giá công bằng.

### 5.3. Đánh giá lợi ích và chi phí

Không nhất thiết phải có mô hình tài chính phức tạp. Nhưng ít nhất cần nhận diện:

- lợi ích kỳ vọng;
- chi phí trực tiếp và chi phí cơ hội;
- thời gian đến khi có kết quả;
- mức bất định;
- tác động lên các nhóm khác;
- khả năng đảo ngược.

Nếu có thể ước lượng lợi ích, hãy trình bày giả định và khoảng. Ví dụ “nếu conversion tăng 1 điểm phần trăm và traffic không đổi, số booking có thể tăng khoảng…” là một kịch bản; nó không chứng minh thay đổi sẽ tạo ra mức tăng đó.

### 5.4. Kiểm tra nguồn lực và phụ thuộc

Một hành động có thể đúng về phân tích nhưng chưa thể thực hiện ngay. Ví dụ:

- cần một sprint engineering nhưng nhóm đã cam kết cho hạng mục khác;
- cần event tracking mới trước khi đo được KPI;
- cần phê duyệt quyền riêng tư hoặc bảo mật;
- cần vendor hoặc hệ thống thanh toán hỗ trợ;
- cần thời gian thu thập đủ mẫu thử nghiệm.

Hãy ghi phụ thuộc và đề xuất bước nhỏ nhất có thể thực hiện để giảm bất định. Có thể bắt đầu bằng audit tracking hoặc prototype trước khi yêu cầu triển khai toàn bộ.

## 6. Quy trình tự đánh giá từ đầu đến cuối

Dùng cùng một quy trình cho mọi case study để tránh chỉ kiểm tra phần mình thấy thuận mắt.

1. **Đóng băng phiên bản:** ghi commit, snapshot dữ liệu, ngày đánh giá và phiên bản report.
2. **Đọc lại câu hỏi:** xác định quyết định và KPI trung tâm.
3. **Kiểm tra dữ liệu:** grain, schema, completeness, duplicate, validity và thời gian.
4. **Tính lại metric:** đối chiếu tử số, mẫu số, tổng và các trường hợp biên.
5. **Thẩm định phương pháp:** giả định, baseline, leakage, bias, bất định và giới hạn.
6. **Tái chạy dự án:** dùng hướng dẫn công khai hoặc môi trường sạch.
7. **Đối chiếu output:** kiểm schema, row count, KPI, biểu đồ và dung sai.
8. **Thử thách khuyến nghị:** hỏi ai làm, cần gì, mất bao lâu, đo bằng gì và khi nào dừng.
9. **Ghi issue:** mô tả bằng chứng, mức độ nghiêm trọng, owner sửa và cách xác nhận.
10. **Chấm lại:** chỉ nâng điểm sau khi đã sửa và chạy lại kiểm tra liên quan.

Nếu có thể, nhờ một người khác làm review độc lập. Người tạo phân tích thường biết cách diễn giải code của mình và có thể vô tình bỏ qua các giả định mà người đọc mới không thể đoán được.

## 7. Rubric tự đánh giá có trọng số

Chấm từng tiêu chí từ 0 đến 4:

| Điểm | Mức | Mô tả |
|---:|---|---|
| 0 | Không có | Thiếu hoàn toàn hoặc sai nghiêm trọng |
| 1 | Yếu | Có đề cập nhưng không có bằng chứng đủ |
| 2 | Một phần | Có thực hiện nhưng còn khoảng trống đáng kể |
| 3 | Đạt | Đủ bằng chứng, có thể kiểm tra, còn hạn chế nhỏ |
| 4 | Đã xác minh | Có bằng chứng rõ, được kiểm tra độc lập hoặc tái chạy thành công |

### 7.1. Phân bổ trọng số

| Trụ cột | Tiêu chí | Trọng số |
|---|---|---:|
| Độ đúng | Dữ liệu và grain | 10 |
| Độ đúng | Định nghĩa metric và phép tính | 10 |
| Độ đúng | Phương pháp, giả định và diễn giải | 10 |
| Độ đúng | Đối soát và kiểm tra kết quả | 10 |
| Tái lập | Nguồn, snapshot và schema | 6 |
| Tái lập | Code và môi trường | 8 |
| Tái lập | Hướng dẫn chạy lại | 8 |
| Tái lập | Test và đối chiếu output | 8 |
| Khả thi | Liên kết với quyết định | 6 |
| Khả thi | Owner và phạm vi hành động | 6 |
| Khả thi | Nguồn lực và phụ thuộc | 6 |
| Khả thi | KPI và guardrail | 6 |
| Khả thi | Rủi ro, trigger và rollback | 6 |
| **Tổng** | | **100** |

Tính điểm từng tiêu chí:

\[
\text{Điểm quy đổi}=\text{Trọng số}\times\frac{\text{Điểm 0--4}}{4}
\]

Tổng điểm tối đa là 100. Hãy ghi cả điểm từng tiêu chí và bằng chứng; một điểm tổng không thay thế giải thích.

### 7.2. Ngưỡng tham khảo

| Tổng điểm | Nhận định | Hành động |
|---:|---|---|
| 85–100 | Sẵn sàng review | Kiểm tra lần cuối và công bố theo quyền dữ liệu |
| 70–84 | Khá tốt, còn điểm cần sửa | Hoàn thiện các mục điểm 2 hoặc 3 |
| 50–69 | Cần chỉnh sửa đáng kể | Ưu tiên lỗi độ đúng và tái lập |
| Dưới 50 | Chưa sẵn sàng | Thu hẹp hoặc làm lại phần nền tảng |

Các ngưỡng này là quy tắc quản lý portfolio để tự kiểm tra, không phải chuẩn ngành hoặc chứng nhận năng lực. Không dùng điểm tổng để bỏ qua lỗi chặn.

### 7.3. Điều kiện chặn

Dù tổng điểm cao, chưa nên chia sẻ dự án nếu có một trong các vấn đề:

- không có quyền sử dụng hoặc công bố dữ liệu;
- lộ thông tin cá nhân, bí mật truy cập hoặc dữ liệu nội bộ;
- KPI trung tâm sai định nghĩa hoặc sai phép tính;
- kết luận chính mâu thuẫn với dữ liệu;
- code không thể tái tạo kết quả trọng tâm và không có giải thích;
- khuyến nghị có thể gây rủi ro đáng kể nhưng bỏ qua guardrail hoặc người phê duyệt;
- nhận công việc của người khác hoặc tuyên bố impact chưa được xác minh.

Điều kiện chặn phải được xử lý trước khi công bố. Không cộng điểm cao ở phần trình bày để bù cho lỗi bảo mật hoặc sai số liệu trọng tâm.

## 8. Tình huống xuyên suốt: tự đánh giá dự án funnel checkout

Giả sử portfolio có một case study nhằm hỗ trợ Product Manager quyết định có nên ưu tiên điều tra checkout trên mobile hay không.

**Dữ liệu tổng hợp minh họa:**

- Cửa sổ: bốn tuần đã hoàn tất.
- Grain: một session đủ điều kiện đã bắt đầu checkout.
- Mobile: 4.000 session checkout, 2.120 session booking confirmed.
- Desktop: 2.000 session checkout, 1.360 session booking confirmed.
- Tổng: 6.000 session checkout, 3.480 session booking confirmed.

Tỷ lệ:

\[
p_{mobile}=\frac{2120}{4000}=53\%
\]

\[
p_{desktop}=\frac{1360}{2000}=68\%
\]

\[
p_{overall}=\frac{3480}{6000}=58\%
\]

Chênh lệch mobile so với desktop là:

\[
53\%-68\%=-15\text{ điểm phần trăm}
\]

### 8.1. Đánh giá độ đúng

Người tự đánh giá cần yêu cầu bằng chứng:

- Mỗi session có được tính một lần không?
- Session có checkout start nhưng thiếu confirmation có được giữ trong mẫu số không?
- Confirmation có xảy ra sau checkout start không?
- Mobile và desktop có cùng cửa sổ thời gian, filter và định nghĩa không?
- Có session đổi device hoặc event duplicate không?
- Số lượng theo device có cộng đúng tổng 6.000 và 3.480 không?
- Có khác biệt về traffic source, browser, payment method hoặc khách mới/cũ không?

Giả sử đã kiểm tra:
- session_id duy nhất sau khi tổng hợp;
- event ordering hợp lệ;
- không có session thiếu device trong tập phân tích;
- số theo thiết bị cộng khớp tổng;
- vẫn còn khả năng confounding do channel mix và browser.

Khi đó, kết luận có thể là:

> Trong tập session đủ điều kiện của bốn tuần đã chọn, mobile có checkout-to-confirmation conversion 53%, thấp hơn desktop 68% (chênh lệch −15 điểm phần trăm). Đây là so sánh quan sát; dữ liệu hiện tại chưa chứng minh thiết bị gây ra chênh lệch.

### 8.2. Đánh giá khả năng tái lập

Giả sử repository có SQL, notebook và README nhưng:
- nguồn dữ liệu chỉ được mô tả là “product events”, chưa ghi snapshot;
- phiên bản Python có ghi, nhưng package versions chưa khóa;
- notebook chạy được khi tác giả đã chạy một cell chuẩn bị thủ công;
- chưa có test tự động xác nhận tổng theo thiết bị bằng tổng chung.

Đây là các khoảng trống tái lập. Người xem chưa thể chắc rằng số liệu công bố được tạo từ đúng phiên bản dữ liệu và quy trình có thể chạy từ đầu.

Các sửa chữa cụ thể:

1. Ghi data snapshot ID hoặc query window/as-of.
2. Thêm schema và định nghĩa event.
3. Khóa dependency bằng requirements lock hoặc công cụ tương ứng.
4. Đưa bước chuẩn bị notebook vào script rõ ràng.
5. Thêm test kiểm tra tổng session, conversion và event ordering.
6. Viết lệnh chạy từ môi trường sạch.

### 8.3. Đánh giá tính khả thi của khuyến nghị

Một đề xuất “viết lại toàn bộ checkout mobile ngay” chưa đủ khả thi vì:
- chưa xác định lỗi cụ thể;
- chưa có estimate engineering;
- chưa có owner;
- chưa biết thay đổi có tác động tới payment error hoặc cancellation không;
- bằng chứng mới là quan sát, chưa xác nhận nguyên nhân.

Một bước phù hợp hơn:

> Ưu tiên audit tracking và lỗi thanh toán trên mobile trong vài ngày làm việc, do Product Analytics và Engineering cùng xác nhận phạm vi. Nếu metric vẫn cho thấy chênh lệch sau khi kiểm tra tracking và phân khúc, Product Manager có thể đề xuất thử nghiệm một thay đổi checkout nhỏ. Trước khi thử nghiệm, thống nhất primary metric, guardrail, thời gian, cỡ mẫu và tiêu chí dừng. Chỉ mở rộng sau khi kết quả thử nghiệm và nguồn lực triển khai được xác nhận.

Đây là khuyến nghị theo từng bước, giúp giảm bất định trước khi cam kết một dự án lớn. Thời lượng và vai trò trong ví dụ chỉ để minh họa; dự án thật cần owner xác nhận.

## 9. Ví dụ chấm rubric cho case study

Giả sử người viết tự chấm sau vòng kiểm tra:

| Tiêu chí | Trọng số | Điểm 0–4 | Điểm quy đổi | Lý do |
|---|---:|---:|---:|---|
| Dữ liệu và grain | 10 | 3 | 7,5 | Có session grain và kiểm tra cơ bản |
| Metric và phép tính | 10 | 4 | 10 | Tử số/mẫu số rõ, số theo device đối soát |
| Phương pháp và diễn giải | 10 | 2 | 5 | Chưa kiểm tra đủ confounding |
| Đối soát kết quả | 10 | 3 | 7,5 | Có kiểm tra tổng, thiếu test tự động |
| Nguồn/snapshot/schema | 6 | 3 | 4,5 | Có query window, thiếu snapshot ID |
| Code/môi trường | 8 | 3 | 6 | Có phiên bản Python, chưa khóa toàn bộ package |
| Hướng dẫn chạy lại | 8 | 2 | 4 | Notebook còn bước thủ công |
| Test/output | 8 | 3 | 6 | Có kiểm tra thủ công, thiếu test end-to-end |
| Liên kết quyết định | 6 | 4 | 6 | Quyết định và KPI rõ |
| Owner/phạm vi | 6 | 3 | 4,5 | Có người dùng kết quả, chưa xác nhận owner thực thi |
| Nguồn lực/phụ thuộc | 6 | 2 | 3 | Chưa có estimate Engineering |
| KPI/guardrail | 6 | 3 | 4,5 | Có metric và guardrail đề xuất |
| Rủi ro/trigger/rollback | 6 | 2 | 3 | Chưa có tiêu chí dừng cụ thể |
| **Tổng** | **100** | | **71,5** | **Cần sửa một số điểm trước khi công bố** |

Điểm 71,5 chỉ cho biết hồ sơ tương đối đầy đủ nhưng còn khoảng trống. Vì chưa có snapshot ID và test end-to-end, người viết cần hoàn thiện tái lập. Vì chưa kiểm soát confounding, cần giữ kết luận ở mức quan sát và không tuyên bố tác động của thiết bị.

Không nên tự chấm 4 cho tiêu chí chỉ vì “đã làm”. Điểm 4 cần bằng chứng có thể kiểm tra hoặc kết quả tái chạy.

## 10. Python: tính điểm và phát hiện điều kiện chặn

Ví dụ sau tính điểm từ rubric và yêu cầu ghi rõ các điều kiện chặn. Danh sách tiêu chí được khai báo tường minh để tránh vô tình bỏ qua một phần quan trọng.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Criterion:
    name: str
    pillar: str
    weight: float
    rating: int
    evidence: str


CRITERIA = [
    Criterion("Dữ liệu và grain", "correctness", 10, 3,
              "Session grain và kiểm tra cơ bản"),
    Criterion("Metric và phép tính", "correctness", 10, 4,
              "Tử số/mẫu số rõ, tổng theo device đối soát"),
    Criterion("Phương pháp và diễn giải", "correctness", 10, 2,
              "Cần kiểm tra confounding"),
    Criterion("Đối soát kết quả", "correctness", 10, 3,
              "Có kiểm tra tổng, thiếu test tự động"),
    Criterion("Nguồn/snapshot/schema", "reproducibility", 6, 3,
              "Có query window, thiếu snapshot ID"),
    Criterion("Code/môi trường", "reproducibility", 8, 3,
              "Python version có, package chưa khóa"),
    Criterion("Hướng dẫn chạy lại", "reproducibility", 8, 2,
              "Notebook còn bước thủ công"),
    Criterion("Test/output", "reproducibility", 8, 3,
              "Có kiểm tra thủ công, thiếu end-to-end"),
    Criterion("Liên kết quyết định", "feasibility", 6, 4,
              "Decision và KPI rõ"),
    Criterion("Owner/phạm vi", "feasibility", 6, 3,
              "Có người dùng, owner thực thi chưa xác nhận"),
    Criterion("Nguồn lực/phụ thuộc", "feasibility", 6, 2,
              "Chưa có estimate Engineering"),
    Criterion("KPI/guardrail", "feasibility", 6, 3,
              "Có metric và guardrail đề xuất"),
    Criterion("Rủi ro/trigger/rollback", "feasibility", 6, 2,
              "Chưa có tiêu chí dừng cụ thể"),
]


def score_portfolio(criteria):
    if not criteria:
        raise ValueError("Rubric không được rỗng")

    names = [item.name for item in criteria]
    if len(names) != len(set(names)):
        raise ValueError("Tên tiêu chí bị trùng")

    total_weight = sum(item.weight for item in criteria)
    if abs(total_weight - 100.0) > 1e-9:
        raise ValueError(
            f"Tổng trọng số phải bằng 100, hiện là {total_weight}"
        )

    rows = []
    for item in criteria:
        if not 0 <= item.rating <= 4:
            raise ValueError(f"Điểm ngoài miền 0-4: {item.name}")
        if item.weight <= 0:
            raise ValueError(f"Trọng số phải dương: {item.name}")
        if not item.evidence.strip():
            raise ValueError(f"Thiếu bằng chứng: {item.name}")

        weighted = item.weight * item.rating / 4
        rows.append({
            "criterion": item.name,
            "pillar": item.pillar,
            "weight": item.weight,
            "rating": item.rating,
            "weighted_score": weighted,
            "evidence": item.evidence,
        })

    total_score = sum(row["weighted_score"] for row in rows)
    pillar_scores = {
        pillar: sum(
            row["weighted_score"]
            for row in rows if row["pillar"] == pillar
        )
        for pillar in ("correctness", "reproducibility", "feasibility")
    }
    return rows, total_score, pillar_scores


def readiness_decision(total_score, blockers):
    if blockers:
        return "BLOCKED", "Cần xử lý điều kiện chặn trước khi chia sẻ"
    if total_score >= 85:
        return "READY_FOR_REVIEW", "Sẵn sàng review cuối"
    if total_score >= 70:
        return "REVISE_MINOR", "Cần sửa các khoảng trống còn lại"
    if total_score >= 50:
        return "REVISE_MAJOR", "Cần chỉnh sửa đáng kể"
    return "NOT_READY", "Chưa sẵn sàng"


rows, total, by_pillar = score_portfolio(CRITERIA)

# Người đánh giá phải xác minh các blocker bằng bằng chứng.
blockers = [
    "Data snapshot chưa được ghi lại",
    "Notebook chưa chạy được từ môi trường sạch",
]

decision, explanation = readiness_decision(total, blockers)

print(f"Total: {total:.1f}/100")
print("By pillar:", by_pillar)
print("Decision:", decision, "-", explanation)

for row in rows:
    print(
        row["criterion"],
        row["rating"],
        f"{row['weighted_score']:.1f}",
        row["evidence"],
    )
```

Trong ví dụ, tổng điểm theo rubric là 71,5/100. Danh sách blockers vẫn khiến trạng thái là BLOCKED. Đây là chủ ý: điều kiện chặn không thể được bù bằng điểm cao ở tiêu chí khác.

Code chỉ hỗ trợ tính toán rubric. Người đánh giá vẫn phải xác minh bằng chứng, quyền dữ liệu, độ đúng và tính khả thi; không được để chương trình tự kết luận dự án an toàn hoặc hợp lệ.

## 11. Sổ bằng chứng và sổ vấn đề

Một điểm số chỉ có giá trị khi có bằng chứng đằng sau. Dùng evidence register để liên kết phát biểu với kiểm tra.

| Claim trong portfolio | Bằng chứng | Cách xác minh | Trạng thái |
|---|---|---|---|
| Mobile conversion là 53% | Query output và metric definition | Tính lại 2.120 / 4.000 | PASS |
| Desktop conversion là 68% | Query output và metric definition | Tính lại 1.360 / 2.000 | PASS |
| Tổng conversion là 58% | Bảng tổng hợp | Tính lại 3.480 / 6.000 | PASS |
| Mobile thấp hơn desktop 15 điểm % | Bảng cùng cửa sổ | Trừ hai tỷ lệ | PASS |
| Thiết bị gây ra chênh lệch | Chưa có thiết kế nhân quả | Không đủ bằng chứng | NOT_SUPPORTED |
| Audit tracking khả thi | Chưa có owner và estimate xác nhận | Hỏi Product/Engineering | PENDING |

Dùng issue log để theo dõi sửa chữa:

| ID | Vấn đề | Mức độ | Hành động | Cách đóng |
|---|---|---|---|---|
| Q-01 | Thiếu snapshot ID | Cao | Ghi nguồn và snapshot | Reviewer chạy lại đúng snapshot |
| Q-02 | Notebook cần cell thủ công | Trung bình | Chuyển setup thành script | Chạy từ kernel sạch |
| Q-03 | Chưa kiểm tra confounding | Cao | Phân tích theo channel/browser | Bổ sung bảng và giới hạn |
| Q-04 | Chưa có owner triển khai | Cao | Xác nhận người chịu trách nhiệm | Có owner và thời hạn được xác nhận |

Có thể dùng các mức:

- **Blocker:** lỗi dữ liệu/quyền riêng tư/sai kết luận trung tâm; phải dừng công bố.
- **High:** có thể thay đổi quyết định hoặc làm khuyến nghị không an toàn.
- **Medium:** làm giảm khả năng tái lập hoặc độ rõ, nhưng chưa đảo kết luận chính.
- **Low:** lỗi trình bày hoặc tài liệu nhỏ, không ảnh hưởng kết quả.

Mỗi issue cần có người xử lý, thời hạn và bằng chứng đóng. Không chuyển issue sang “done” chỉ vì đã sửa code; phải chạy lại kiểm tra liên quan.

## 12. Kiểm tra độc lập và phản biện

Tự đánh giá có thiên lệch tự xác nhận: người tạo phân tích đã quen với dữ liệu, biết notebook cần chạy theo thứ tự nào và hiểu các tên biến nội bộ. Hãy thử đưa dự án cho một người chưa xem trước.

Yêu cầu reviewer độc lập:

1. Chỉ đọc README và làm theo hướng dẫn.
2. Tái tạo một KPI quan trọng từ dữ liệu hoặc query.
3. Tìm grain, mẫu số và cửa sổ thời gian.
4. Nêu một giả định có thể làm kết luận thay đổi.
5. Xác định hành động được đề xuất và ai cần thực hiện.
6. Ghi những điểm không thể hiểu hoặc không thể tái tạo.

Không cần reviewer phải đồng ý với mọi lựa chọn. Mục đích là phát hiện chỗ giải thích chưa đủ và kiểm tra khả năng xác minh.

### 12.1. Câu hỏi phản biện cho ba trụ cột

**Độ đúng**
- Nếu đổi grain, kết quả có thay đổi không?
- Nếu loại duplicate, KPI có đổi không?
- Mẫu số có đúng đối tượng cần ra quyết định không?
- Có thể tạo một ví dụ nhỏ để kiểm tra công thức không?
- Kết luận nào sẽ không còn đúng nếu một giả định bị vi phạm?

**Khả năng tái lập**
- Reviewer có thể chạy từ thư mục mới không?
- Có cần file hoặc credential không được cung cấp?
- Output có được tạo từ code hiện tại không?
- Dữ liệu có snapshot/version không?
- Test có phát hiện lỗi metric trọng tâm không?

**Tính khả thi**
- Ai có quyền quyết định?
- Hành động có thể bắt đầu bằng bước nhỏ nào?
- Nguồn lực và phụ thuộc đã được xác nhận chưa?
- KPI và guardrail có thể đo trong thời gian phù hợp không?
- Nếu không đạt kết quả hoặc phát sinh rủi ro, ai dừng và rollback?

## 13. Cách cải thiện điểm mà không làm đẹp hồ sơ giả tạo

Ưu tiên sửa những điểm có thể thay đổi kết luận hoặc làm người khác không thể xác minh.

Thứ tự gợi ý:

1. Sửa quyền dữ liệu và mọi rủi ro công bố.
2. Sửa metric, grain, mẫu số và phép tính.
3. Sửa lỗi phương pháp hoặc kết luận vượt quá bằng chứng.
4. Bổ sung snapshot, version, dependency và lệnh chạy.
5. Thêm test cho KPI và output trọng tâm.
6. Làm rõ owner, nguồn lực, KPI, guardrail và trigger.
7. Sau cùng mới cải thiện layout, hình ảnh và câu chữ.

Không nên tăng điểm bằng cách:

- xóa những kết quả không thuận lợi;
- chỉ chọn một khoảng thời gian đẹp;
- bỏ qua phân khúc có kết quả xấu;
- thay đổi metric sau khi thấy kết quả mà không ghi nhận;
- ghi một owner hoặc estimate chưa được xác nhận;
- trình bày kịch bản như kết quả thực tế;
- thêm biểu đồ không giúp trả lời câu hỏi.

Nếu một phân tích cho kết quả “không có khác biệt rõ”, đó vẫn có thể là một case study tốt nếu quy trình đúng và quyết định được hỗ trợ trung thực.

## 14. Mẫu báo cáo tự đánh giá

Dùng mẫu dưới đây cho từng dự án:

```markdown
# Portfolio self-review: [Tên dự án]

## 1. Phiên bản đánh giá
- Ngày đánh giá:
- Commit/version:
- Data snapshot:
- Reviewer:

## 2. Quyết định và phạm vi
- Người dùng kết quả:
- Quyết định:
- Grain:
- KPI chính:
- Thời gian và filter:

## 3. Độ đúng
- Data quality checks:
- Metric reconciliation:
- Phương pháp và giả định:
- Bias/uncertainty:
- Các claim được hỗ trợ:
- Các claim chưa được hỗ trợ:

## 4. Khả năng tái lập
- Nguồn và phiên bản dữ liệu:
- Môi trường:
- Lệnh chạy:
- Test:
- Output đối chiếu:
- Giới hạn tái lập:

## 5. Tính khả thi của khuyến nghị
- Hành động:
- Owner đã xác nhận:
- Nguồn lực/phụ thuộc:
- KPI/guardrail:
- Rủi ro:
- Trigger/rollback:
- Điều kiện cần xác nhận:

## 6. Điểm rubric
- Correctness:
- Reproducibility:
- Feasibility:
- Tổng điểm:
- Điều kiện chặn:

## 7. Issue và kế hoạch sửa
| ID | Mức độ | Hành động | Owner | Hạn | Bằng chứng đóng |
|---|---|---|---|---|---|

## 8. Trạng thái
- [ ] Chưa sẵn sàng
- [ ] Cần sửa lớn
- [ ] Cần sửa nhỏ
- [ ] Sẵn sàng review
- [ ] Đã được reviewer xác nhận
```

Không đánh dấu “đã được reviewer xác nhận” nếu chỉ tự đánh giá. Ghi riêng kết quả self-review và independent review.

## 15. Checklist trước khi công bố

### Độ đúng
- [ ] Quyết định và câu hỏi phân tích được nêu rõ.
- [ ] Grain, tử số, mẫu số, thời gian và filter được định nghĩa.
- [ ] Nguồn dữ liệu và data quality checks được mô tả.
- [ ] Các phép tính trọng tâm được đối soát.
- [ ] Phương pháp phù hợp với câu hỏi.
- [ ] Giả định, bias và mức bất định được trình bày.
- [ ] Không diễn giải tương quan thành nhân quả.
- [ ] Claim trong README khớp với bảng và biểu đồ.

### Khả năng tái lập
- [ ] Nguồn/snapshot/schema có phiên bản hoặc cách truy xuất rõ.
- [ ] Code và dependency được lưu.
- [ ] Seed, config, timezone và filters được ghi.
- [ ] Có hướng dẫn chạy từ đầu.
- [ ] Có test hoặc kiểm tra output trọng tâm.
- [ ] Người khác có thể hiểu output được tạo từ bước nào.
- [ ] Dữ liệu bị hạn chế được xử lý theo quyền truy cập.

### Tính khả thi
- [ ] Khuyến nghị gắn với quyết định cụ thể.
- [ ] Hành động và phạm vi được mô tả.
- [ ] Owner và thời hạn được xác nhận hoặc ghi là pending.
- [ ] Nguồn lực và phụ thuộc được đánh giá.
- [ ] KPI và guardrail có định nghĩa.
- [ ] Rủi ro, trigger, dừng và rollback được xem xét.
- [ ] Không trình bày ý tưởng thành kế hoạch đã duyệt.

### Tính trung thực và công bố
- [ ] Phần việc cá nhân được phân biệt với phần việc nhóm.
- [ ] Kết quả giả lập được ghi rõ là giả lập.
- [ ] Không có dữ liệu cá nhân, credentials hoặc tài liệu nội bộ chưa được phép.
- [ ] Giới hạn và các kết quả không thuận lợi không bị che giấu.
- [ ] Self-review không bị trình bày thành xác nhận độc lập.

## 16. Bài tập thực hành

Dùng tình huống giả định ở mục 8: mobile có 2.120 booking confirmed trên 4.000 checkout session; desktop có 1.360 trên 2.000; tổng là 3.480 trên 6.000. Dữ liệu chỉ phục vụ bài tập.

**Bài 1 — Định nghĩa metric.** Viết lại định nghĩa checkout-to-confirmation conversion với grain, tử số, mẫu số và cửa sổ thời gian.

**Bài 2 — Đối soát.** Tính lại tỷ lệ mobile, desktop và tổng. Kiểm tra số theo thiết bị có cộng khớp tổng không.

**Bài 3 — Diễn giải.** Viết một câu kết luận đúng mức bằng chứng và một câu kết luận vượt quá bằng chứng.

**Bài 4 — Data quality.** Nêu năm kiểm tra cần thực hiện trước khi tin bảng funnel.

**Bài 5 — Reproducibility.** Repository có notebook nhưng thiếu snapshot và package lock. Nêu các bước cần làm để người khác chạy lại.

**Bài 6 — Determinism.** Vì sao lưu random seed vẫn chưa đủ để bảo đảm tái lập?

**Bài 7 — Feasibility.** Vì sao “viết lại checkout mobile ngay” chưa phải khuyến nghị đủ khả thi? Nêu tối thiểu năm thông tin cần có.

**Bài 8 — Rubric.** Dùng trọng số ở mục 7 để chấm dự án với điểm: dữ liệu 3, metric 4, phương pháp 2, đối soát 3, snapshot 3, code 3, hướng dẫn 2, test 3, decision 4, owner 3, resources 2, KPI 3, risk 2.

**Bài 9 — Blocker.** Nếu điểm tổng là 90 nhưng repository vô tình chứa token truy cập, trạng thái công bố nên là gì? Giải thích.

**Bài 10 — Evidence register.** Viết ba claim, bằng chứng tương ứng và cách xác minh.

**Bài 11 — Issue log.** Ghi hai vấn đề có mức độ khác nhau, hành động sửa và bằng chứng đóng.

**Bài 12 — Reviewer độc lập.** Viết hướng dẫn ngắn để một reviewer chưa xem dự án có thể tái tạo một KPI trọng tâm.

**Bài 13 — Recommendation.** Viết lại khuyến nghị checkout theo hướng có bước audit trước, điều kiện thử nghiệm, KPI và guardrail.

**Bài 14 — Self-review.** Viết đoạn 150–200 từ nêu điều dự án làm tốt, giới hạn và ba ưu tiên cải thiện.

## 17. Đáp án tham khảo và ghi nhớ

### 17.1. Đáp án

1. Grain là một session đủ điều kiện đã bắt đầu checkout trong cửa sổ bốn tuần. Tử số là session có booking confirmed sau checkout start; mẫu số là toàn bộ session đủ điều kiện có checkout start. Mỗi session tính một lần.
2. Mobile: \(2120/4000=53\%\). Desktop: \(1360/2000=68\%\). Tổng: \(3480/6000=58\%\). Số lượng: \(4000+2000=6000\), \(2120+1360=3480\), nên khớp.
3. Đúng: “Trong tập session được quan sát, mobile có conversion 53%, thấp hơn desktop 68%.” Quá mức: “Dùng mobile làm conversion giảm 15 điểm phần trăm.”
4. Kiểm tra duplicate session/event; missing event và device; event ordering; cùng time window/timezone; filter/bot/internal traffic; session đổi device; tổng theo nhóm khớp tổng chung.
5. Ghi snapshot ID hoặc query as-of; lưu schema và data dictionary; khóa package versions; đưa bước setup vào script; cung cấp lệnh chạy sạch; thêm test đối chiếu row count và KPI.
6. Vì dữ liệu, code, dependency, thuật toán, cấu hình, thứ tự xử lý và nguồn live cũng có thể thay đổi. Seed chỉ kiểm soát một nguồn ngẫu nhiên.
7. Thiếu lỗi cụ thể, owner, estimate, phụ thuộc, KPI, guardrail, rủi ro, thời gian và bằng chứng nguyên nhân. Cần audit trước rồi mới quyết định thử nghiệm/triển khai.
8. Theo rubric: correctness 30/40; reproducibility 20,5/30; feasibility 21/30; tổng 71,5/100. Cần xử lý blockers riêng nếu có.
9. BLOCKED, không công bố. Token là bí mật truy cập; cần thu hồi/rotate, xóa khỏi lịch sử phù hợp, kiểm tra quyền truy cập và xác minh repository sạch trước khi xem xét lại.
10. Ví dụ: “Mobile conversion 53%” — query và metric definition, tính lại 2.120/4.000. “Desktop conversion 68%” — query và tính lại 1.360/2.000. “Mobile thấp hơn desktop 15 điểm phần trăm” — bảng cùng cửa sổ và phép trừ hai tỷ lệ.
11. Ví dụ Q-01 thiếu snapshot ID, mức cao, bổ sung snapshot và reviewer chạy lại; Q-02 notebook cần cell thủ công, mức trung bình, chuyển setup thành script và chạy từ kernel sạch.
12. README nêu môi trường, snapshot, lệnh chạy và output. Reviewer cài môi trường sạch, chạy validation, chạy query funnel, kiểm tra grain và tự tính 2.120/4.000; ghi lại phiên bản và khác biệt.
13. Audit tracking và payment error trước; nếu chênh lệch còn tồn tại sau xác nhận dữ liệu, đề xuất thử nghiệm ngẫu nhiên với primary metric checkout-to-confirmation và guardrail payment errors/cancellation; chỉ mở rộng khi kết quả và nguồn lực được xác nhận.
14. Đoạn tự review tốt nêu claim có bằng chứng, nói rõ giới hạn quan sát, nhận diện khoảng trống tái lập và đưa ra ba hành động có thể kiểm tra; không tự nhận tác động chưa đo.

### 17.2. Ghi nhớ

- Độ đúng bao gồm dữ liệu, metric, phép tính, phương pháp và diễn giải.
- Khả năng tái lập cần nguồn/snapshot, code, môi trường, config, seed, hướng dẫn và kiểm tra output.
- Khuyến nghị khả thi cần hành động, owner, nguồn lực, phụ thuộc, KPI, guardrail và trigger.
- Rubric giúp ưu tiên cải thiện; điều kiện chặn vẫn có quyền phủ quyết điểm tổng.
- Mỗi claim nên có bằng chứng và cách xác minh.
- Sửa lỗi ảnh hưởng kết luận trước khi chỉnh hình thức.
- Tách self-review khỏi independent review.
- Nói rõ điều đã quan sát, điều đang ước lượng và điều chưa được xác nhận.
- Chỉ công bố portfolio khi quyền dữ liệu và tính trung thực được bảo đảm.

