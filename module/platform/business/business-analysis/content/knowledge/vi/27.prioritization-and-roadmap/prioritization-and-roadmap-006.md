# Cắt lát phạm vi theo kết quả có thể kiểm chứng

Một kế hoạch có thể hoàn thành màn hình, cơ sở dữ liệu và API nhưng chưa cho người dùng thực hiện trọn một nhiệm vụ. Ngược lại, một phần nhỏ của quy trình có thể tạo kết quả hữu ích nếu nó đi qua đủ dữ liệu, quy tắc, tác động và bằng chứng cần thiết trong phạm vi đã xác định.

Cắt lát phạm vi là tìm những phần đủ nhỏ để thực hiện, học hỏi và kiểm chứng, nhưng đủ hoàn chỉnh để nói rõ kết quả nào đã đạt. Nó không có nghĩa bỏ điều kiện nghiệp vụ khó, chỉ trình diễn trường hợp thuận lợi hoặc gọi một chức năng chưa được tích hợp là giải pháp đã hoàn thành.

Trong Business Analysis, BA giúp giữ liên kết giữa mục tiêu, quy trình, quyết định, dữ liệu và ca nghiệm thu của từng lát. Bài dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Các mã lát, kênh tiếp nhận, thành phần và dữ liệu thực hành bổ sung là giả định học tập; không khẳng định kiến trúc hay quyết định triển khai của một tổ chức thật.

## 1. Bắt đầu bằng một kết quả có thể quan sát

Một lát phạm vi cần trả lời:

| Câu hỏi | Điều cần mô tả |
|---|---|
| Ai hoặc bước nào sử dụng? | Người dùng, vai trò hoặc thành phần nhận kết quả |
| Khởi đầu bằng gì? | Dữ liệu, hành động hoặc sự kiện có nghĩa rõ |
| Kết thúc ở đâu? | Một kết quả hoặc tác động có thể kiểm tra |
| Trong phạm vi nào? | Kênh, đối tượng, nhóm dữ liệu và điều kiện |
| Quy tắc nào phải giữ? | Điều kiện bắt buộc của nhiệm vụ đã nhận |
| Bằng chứng là gì? | Đầu vào, đầu ra, tác động và dữ liệu đối soát |
| Giới hạn là gì? | Điều chưa được bao phủ và đường xử lý tiếp đã được xác định |

“Xong bảng dữ liệu” là kết quả của một phần việc kỹ thuật. Nó có thể cần thiết nhưng chưa chứng minh một nhiệm vụ nghiệp vụ đã thực hiện được.

Một phát biểu có thể kiểm chứng hơn:

> Với một kênh tiếp nhận đã xác định trong môi trường thử, phiếu được kiểm tra tiền, tình trạng chứng từ và cấp duyệt theo quy tắc; kết quả được áp dụng đúng vào công việc mô phỏng, có bằng chứng thứ tự và định danh để đối soát.

Đây là một phạm vi thử học tập, chưa phải tuyên bố đã có hệ thống chạy thật hoặc đã được phép đưa vào vận hành.

### Kết quả nhỏ khác với phần việc nhỏ

Có thể cần các công việc màn hình, dữ liệu, quyết định và tích hợp để tạo một kết quả nhỏ. Chúng có thể được giao riêng, nhưng đều thuộc một lát nghiệm thu nếu không có kết quả độc lập có ích.

Ngược lại, một công cụ chỉ giúp kiểm tra tiền có thể là một năng lực độc lập nếu được mô tả đúng là kiểm tra sơ bộ, có người sử dụng và điểm kết thúc rõ. Nó chưa đáp ứng toàn bộ nhu cầu duyệt phiếu và không được gọi là đã chọn cấp đúng.

Điều quan trọng là giữ đúng tên và giới hạn của điều đã hoàn thành, thay vì cấm mọi phần việc hỗ trợ hoặc coi mọi phần nhỏ là một lát nghiệp vụ hoàn chỉnh.

## 2. Giữ nguyên nghĩa vụ khi thu hẹp phạm vi

Quy tắc đã xác nhận:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mục tiêu giảm, danh sách chứng từ hoặc cơ chế ủy quyền được cung cấp.

Một lát nhận trách nhiệm định tuyến phải giữ R1–R4 cho miền đã nhận. Không được dùng nhãn “phiên bản đầu” để:

- Chọn cấp cho tiền 0, âm hoặc có phần lẻ.
- Chọn cấp trước rồi mới trả phiếu thiếu chứng từ.
- Giao trưởng bộ phận ở đúng 20 triệu khi phiếu đủ điều kiện.
- Mặc định một cấp cho trạng thái dữ liệu chưa xác minh.
- Xóa cấp lần đầu sau sửa khiến chỉ số không còn đúng nghĩa.

Có thể thu hẹp kênh hoặc nhóm người dùng, nhưng cần xác định rõ ranh giới và chứng minh những đối tượng ngoài lát không đi vào một luồng sai.

### Ngoài phạm vi không phải một đáp án nghiệp vụ tùy ý

Nếu lát chỉ nhận một kênh đã được xác định, kênh khác cần tiếp tục dùng một cơ chế được xác nhận phù hợp hoặc chưa được đưa vào phạm vi áp dụng mới. Không tự đặt “ngoài lát thì trưởng bộ phận xử lý” vì đề chưa có quy tắc đó.

Nếu muốn giới hạn số tiền, cần kiểm tra cách nhận diện và đưa trường hợp ngoài miền về đường xử lý đã được xác nhận. Việc nhận diện vẫn phải tôn trọng kiểm tra tiền và chứng từ. Không chỉ đặt một bộ lọc số tiền để bỏ qua các nghĩa vụ.

Khi chưa có đường xử lý phù hợp cho phần ngoài phạm vi, có thể vẫn thực hiện phép thử trên dữ liệu giả lập để học hỏi, nhưng chưa có căn cứ coi lát sẵn sàng vận hành.

### Không đặt chính sách cho phần chưa rõ

“Số tiền hợp lệ, nguồn chứng từ chưa xác minh được” khác với đã xác nhận thiếu. Cần làm rõ hợp đồng cho trạng thái này trước khi dùng nó làm ca đạt/không đạt hoàn chỉnh.

Có thể đề xuất một trạng thái chờ xác minh và cách chuyển người, nhưng đó là thiết kế cần được xác nhận. Bài không tự đặt quyền xử lý hay thời hạn cho trường hợp chưa biết.

## 3. Phân biệt lát theo kết quả với chia theo tầng kỹ thuật

| Cách chia | Phần hoàn thành | Giới hạn bằng chứng |
|---|---|---|
| Chia theo tầng: giao diện | Có màn hình nhập | Chưa biết dữ liệu có được kiểm tra và áp dụng đúng không |
| Chia theo tầng: dữ liệu | Có nơi lưu phiếu | Chưa biết quyết định và công việc thực tế có đúng không |
| Chia theo tầng: quyết định | Có kết quả mô hình trên đầu vào chuẩn | Chưa chứng minh nguồn dữ liệu, ánh xạ và tác động |
| Chia theo tầng: tích hợp | Có kết nối giữa thành phần | Kết nối thành công chưa chứng minh cùng nghĩa |
| Lát theo kết quả giới hạn | Một nhiệm vụ được thực hiện từ đầu vào đến kết quả và đối soát | Có thể xác nhận nhiệm vụ trong phạm vi; vẫn giữ giới hạn môi trường/kênh |

Chia theo tầng vẫn có ích để tổ chức kỹ thuật hoặc tạo năng lực. Vấn đề xuất hiện khi những phần đó được cộng thành tỷ lệ hoàn thành rồi suy ra người dùng đã nhận kết quả.

Cần hai mức theo dõi:

1. Công việc thành phần đã làm đến đâu.
2. Kết quả của lát đã được kiểm chứng đến đâu.

Một lát có thể có mọi công việc “xong” nhưng vẫn chưa đạt do ánh xạ sai. Khi đó không sửa nhãn nghiệm thu cho phù hợp báo cáo; cần giữ sai lệch và xử lý.

### Phép thử học hỏi khác với lát sử dụng

Một phép thử mô hình với đầu vào giả lập có thể trả lời “biểu thức và ngưỡng có thể thực hiện đúng không?”. Nó có giá trị học hỏi nhưng chưa tạo quy trình có thể dùng từ đầu đến cuối.

Có thể đặt đầu ra của phép thử là bằng chứng và quyết định tiếp theo. Không gọi nó là triển khai hoàn tất hoặc tính số phiếu mô phỏng như giá trị vận hành đã đạt.


## 4. Chọn chiều cắt mà vẫn giữ một kết quả đầy đủ

Có thể xem các chiều sau, tùy nhu cầu và bằng chứng:

| Chiều giới hạn | Ví dụ giả lập | Điều cần bảo vệ |
|---|---|---|
| Kênh | Bắt đầu với một kênh tiếp nhận đã xác định | Mọi phiếu đi qua kênh đó đều được kiểm tra đúng; phần ngoài kênh có ranh giới rõ |
| Nhóm sử dụng | Một nhóm đại diện trong phạm vi được xác nhận | Không tự đổi thẩm quyền hoặc quy tắc giữa các nhóm |
| Dữ liệu/lượt xử lý | Tập dữ liệu thử hoặc tập phiếu được chọn theo cơ chế đã thống nhất | Không chỉ chọn ca thuận lợi rồi suy rộng |
| Nhiệm vụ | Thực hiện trọn một nhiệm vụ có kết quả độc lập | Không đặt tên nhiệm vụ rộng hơn điều thật sự đạt |
| Mức tích hợp | Mô phỏng trước, tích hợp rồi quan sát giới hạn | Công bố loại bằng chứng và giới hạn từng bước |
| Bề rộng chức năng | Giữ ít cách thao tác nhưng đúng quy tắc | Không bỏ kiểm soát chỉ vì giao diện đơn giản |

Không bắt buộc dùng một chiều duy nhất. Tuy nhiên, càng kết hợp nhiều giới hạn càng cần mô tả rõ để người đọc biết đối tượng nào thật sự thuộc lát.

### Một chiều cắt kém: chỉ làm các ca thuận lợi

“Lát đầu xử lý phiếu đủ chứng từ, số tiền đẹp; các trường hợp khác làm sau” không đủ nếu hệ thống vẫn có thể nhận trường hợp khác và xử lý sai.

Có thể dùng ca thuận lợi để khởi đầu phép thử, nhưng trước khi nhận trách nhiệm vận hành cần cách phân biệt đầu vào, đáp ứng các nhánh có thể đến và giữ ranh giới với phần chưa nhận. Không được tự làm tròn tiền hoặc chọn cấp mặc định cho đầu vào ngoài mong đợi.

### Một chiều cắt cần thận trọng: chỉ theo bước quy trình

Tách “nhận phiếu”, “chọn cấp”, “tạo công việc” có thể tạo ba phần chưa đem lại kết quả hoàn chỉnh nếu không có nơi dùng đầu ra độc lập.

Nếu việc “kiểm tra sơ bộ” thật sự hữu ích như một năng lực riêng, ghi rõ người dùng, kết quả và trách nhiệm tiếp theo. Đừng để một kết quả “tiền hợp lệ” bị hiểu là “phiếu đã đủ điều kiện phân cấp” vì còn điều kiện chứng từ.

### Cắt theo kết quả nhưng vẫn cần nền tảng

Một thành phần dùng chung, dữ liệu định danh hoặc môi trường thử có thể là công việc mở đường. Ghi nó là phần hỗ trợ với câu hỏi/kết quả rõ, liên kết đến lát cần dùng.

Không gọi mọi công việc nền tảng là lát nghiệp vụ, cũng không bỏ chúng khỏi công sức chỉ vì chúng không trực tiếp xuất hiện trên màn hình.

## 5. Viết thẻ lát phạm vi

Một mẫu có thể dùng:

```text
Mã và tên lát:
Người/bước nhận giá trị:
Kết quả cần đạt:
Điểm bắt đầu và kết thúc:
Kênh, đối tượng và dữ liệu được nhận:
Ngoài phạm vi và đường xử lý đã được xác nhận:
Quy tắc/ràng buộc phải giữ:
Dữ kiện đã xác minh:
Giả định và điểm chưa biết:
Thành phần/nhóm liên quan:
Tác động được tạo và nơi chịu trách nhiệm:
Ca nghiệm thu và bằng chứng:
Dữ liệu đo cần thu từ đầu:
Phụ thuộc và công việc mở đường:
Điều kiện đủ để thử / đủ để sử dụng:
Điều kiện dừng, sửa hoặc mở rộng:
Trách nhiệm cần dự án xác nhận:
```

Không phải mọi trường đều có dữ kiện ngay. Ghi chưa biết và bước làm rõ thay vì tự tạo người phê duyệt, danh sách chứng từ hoặc mốc thời gian.

### Ví dụ một thẻ lát giả lập

**Tên:** một kênh tiếp nhận đến công việc duyệt đúng cấp, trong môi trường tích hợp thử.

**Kết quả:** từ dữ liệu phiếu có số tiền theo đồng và tình trạng chứng từ đã xác minh, hệ thống trả đúng nhánh hoặc tạo công việc mô phỏng đúng cấp theo R1–R4, có liên kết bằng chứng.

**Trong phạm vi:** một kênh giả định K1, các nhánh tiền không hợp lệ, thiếu chứng từ, dưới và từ ngưỡng; kết quả thô, công việc mô phỏng và dữ liệu theo dõi cần thiết.

**Ngoài phạm vi:** áp dụng thật, kênh khác, xác định danh sách chứng từ thực tế hoặc thay thẩm quyền. Không có tác động vận hành thật được tạo chỉ để hoàn thành phép thử.

**Phụ thuộc:** hợp đồng dữ liệu và ánh xạ K1, bộ cung cấp trạng thái đủ/thiếu, cách truy kết quả/công việc, quyền truy cập môi trường.

**Điều kiện công nhận:** đối chiếu bộ ca đã chốt, đủ dấu vết cho thứ tự, đúng công việc theo định danh, giữ phiên bản và giới hạn.

Lát này có thể tạo bằng chứng tích hợp có ích. Nó chưa được gọi là đã tạo giá trị vận hành hoặc sẵn sàng nhận phiếu thật.

### Một yêu cầu riêng cho phần chưa biết

Nếu K1 có thể đưa đến trạng thái chứng từ chưa xác minh, phải làm rõ hợp đồng xử lý trước bước áp dụng tương ứng. Không chỉ dùng bộ giả lập đủ/thiếu để tuyên bố đã bao phủ mọi trạng thái nguồn.

Có thể vẫn chạy các ca đã có đáp án, giữ ca chưa đủ cơ sở ở trạng thái chờ làm rõ. Không tự tính ca đó là đạt.

## 6. Thiết kế bằng chứng cùng lúc với lát

Một lát theo kết quả cần bằng chứng ở các điểm có thể làm thay đổi nghĩa:

| Điểm | Cần quan sát |
|---|---|
| Đầu vào | Giá trị thô, đơn vị, trạng thái và định danh |
| Sau ánh xạ | Giá trị thật sự đi vào quyết định |
| Quyết định | Kết quả thô, phiên bản, điều kiện có liên quan |
| Thứ tự | Tiền trước, chứng từ trước chọn cấp khi áp dụng |
| Tác động | Công việc đã tạo, cấp thực tế, có lặp hay không |
| Theo dõi | Mốc giao, bắt đầu, sửa cấp và nhóm dữ liệu chưa rõ |

Kết quả cuối không thay được dấu vết nếu nghĩa vụ liên quan thứ tự. Với 25 triệu, thiếu chứng từ, cần chứng minh chưa chọn giám đốc và chưa tạo công việc trước trả lại. Chọn rồi hủy vẫn chưa tuân thủ R2.

Không nhất thiết cần cùng một định dạng nhật ký cho mọi cách triển khai. Điều cần giống nhau là câu hỏi và mức đủ của bằng chứng.

### Tối thiểu để học không phải tối thiểu để khẳng định sẵn sàng

Một phép thử có thể dùng dữ liệu đã chuẩn hóa để kiểm tra bảng quyết định. Để chứng minh luồng tích hợp, cần kiểm tra bộ chuyển đổi và tác động. Để dùng trong vận hành, còn cần trách nhiệm, dữ liệu thật, giới hạn nguồn, hỗ trợ và các điều kiện tương ứng.

Hồ sơ phải nêu đang ở bước nào. Không cộng nhiều bằng chứng hẹp rồi gọi là bằng chứng toàn bộ nếu có khoảng trống giữa chúng.

### Giữ ca không thuận lợi trong phạm vi

Bộ ca cốt lõi của lát định tuyến nên có:

| Tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng ở tiền; chưa chọn cấp |
| 0 | Đủ | Dừng ở tiền; chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì tiền không nguyên; chưa chọn cấp |
| 19.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |
| 25.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |

Đây là ca dự kiến, chưa phải kết quả chạy và chưa bao phủ mọi hợp đồng dữ liệu. Với số phần lẻ trong JSON, dùng dấu chấm; không đưa dấu phân cách hàng nghìn vào giá trị số.

Một ca ở mỗi nhánh chưa đủ chứng minh mọi điều kiện. Các giá trị quanh 20 triệu và tổ hợp tiền sai/thiếu chứng từ giúp phát hiện những lỗi không thấy ở ví dụ thuận lợi.

## 7. Liên kết các lát bằng điều kiện vào và ra

Không chỉ xếp lát 1, 2, 3 lên một dòng thời gian. Cần biết lát sau đang dựa vào bằng chứng hoặc năng lực nào.

Một lộ trình khám phá giả lập có thể gồm:

| Phần | Kết quả có thể kiểm tra | Giới hạn |
|---|---|---|
| Phép thử quy tắc | R1–R4 được biểu diễn và đối chiếu trên đầu vào chuẩn | Chưa chứng minh dữ liệu nguồn và công việc |
| Lát tích hợp K1 | Một kênh đi từ nhận dữ liệu đến kết quả/công việc mô phỏng, giữ bằng chứng | Chưa phải áp dụng thật hoặc mọi kênh |
| Phạm vi sử dụng giới hạn đã được xác nhận | Một nhóm/kênh được đưa vào cơ chế vận hành phù hợp và được quan sát | Cần đủ điều kiện và quyền thực tế; không tự mặc định được phép |
| Mở rộng kênh/nhóm | Năng lực bổ sung đáp ứng cùng nghĩa vụ và dữ liệu | Không suy rộng kết quả K1 cho kênh khác |

Các dòng không phải cam kết phải có đúng bốn giai đoạn hay một lịch cụ thể. Có thể kết hợp hoạt động nếu đủ căn cứ; vẫn giữ câu hỏi và bằng chứng từng nghĩa vụ.

### Điều kiện ra phải là kết quả, không chỉ hoạt động

“Đã tổ chức trình diễn” chưa nói lát đạt. “Đã chạy bộ ca nhưng còn ca sai tiền phần lẻ” nghĩa nghĩa vụ chưa được đáp ứng.

Có thể ghi:

```text
Đủ điều kiện để tiếp tục thử tích hợp khi:
  quy tắc và hợp đồng đầu vào đã rõ cho phạm vi thử,
  có bản có thể đánh giá cùng bộ ca,
  môi trường và bằng chứng đủ để đối soát.

Chưa đủ điều kiện để áp dụng nếu:
  còn nghĩa vụ bắt buộc chưa chứng minh,
  phần ngoài phạm vi không có ranh giới xử lý phù hợp,
  tác động và trách nhiệm vận hành còn chưa xác định.
```

Đây là cách mô tả điều kiện cho bài học, không tự tạo quy trình phê duyệt của tổ chức. Người có quyền và các điều kiện áp dụng thực tế cần được xác nhận.


## 8. Giữ khả năng đo từ lát đầu có liên quan

Một bảng theo dõi có thể được hoàn thiện từng phần. Nhưng những dữ kiện không được ghi lúc xử lý có thể không thể dựng lại về sau.

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Cần giữ cấp đầu và dữ kiện tương ứng dù sau đó sửa. Nếu chỉ lưu cấp hiện tại rồi để báo cáo cho lát sau, sai lệch ban đầu có thể biến mất.

Báo riêng phiếu đủ điều kiện chưa rõ cấp và vi phạm chọn cấp khi tiền sai/thiếu chứng từ. Không đưa tùy tiện vào mẫu số trên, cũng không bỏ qua nhóm vi phạm. Không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi.

### Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu xử lý
    - lúc giao lần đầu.
```

Cần phân biệt khoảng đã hoàn tất, tuổi chờ đang mở đã xác nhận tại mốc chốt và nguồn bắt đầu chưa xác minh. Thiếu mốc không có nghĩa 0 hoặc chắc chắn chưa bắt đầu.

Chờ ở người nhận sai cấp khác thời gian đến người có đúng thẩm quyền sau sửa. Muốn đo chỉ số sau cần thêm mốc liên quan. Chưa có SLA thì không kết luận đạt hoặc vi phạm SLA.

Một lát báo cáo có thể ban đầu chỉ xuất một bảng đối soát có đủ nghĩa. Không nhất thiết phải có nhiều biểu đồ. Nhưng phải giữ nguồn, định danh, ngày/múi giờ và trạng thái dữ liệu đúng.

### Đo kết quả lát không chỉ đo số việc đã xong

Có thể theo dõi:

- Kết quả nào đã được xác nhận trong phạm vi.
- Ca nào chưa phù hợp hoặc chưa đủ bằng chứng.
- Giả định nào được hỗ trợ/bác bỏ.
- Thành phần nào còn chưa được tích hợp.
- Dữ liệu đo có đủ và có nguồn đối soát không.
- Điều kiện nào còn chặn mở rộng.

Không tự dùng số lượng lát hoàn thành làm mức giá trị. Một lát tạo bằng chứng để bỏ một cách thiết kế sai có thể hữu ích hơn nhiều phần giao diện chưa dùng được.

## 9. Thực hành: sửa kế hoạch chia phạm vi đang thiếu kết quả

### 9.1. Kế hoạch giả lập cần xem lại

Giả định có kênh nhập K1 và một kênh K2 cần xem xét ở phạm vi sau. Đây là cấu trúc học tập, không phải kiến trúc đã khảo sát. Đề không cung cấp cơ chế hiện tại của K2 hoặc quyền áp dụng thật.

| Đợt dự kiến | Kế hoạch đang được đề nghị |
|---|---|
| P1 | Hoàn thành màn hình K1 và bảng lưu phiếu; gọi là xong một nửa quy trình |
| P2 | Cho mọi phiếu dưới 20 triệu vào trưởng bộ phận trước; kiểm tra chứng từ và tiền phần lẻ làm sau |
| P3 | Thêm giám đốc cho số tiền lớn hơn 20 triệu; đúng 20 triệu chưa được mô tả |
| P4 | Cuối cùng mới làm kiểm tra đầu vào, lịch sử và dữ liệu báo cáo |
| P5 | Mở K2 bằng cùng cấu hình, không thử lại vì K1 đã chạy được |

Đây là một kế hoạch cố ý có vấn đề để thực hành. Chưa có lịch, công sức hoặc quyết định áp dụng thật.

### 9.2. Kết quả quan sát giả lập của một bản thử

Không coi đây là kết quả chạy engine thật. Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00.

| Phiếu | Tiền, đồng | Chứng từ | Hành vi đầu tiên | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| L01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:10 |
| L02 | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| L03 | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:40 |
| L04 | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| L05 | 19.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| L06 | 25.000.000 | Thiếu | Chọn giám đốc và tạo công việc trước, sau đó trả lại bổ sung | — | — |
| L07 | 0 | Thiếu | Kiểm tra chứng từ trước rồi trả lại; chưa chọn cấp | — | — |
| L08 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Số tiền, trạng thái chứng từ và hành vi được nêu đã xác minh trong tình huống.
- L01–L05 kiểm tra tiền và chứng từ trước chọn cấp, nhưng L02 sai ngưỡng.
- Cấp đầu L05 đã rõ dù mốc bắt đầu chưa rõ.
- L06 và L08 đã thực sự tạo công việc, không chỉ hiển thị mã tạm.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa L02 hoặc phê duyệt cuối.
- Không có SLA, mục tiêu thời gian, công sức thực hiện hay số liệu toàn kỳ.
- Dấu gạch không có nghĩa chờ bằng 0.

### 9.3. Nhiệm vụ

1. Chỉ ra P1–P5 đang chia theo phần việc hay kết quả, và những nghĩa vụ nào bị bỏ lại.
2. Viết lại một lát K1 có đầu vào, điểm kết thúc, quy tắc, bằng chứng và giới hạn.
3. Tạo ít nhất một lát hoặc phần việc mở đường tiếp theo, làm rõ quan hệ với K1 và K2.
4. Thiết kế điều kiện công nhận kết quả, bao gồm ca sai tiền, thiếu chứng từ và tại ngưỡng.
5. Giải thích vì sao chưa được công nhận lát định tuyến phù hợp từ bảng L01–L08.
6. Tính chỉ số từ dữ liệu đã xác minh và nêu phần phải giữ từ đầu.
7. Viết điều kiện mở rộng và cách xử lý phần ngoài phạm vi mà không tự đặt cấp duyệt mặc định.

## 10. Tự đối chiếu: từ phần việc sang lát có kết quả

### 10.1. Vấn đề của kế hoạch ban đầu

| Đợt | Vấn đề | Cách sửa hướng tiếp cận |
|---|---|---|
| P1 | Màn hình và bảng lưu là phần việc; “một nửa” chưa có cơ sở về giá trị hoặc nghĩa vụ | Liên kết chúng với một kết quả thử trọn luồng; báo riêng tiến độ phần việc |
| P2 | Dùng ngưỡng trước điều kiện, bỏ số nguyên và chứng từ | Không đưa vào nhận trách nhiệm định tuyến khi chưa giữ R1–R2 |
| P3 | Bỏ điểm bằng 20 triệu; trường hợp cần thiết chưa có đáp án | Dùng R4: từ 20 triệu, sau đủ điều kiện, là giám đốc |
| P4 | Trì hoãn kiểm soát bắt buộc và có thể mất lịch sử cần đo | Giữ điều kiện/dữ kiện thiết yếu cùng lát đầu có tác động; có thể hoàn thiện cách trình bày báo cáo sau |
| P5 | Suy rộng từ K1 sang K2 mà chưa thử ánh xạ và đường vào | Xác định phạm vi K2, hợp đồng và ca chung trước mở rộng |

P2 có thể là một bước viết mã hoặc một bản mô phỏng chưa hoàn chỉnh, nhưng không được coi là lát sử dụng đúng quy trình. Giới hạn thời gian hoặc công sức không làm bỏ R1–R4 trở thành phù hợp.

### 10.2. Ví dụ thiết kế lại lát K1

**Mã:** SL-K1.

**Người/bước nhận kết quả:** người thử và hệ thống công việc mô phỏng trong môi trường tích hợp.

**Điểm bắt đầu:** một phiếu đến qua K1, số tiền theo đồng và tình trạng chứng từ đủ/thiếu được bộ dữ liệu xác minh.

**Điểm kết thúc:** tiền sai bị dừng; tiền hợp lệ nhưng thiếu chứng từ được trả trước chọn cấp; phiếu đủ điều kiện có công việc mô phỏng đúng trưởng bộ phận/giám đốc, với bằng chứng.

**Phạm vi bắt buộc:** R1–R4, điểm bằng 20 triệu, ánh xạ công việc và lịch sử cần đo. Không chỉ nhận ca thuận lợi.

**Bằng chứng:** dữ liệu thô và sau chuyển đổi, phiên bản, kết quả thô, dấu vết thứ tự, mã công việc và cấp thực tế; nguồn dữ liệu mốc.

**Ngoài phạm vi:** tác động thật, K2, thay quy tắc/thẩm quyền hoặc xác định danh sách chứng từ thật. Chưa tuyên bố trạng thái chưa xác minh đã được giải quyết.

**Điều kiện còn chờ:** hợp đồng cho trạng thái chứng từ chưa biết nếu có thể đến; quyền áp dụng; trách nhiệm vận hành; cách giới hạn và xử lý phần ngoài phạm vi.

Đây là lát tích hợp thử, có kết quả chứng minh được nhưng chưa là chấp thuận vận hành. Có thể thiết kế phạm vi sử dụng phù hợp sau khi các điều kiện tương ứng được xác nhận.

### 10.3. Phần mở đường và lát tiếp theo

Một phần mở đường có thể là kiểm tra hợp đồng dữ liệu K2:

```text
Câu hỏi:
  K2 cung cấp số tiền, đơn vị, trạng thái chứng từ
  và định danh như thế nào?

Đầu ra:
  bảng ánh xạ đã đối soát, điểm chưa rõ,
  ca thử và điều kiện cần xác nhận.

Giới hạn:
  chưa chọn cấp hoặc tạo công việc thật từ K2.
```

Sau khi đủ căn cứ, một lát SL-K2 có thể nhận cùng nhiệm vụ đầu-cuối cho kênh K2 và giữ toàn bộ R1–R4. Không chỉ thêm kết nối rồi coi là xong.

Một lát báo cáo có thể dựng bảng đối soát từ lịch sử đã được thu ở SL-K1: đúng cấp đầu, các khoảng chờ hoàn tất, tuổi chờ mở đã xác nhận và nguồn chưa rõ. Nó có kết quả độc lập đối với người theo dõi. Nó không được dùng để hợp thức hóa việc SL-K1 đã không ghi dữ kiện ban đầu.

Có thể thay thứ tự hoặc gộp phần nếu phụ thuộc và năng lực cho phép. Điều cần giữ là mỗi kết luận nghiệm thu có phạm vi và bằng chứng, không bắt buộc theo đúng những tên lát minh họa.

### 10.4. Vì sao bản thử chưa đạt nghĩa vụ

| Phiếu | Kết luận |
|---|---|
| L02 | Sai cấp tại đúng 20 triệu dù đủ điều kiện |
| L06 | Chọn cấp và tạo công việc trước trả thiếu chứng từ, vi phạm R2 |
| L07 | Kiểm tra chứng từ trước trong khi tiền 0 phải dừng ở R1 |
| L08 | Tiền có phần lẻ không hợp lệ nhưng vẫn được chọn cấp |

Không gọi bản thử “đạt lát đầu” bằng cách loại bốn ca này sau khi đã thấy lỗi. Có thể sửa phạm vi đề xuất, nhưng phải phân biệt việc thay tiêu chí hợp lệ với việc né bằng chứng không phù hợp.

Cần sửa và chạy lại đúng ca đã để lọt sai sót, đồng thời những ca liên quan có thể bị ảnh hưởng. Không chỉ sửa ảnh phản hồi cuối hoặc kết quả chuẩn hóa mà bỏ công việc thực tế.

### 10.5. Chỉ số có thể tính và giới hạn

Tập mẫu số sai cấp lần đầu là L01–L05: năm phiếu hợp lệ, đủ chứng từ, cấp đầu đã xác minh. L02 là sai cấp trong tập.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.
```

L06–L08 không thuộc mẫu số đủ điều kiện, nhưng các vi phạm điều kiện/thứ tự vẫn phải báo riêng.

Ba khoảng chờ hoàn tất:

```text
L01 = 10 phút.
L02 = 20 phút.
L03 = 30 phút.
Trung bình = 20 phút.
```

L04 có tuổi chờ đang mở được xác nhận 40 phút tại mốc chốt. L05 chưa xác minh nguồn bắt đầu, không gán 0 hoặc tự coi đang mở 30 phút. L05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

Khoảng 20 phút của L02 thuộc người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu. Chưa tính được phê duyệt cuối, SLA hoặc tiền lợi ích. Bộ dữ liệu không có cơ sở suy rộng tỷ lệ ra mọi phiếu.

Những kết quả này cho thấy cần giữ cấp đầu, mốc và trạng thái dữ liệu ngay từ phần có tác động. Có thể để giao diện báo cáo nâng cao cho lát sau, không thể tự tái tạo một lịch sử chưa từng ghi.

### 10.6. Điều kiện mở rộng và phần ngoài lát

Một đề nghị phù hợp:

> Chỉ xem xét mở rộng sau khi phạm vi hiện tại có bằng chứng đúng R1–R4, đúng công việc và dữ liệu đối soát, đồng thời các điều kiện vận hành tương ứng được xác nhận. Với K2, cần thử ánh xạ và các ca chung thay vì kế thừa kết luận K1. Phần chưa được đưa vào lát phải có ranh giới cùng cơ chế phù hợp đã xác nhận; chưa có cơ chế thì chưa coi là sẵn sàng mở áp dụng.

Không tự tạo cấp “tạm duyệt”, tự cho người nhập quyền xác nhận chứng từ hoặc để mọi trường hợp chưa biết vào một nhánh thuận tiện.

Nếu cần dừng hoặc quay lại, xác định cách đối soát công việc đã tạo. Đổi cấu hình không tự xóa tác động đã xảy ra. Quay về một hiện trạng đã biết có lỗi cũng không tự đáp ứng nghĩa vụ.


## 11. Hai ví dụ độc lập về lát nhỏ nhưng không bỏ kiểm soát

### 11.1. Hoàn tiền: một yêu cầu có nhiều lần nhận

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện thành công đúng một lần, tổng hoàn là 500.000 đồng, giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không coi bản gửi lại là yêu cầu mới để được tổng 700.000 đồng.

Một lát “thực hiện hoàn tiền cho một nhóm đơn giới hạn” không nên để kiểm soát bản gửi lại cho phiên bản sau nếu trong phạm vi đó vẫn có thể nhận lại cùng yêu cầu. Cần chỉ rõ nơi nhận diện yêu cầu, nơi tạo tác động và cách đối soát.

Có thể làm phép thử chỉ tính kết quả hoặc dùng bộ giả lập trước. Nhưng ngay khi lát nhận trách nhiệm tạo khoản hoàn, kết quả cần bao gồm đúng bút toán, không lặp tác động và khả năng xác minh trạng thái chưa rõ theo hợp đồng.

Không dùng riêng số tiền làm khóa trùng vì hai yêu cầu độc lập có thể cùng số tiền. Khóa nghiệp vụ, phạm vi duy nhất và cách xử lý cùng khóa khác nội dung phải được xác nhận, không tự đặt như chính sách thật.

Nếu chỉ tạo giao diện gửi yêu cầu, ghi rõ đó là phần việc hoặc nhiệm vụ gửi, không phải đã hoàn thành đúng quy trình hoàn. Phản hồi “đã nhận” chưa chứng minh khoản hoàn đã xảy ra một lần.

Không chạy lặp giao dịch thật để tạo bằng chứng đối chiếu nếu không cần thiết. Bài chỉ thiết kế phép thử học tập, không thực hiện hoặc cấp quyền hủy/bù khoản hoàn.

### 11.2. API giao hàng: nhận một sự kiện khác với giữ đúng trạng thái

Dữ kiện độc lập: sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Một lát tiếp nhận có thể kết thúc ở việc giữ bản nhận thô cùng cặp khóa, nếu có nơi sử dụng đầu ra đó và chưa nhận trách nhiệm cập nhật trạng thái nghiệp vụ. Khi mở lát cập nhật trạng thái, cần thêm hợp đồng thứ tự, nhận diện trùng và cách đối soát thiếu tương ứng.

Không được vừa nhận trách nhiệm trạng thái đúng vừa chỉ xử lý thứ tự đến. Bản nhận sau cùng không tự là sự kiện nghiệp vụ mới nhất. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Phân biệt ba kết quả:

| Kết quả | Điều cần chứng minh |
|---|---|
| Nhận và lưu thông điệp | Bản nhận cùng mã vận đơn/mã sự kiện được giữ đúng theo hợp đồng |
| Nhận diện trùng | Cùng cặp khóa không bị coi thành sự kiện nghiệp vụ mới; khác vận đơn không bị gộp sai |
| Áp dụng/đối soát trạng thái | Thứ tự và độ đầy đủ được xử lý theo quy tắc đã xác nhận, tác động không lặp |

Chưa có hợp đồng trạng thái, nguồn đối soát hoặc thời hạn chờ thì ghi phần cần làm rõ. Không tự thêm tên trạng thái hoặc chính sách giao hàng để gọi lát là hoàn chỉnh.

Nếu thông báo khách hàng nằm trong lát, cần kiểm tra tác động thông báo; nhận diện trùng ở một thành phần chưa tự chứng minh thông báo không gửi hai lần ở nơi khác.

Hai ví dụ độc lập này không cộng vào chỉ số duyệt phiếu. Chúng cho thấy có thể chọn một nhiệm vụ nhỏ, nhưng phải giữ đúng ranh giới trách nhiệm và kiểm soát cần thiết của nhiệm vụ đó.

## 12. Rà kế hoạch lát trước khi đưa lên lộ trình

Có thể dùng các câu hỏi:

- Mỗi lát có người/bước sử dụng và một kết quả có ích rõ không?
- Điểm bắt đầu, điểm kết thúc và dữ liệu có nghĩa nhất quán không?
- Các tầng cần thiết đã được nối vào kết quả hay chỉ xếp cạnh nhau?
- Có nghĩa vụ bắt buộc nào bị đẩy sang lát sau trong khi lát trước vẫn tạo tác động không?
- Phần ngoài lát có được nhận diện và xử lý theo cơ chế phù hợp, không phải cấp mặc định tự đặt?
- Bằng chứng kiểm tra cả thứ tự, đầu ra và tác động thực tế chưa?
- Dữ kiện không thể dựng lại về sau đã được ghi từ đầu chưa?
- Ca chưa có đáp án được giữ là câu hỏi cần làm rõ hay bị tự tính đạt?
- Phép thử, lát sử dụng và điều kiện mở rộng có được phân biệt không?
- Công việc mở đường, phụ thuộc và trách nhiệm đã được nêu mà không giấu trong lời hứa “lát nhỏ” chưa?

Không dùng danh sách này để tạo thêm một quy trình phê duyệt mặc định. Nó là công cụ kiểm tra chất lượng mô tả; trách nhiệm và cơ chế quyết định thật cần dự án xác nhận.

Khi thêm kênh, kiểu dữ liệu hoặc nhóm người dùng, xem lại giả định cũ còn đúng không. Khi phát hiện lỗi, giữ phiên bản và phạm vi bị ảnh hưởng; sửa rồi kiểm chứng thay vì đổi tên lát để làm mất sai lệch.

Một lát tốt giúp nói chính xác kết quả nào đã được chứng minh và phần nào còn chờ. Sự rõ ràng đó làm kế hoạch có thể điều chỉnh theo bằng chứng, đồng thời giữ nguyên những nghĩa vụ phải bảo vệ khi phạm vi được mở rộng.
