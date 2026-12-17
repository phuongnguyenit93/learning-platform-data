# So sánh với baseline trên nhiều bộ dữ liệu và nhiều seed

## 1. Mục tiêu của phép so sánh

Trong lập trình thi đấu, một heuristic có thể cho lời giải rất tốt ở lần chạy này nhưng kém ở lần chạy khác. Một cải tiến nhanh trên dữ liệu ngẫu nhiên cũng có thể chậm hoặc sai trên dữ liệu có cấu trúc. Vì vậy, câu hỏi cần trả lời không phải là:

> “Đã có lần thuật toán mới thắng chưa?”

Mà là:

> “Với cùng giới hạn tài nguyên, trên những dạng dữ liệu cần giải, thuật toán mới tốt hơn baseline ở mức nào, ổn định đến đâu và có làm tăng rủi ro bị hệ thống chấm từ chối không?”

Sau bài này, bạn có thể:

- Chọn một baseline đủ đáng tin để làm mốc.
- Tách ảnh hưởng của bộ dữ liệu khỏi ảnh hưởng của seed.
- Thiết kế phép thử công bằng về thời gian, bộ nhớ và tính hợp lệ.
- Tổng hợp kết quả theo từng instance rồi mới tổng hợp toàn bộ.
- Nhận ra việc chọn seed đẹp, loại ca thất bại hoặc chỉ báo cáo điểm cao nhất.
- Đưa ra quyết định giữ, bỏ hoặc giới hạn phạm vi sử dụng một thay đổi.

Bài tập trung vào **quy trình đánh giá**. Thuật toán được so sánh có thể là random restart, local search, simulated annealing, thứ tự duyệt ngẫu nhiên hoặc một heuristic khác.

## 2. Baseline là mốc nào?

**Baseline** là lời giải tham chiếu đã được cố định trước khi đánh giá thay đổi mới. Nó không nhất thiết phải tối ưu toàn cục.

| Loại baseline | Dùng để trả lời |
|---|---|
| Lời giải đơn giản, tất định và luôn hợp lệ | Cải tiến có đáng với độ phức tạp thêm vào không? |
| Phiên bản tốt nhất hiện đang sử dụng | Thay đổi mới có gây hồi quy không? |
| Thuật toán chính xác trên instance nhỏ | Heuristic cách nghiệm tối ưu bao xa? |
| Cấu hình heuristic cũ | Thay lịch làm nguội, cách khởi tạo hoặc số lần restart có thực sự hữu ích không? |

Một baseline quá yếu dễ tạo ra chiến thắng không có nhiều ý nghĩa. Chẳng hạn, nếu phiên bản hiện tại đã dùng greedy kết hợp local search, việc chỉ so với chọn ngẫu nhiên không chứng minh được phiên bản mới nên được thay vào.

### Tính hợp lệ đứng trước chất lượng

Với bài tối ưu, cần phân biệt:

1. **Feasible:** đầu ra thỏa mọi ràng buộc.
2. **Chất lượng:** giá trị hàm mục tiêu của một đầu ra hợp lệ.
3. **Optimal:** không tồn tại đầu ra hợp lệ tốt hơn.

Một lời giải sai định dạng, vượt sức chứa hoặc thiếu đỉnh không trở thành tốt chỉ vì giá trị mục tiêu mà chương trình tự in ra rất cao. Checker phải kiểm tra đầu ra và **tự tính lại** hàm mục tiêu.

Với bài yêu cầu đáp án chính xác, đừng dùng “điểm trung bình tốt” để che lỗi Wrong Answer. Cần đánh giá đúng/sai và xác suất thất bại riêng. Với thuật toán luôn đúng nhưng thời gian ngẫu nhiên, trọng tâm chuyển sang phân bố thời gian và rủi ro vượt giới hạn.

### Giữ đường lui

Nếu candidate bắt đầu từ một nghiệm hợp lệ của baseline và chỉ cập nhật khi có nghiệm tốt hơn, nó có thể giữ được chất lượng ít nhất bằng baseline. Điều này chỉ đúng khi:

- So sánh đúng chiều của hàm mục tiêu.
- Nghiệm tốt nhất được lưu riêng, không bị các bước thử làm hỏng.
- Có thể xuất nghiệm đó trước deadline.
- Phần chạy thêm không làm vượt bộ nhớ hoặc gây lỗi.

Không được suy ra “luôn không tệ hơn” chỉ từ vài lần thử không thấy thua.

## 3. Định nghĩa thí nghiệm trước khi chạy

Một lần thử phải được xác định bởi bộ thông tin:

```text
(instance, algorithm_version, configuration, algorithm_seed, resource_budget)
```

Trong đó **instance** là một đầu vào cụ thể, không phải tên chung như “đồ thị thưa”.

Hãy chốt trước:

- Bài toán tối đa hóa hay tối thiểu hóa?
- Giới hạn thời gian và bộ nhớ cho mỗi lần giải là bao nhiêu?
- Đánh giá theo cùng thời gian hay cùng số thao tác?
- Những nhóm dữ liệu nào phải có mặt?
- Sử dụng bao nhiêu seed, danh sách nào?
- Thế nào là hợp lệ, timeout, crash hoặc vượt bộ nhớ?
- Chỉ số chính để quyết định là gì?
- Mức hồi quy nào không thể chấp nhận?

Ví dụ một hợp đồng đánh giá:

> So sánh candidate với phiên bản hiện tại trên 60 instance thuộc 4 nhóm. Mỗi instance chạy với 20 seed đã chốt. Mỗi lần giải được tối đa 1 giây và 256 MiB. Chỉ số chính là mức cải thiện tương đối trung bình theo instance. Báo cáo thêm tỷ lệ đầu ra hợp lệ, mức cải thiện kém nhất và kết quả từng nhóm. Không chấp nhận lỗi hợp lệ trên bất kỳ ca kiểm thử nào.

Đây là kế hoạch cho thí nghiệm, không phải bằng chứng rằng 60 instance hoặc 20 seed luôn đủ. Khi độ dao động lớn hoặc lỗi hiếm có hậu quả nặng, cần nhiều quan sát hơn.

## 4. Nhiều bộ dữ liệu và nhiều seed giải quyết hai vấn đề khác nhau

### 4.1. Instance kiểm tra khả năng khái quát

Một bộ benchmark nên có các nhóm xuất phát từ ràng buộc và cấu trúc của bài toán:

- **Nhỏ, kiểm tra được bằng vét cạn:** đối chiếu với đáp án chính xác.
- **Điển hình:** những kích thước và cấu trúc thường gặp.
- **Sát giới hạn:** kiểm tra thời gian, bộ nhớ và tràn số.
- **Có cấu trúc:** nhiều giá trị bằng nhau, đồ thị dạng đường đi, nhiều cụm, dữ liệu gần có thứ tự.
- **Khó có chủ đích:** tình huống khiến greedy chọn sai, nhiều cực trị địa phương hoặc rất ít bước cải thiện.
- **Biên:** kích thước nhỏ nhất hợp lệ, không có cạnh nếu được phép, đáp án bằng 0, nhiều nghiệm đồng hạng.

Nhiều file được sinh từ cùng một cơ chế và gần như giống nhau không thay thế được sự đa dạng cấu trúc. “1.000 test ngẫu nhiên” có thể vẫn bỏ sót một dạng dữ liệu quan trọng.

Lưu một **manifest**: danh sách instance, nhóm, kích thước, nguồn hoặc cấu hình sinh và hash nội dung nếu có. Không để một lần chạy sau vô tình dùng đầu vào khác nhưng vẫn mang cùng tên.

### 4.2. Seed kiểm tra độ ổn định trên cùng instance

Một seed xác định điểm khởi đầu cho bộ sinh số giả ngẫu nhiên. Với cùng instance, việc đổi seed giúp đo mức dao động do những lựa chọn như:

- Thứ tự duyệt.
- Nghiệm ban đầu.
- Phép chuyển trạng thái.
- Quyết định chấp nhận bước đi kém hơn.
- Cách phá hòa.

Một bảng thí nghiệm có dạng:

| Instance | Seed 1 | Seed 2 | … | Seed k |
|---|---|---|---|---|
| I01 | Một lần giải | Một lần giải | … | Một lần giải |
| I02 | Một lần giải | Một lần giải | … | Một lần giải |
| … | … | … | … | … |

Nhiều seed trên I01 không cho biết candidate có tốt trên I02 hay không. Ngược lại, nhiều instance nhưng chỉ một seed có thể bỏ qua độ bất ổn của thuật toán.

### 4.3. Tách seed sinh dữ liệu khỏi seed thuật toán

Nên có hai trường khác nhau:

```text
generator_seed: dùng để tái tạo đầu vào
algorithm_seed: dùng cho lựa chọn ngẫu nhiên khi giải đầu vào
```

Không sinh lại đầu vào mỗi khi đổi algorithm_seed. Làm vậy sẽ đồng thời thay hai yếu tố và không còn đo được biến động do thuật toán trên cùng instance.

Chốt danh sách seed trước khi xem kết quả. Không cần chọn các số nguyên tố hay “seed đặc biệt”; điều cần thiết là cách chọn không dựa trên việc chúng cho điểm cao.

Cùng seed cũng **không đảm bảo** hai thuật toán có cùng chuỗi quyết định tương ứng. Chúng có thể tiêu thụ số ngẫu nhiên theo thứ tự khác nhau. Ghép theo instance luôn có ý nghĩa; ghép theo seed giữa hai thuật toán cần được diễn giải thận trọng.

## 5. Bảo đảm so sánh công bằng

### 5.1. Hai kiểu ngân sách cần phân biệt

**Ngân sách thời gian bằng nhau**

- Ví dụ mỗi thuật toán có tối đa 1 giây để tạo và xuất nghiệm.
- Phù hợp với mục tiêu thi đấu thực tế.
- Nhạy với máy, compiler, tải hệ thống và cách đo thời gian.

**Ngân sách thao tác bằng nhau**

- Ví dụ tối đa một triệu lần đánh giá phép chuyển.
- Dễ tái lập hơn và hữu ích khi phân tích chiến lược tìm kiếm.
- Chưa chứng minh được hai thuật toán nhanh ngang nhau: một phép đánh giá có thể đắt hơn nhiều.

Có thể dùng cả hai, nhưng phải báo cáo riêng. Candidate thắng sau gấp mười số phép đánh giá không phải bằng chứng rằng nó thắng với cùng thời gian.

Cùng **giới hạn tối đa** không có nghĩa là bắt mọi baseline tiêu hết thời gian. Một baseline trả nghiệm sớm là hành vi hợp lệ; thời gian tiết kiệm được cũng là một kết quả cần ghi nhận.

### 5.2. Đo đúng phần công việc

Nêu rõ timer bao gồm những gì:

- Khởi tạo cấu trúc dữ liệu.
- Tiền xử lý riêng cho thuật toán.
- Tạo nghiệm ban đầu.
- Vòng tìm kiếm.
- Tạo và xuất đáp án.

Nếu chỉ đo lõi tìm kiếm để tìm nút thắt, ghi đó là phép đo riêng. Đừng bỏ qua bước tiền xử lý đắt của candidate khi dùng kết quả để dự đoán thời gian nộp bài.

Thời gian checker chạy ở ngoài chương trình giải thường không thuộc thời gian giải, nhưng phải kiểm tra cách hệ thống chấm thực sự tính tài nguyên. Dùng đúng loại giới hạn mà đề quy định.

### 5.3. Hạn chế nhiễu và rò rỉ trạng thái

- Dùng cùng máy, compiler, cờ biên dịch và chế độ tối ưu.
- Không benchmark tốc độ bằng bản bật sanitizer rồi so với bản release.
- Khởi tạo lại RNG và trạng thái thuật toán mỗi lần chạy.
- Không để cache nghiệm hoặc biến toàn cục từ instance trước lọt sang instance sau.
- Tránh các tác vụ nặng chạy đồng thời.
- Đảo hoặc xen kẽ thứ tự chạy baseline/candidate bằng một lịch độc lập, đã ghi lại.
- Đo lại thời gian khi kết luận dựa trên chênh lệch rất nhỏ.

Với baseline tất định, một lần tính có thể đủ để lấy **giá trị nghiệm** cho mỗi instance. Nhưng đánh giá thời gian vẫn cần nhiều lần đo vì thời gian thực thi không hoàn toàn tất định.

### 5.4. Phân biệt một lần chạy và best-of-k

Chạy k seed rồi lấy điểm tốt nhất tương đương một chiến lược dùng tổng tài nguyên của k lần chạy, trừ khi chúng thực sự nằm trong cùng ngân sách cho phép.

- Nếu khi nộp bài chỉ chạy một lần, hãy báo cáo phân bố chất lượng của **một lần chạy**.
- Nếu thuật toán chính thức restart k lần trong 1 giây, hãy benchmark toàn bộ wrapper đó trong 1 giây.
- Không lấy tốt nhất trong 100 lần offline của candidate để so với một lần baseline rồi gọi đó là cùng ngân sách.

## 6. Ghi log đủ để tái hiện

Một dòng log nên biểu diễn một lần giải:

```csv
instance_id,group,algorithm,version,config_id,generator_seed,algorithm_seed,budget_ms,status,score,elapsed_ms,peak_memory_mib
I01,sparse,baseline,v1,cfgA,9001,42,1000,OK,100,804,21
I01,sparse,candidate,v2,cfgB,9001,42,1000,OK,101,972,24
```

Các số ở đây chỉ minh họa định dạng. Nếu không đo được peak memory đáng tin cậy, để trống hoặc ghi rõ “không đo”, không điền số ước lượng như kết quả quan sát.

Ngoài log từng lần chạy, lưu:

- Hash hoặc phiên bản mã nguồn.
- Cấu hình đầy đủ, không chỉ nhãn cfgB.
- Compiler, cờ biên dịch, hệ điều hành và thông tin máy.
- Danh sách instance, hash đầu vào và danh sách seed.
- Cách đo đồng hồ, giới hạn tài nguyên và phiên bản checker.

Seed không phải toàn bộ thông tin tái lập. Giới hạn theo thời gian có thể làm số vòng lặp thay đổi giữa các lần chạy. Các thư viện phân phối ngẫu nhiên, phép shuffle hoặc môi trường biên dịch khác nhau cũng có thể tạo đường đi khác dù dùng cùng giá trị seed.

### Không bỏ dòng thất bại

Ví dụ các trạng thái:

- OK: đầu ra hợp lệ.
- INVALID: đầu ra không thỏa ràng buộc hoặc sai định dạng.
- TIMEOUT: vượt giới hạn áp dụng cho lần giải.
- CRASH: chương trình kết thúc bất thường.
- MEMORY_LIMIT: vượt giới hạn bộ nhớ.

Nếu hệ thống có điểm phạt chính thức cho thất bại, áp dụng đúng quy tắc đó. Nếu không có, báo tỷ lệ hợp lệ và chất lượng riêng; không tự gán điểm 0 khi 0 có thể là điểm tốt nhất của một bài tối thiểu hóa.

Trung bình chỉ trên các lần thành công trả lời một câu hỏi có điều kiện. Nó không được trình bày như chất lượng chung của toàn bộ thuật toán. Đặc biệt, không loại instance mà candidate thất bại nhưng baseline thành công.

## 7. Tổng hợp kết quả theo hai tầng

Giả sử đang tối đa hóa. Với instance i:

- Baseline tất định đạt điểm Bᵢ.
- Candidate đạt các điểm Hᵢ₁, Hᵢ₂, …, Hᵢₖ ở k seed.

Nếu baseline cũng ngẫu nhiên, thu k kết quả baseline và dùng trung bình của nó làm mốc trong công thức trung bình dưới đây; đồng thời báo cáo phân bố và thất bại của cả hai.

### 7.1. Tầng một: từng instance

Tính ít nhất:

- Mean: chất lượng trung bình một lần chạy.
- Median: chất lượng ở giữa phân bố quan sát.
- Worst và best: hai cực trị đã quan sát.
- Số lần thắng, hòa, thua baseline.
- Số lần hợp lệ và các loại thất bại.
- Thời gian và bộ nhớ nếu có đo.

Mean cao không đảm bảo một lần chạy bất kỳ sẽ cao. Best chỉ cho biết khả năng đã đạt tới, không cho biết độ tin cậy.

Đặt d = +1 cho tối đa hóa và d = −1 cho tối thiểu hóa:

```text
Δᵢ = d × (mean(Hᵢ) − Bᵢ)
rᵢ = d × (mean(Hᵢ) − Bᵢ) / |Bᵢ|, khi Bᵢ ≠ 0
```

Theo định nghĩa này, số dương luôn biểu thị cải thiện. Nhân rᵢ với 100 để có phần trăm.

Ví dụ tối thiểu hóa: baseline có chi phí 200, candidate có chi phí trung bình 190. Khi đó Δ = 10 và r = 5%.

**Trường hợp Bᵢ = 0:** tỷ lệ trên không xác định. Báo chênh lệch tuyệt đối hoặc dùng chuẩn hóa có ý nghĩa từ đề, chẳng hạn độ dài đầu vào, cận trên/cận dưới hoặc cách tính điểm chính thức. Không tự cộng epsilon cực nhỏ vào mẫu số chỉ để tạo một tỷ lệ phần trăm.

Ngay cả khi Bᵢ khác 0 nhưng rất gần 0, tỷ lệ có thể gây hiểu nhầm. Nếu hàm mục tiêu có thể cộng một hằng số tùy ý mà không đổi bài toán, phần trăm theo baseline cũng thay đổi. Khi đó nên ưu tiên đơn vị gốc hoặc điểm chuẩn hóa được định nghĩa bởi bài toán.

Nếu có nghiệm tối ưu OPTᵢ cho instance nhỏ, có thể tính gap đến tối ưu. Phải ghi rõ mẫu số và xử lý OPTᵢ = 0; không trộn gap đến tối ưu với cải thiện so với baseline.

### 7.2. Tầng hai: toàn bộ instance

Nếu muốn mỗi instance có trọng số như nhau:

```text
macro_improvement = (r₁ + r₂ + … + rₙ) / n
```

Ngoài số trung bình này, hãy báo:

- Bao nhiêu instance có mean tốt hơn, bằng hoặc kém baseline.
- Kết quả riêng từng nhóm dữ liệu.
- Mức hồi quy nặng nhất.
- Tổng số và tỷ lệ thất bại.
- Các chỉ số thời gian phù hợp với bài toán.

Không cộng điểm thô của mọi instance một cách vô thức. Một instance có thang điểm hàng triệu có thể lấn át hàng chục instance có thang điểm hàng chục.

Tuy nhiên, nếu hệ thống chấm thực sự cộng điểm thô hoặc dùng một công thức trọng số cụ thể, **điểm theo công thức chính thức** phải là chỉ số chính. Macro trung bình lúc đó là góc nhìn bổ sung, không thay thế cách chấm.

Nếu mỗi nhóm có số instance khác nhau:

- Trung bình theo instance cho mỗi instance trọng số bằng nhau.
- Trung bình theo nhóm trước rồi mới lấy trung bình cho mỗi nhóm trọng số bằng nhau.

Hai cách trả lời hai câu hỏi khác nhau. Chọn theo mục tiêu đánh giá và công bố rõ.

### 7.3. Không coi seed là instance độc lập mới

Nếu I01 chạy 100 seed còn I02 chạy 5 seed, việc đổ tất cả dòng vào một trung bình sẽ làm I01 có trọng số lớn hơn. Nếu mục tiêu là mỗi instance bằng nhau, hãy tính trung bình seed trong từng instance trước.

Khi ước lượng độ bất định để khái quát sang các instance mới, đơn vị lấy mẫu chính phải là instance hoặc nhóm instance liên quan. Không coi 100 seed của cùng một đầu vào như 100 đầu vào độc lập.

Có thể dùng paired bootstrap ở mức instance: lấy lại mẫu các instance, giữ kết quả baseline và candidate của cùng instance đi cùng nhau, rồi tính lại chỉ số tổng hợp. Nếu muốn ước lượng cả nhiễu seed, có thể lấy mẫu seed bên trong instance ở một tầng riêng. Cần nêu rõ khoảng bất định đang nói về bộ test cố định hay về các instance mới cùng phân bố.

Khoảng bất định hẹp vẫn không bảo đảm benchmark đại diện cho test ẩn.

## 8. Ví dụ đầy đủ: một seed đẹp có thể đánh lừa

Xét bài tối đa hóa với 3 instance. Tất cả đầu ra đều hợp lệ, dùng cùng giới hạn tài nguyên. Baseline tất định; candidate chạy với 5 seed đã chọn trước.

| Instance | Baseline | Seed 42 | Seed 73 | Seed 101 | Seed 137 | Seed 211 |
|---|---:|---:|---:|---:|---:|---:|
| I01 | 100 | 101 | 102 | 104 | 103 | 100 |
| I02 | 1000 | 990 | 1010 | 1020 | 1005 | 1025 |
| I03 | 20 | 18 | 21 | 19 | 22 | 20 |

Kết quả theo instance:

| Instance | Mean | Median | Worst | Best | Thắng/hòa/thua | Cải thiện theo mean |
|---|---:|---:|---:|---:|---|---:|
| I01 | 102 | 102 | 100 | 104 | 4 / 1 / 0 | +2% |
| I02 | 1010 | 1010 | 990 | 1025 | 4 / 0 / 1 | +1% |
| I03 | 20 | 20 | 18 | 22 | 2 / 1 / 2 | 0% |

Suy ra:

- Macro improvement = (2% + 1% + 0%) / 3 = **+1%**.
- Theo mean: candidate thắng ở 2 instance và hòa ở 1 instance.
- Theo từng lần chạy: thắng 10/15, hòa 2/15, thua 3/15.
- Hồi quy lớn nhất đã quan sát là I03, seed 42: **−10%**.
- Không được nói candidate luôn tốt hơn baseline.

Nếu chỉ dùng seed 137, ba mức cải thiện là +3%, +0,5%, +10%, trung bình **+4,5%**. Đây là bức tranh lạc quan hơn nhiều.

Nếu chỉ dùng seed 42, trung bình ba mức cải thiện là (1% − 1% − 10%) / 3, xấp xỉ **−3,33%**. Chỉ đổi seed đã có thể đảo dấu kết luận.

Nếu cộng điểm thô trung bình rồi so tỷ lệ, kết quả là:

```text
(102 + 1010 + 20) / (100 + 1000 + 20) − 1
= 1132 / 1120 − 1
≈ 1,0714%
```

Con số này khác +1% vì nó ngầm đặt trọng số theo thang điểm baseline. Nó không sai về số học, nhưng không phải “mỗi instance quan trọng như nhau”.

### Quan sát ít không chứng minh lỗi không tồn tại

Giả sử một thuật toán có xác suất thất bại thật sự là 10% trên một instance, các lần chạy độc lập. Xác suất cả 5 lần đều không thất bại vẫn là:

```text
(1 − 0,1)^5 = 0,59049
```

Tức khoảng 59%. Năm lần thành công liên tiếp chưa đủ để kết luận thuật toán đáng tin cậy ở mức cao.

## 9. Quy trình benchmark có thể triển khai

Mã giả dưới đây tách việc chạy, kiểm tra và tổng hợp:

```text
đọc manifest instance cố định
đọc danh sách seed cố định
đóng băng baseline, candidate, cấu hình và ngân sách
tạo lịch chạy đã xen kẽ hai thuật toán

for mỗi mục trong lịch:
    nạp đúng instance đã chỉ định
    tạo môi trường chạy sạch
    đặt algorithm_seed theo mục lịch

    chạy thuật toán với giới hạn thời gian và bộ nhớ
    ghi trạng thái kết thúc và tài nguyên quan sát được

    if có đầu ra cần kiểm tra:
        kiểm tra định dạng và mọi ràng buộc
        tính lại score từ đầu ra, không tin score tự khai
        lưu kết quả checker

    ghi ngay một dòng log, kể cả khi thất bại

for mỗi instance:
    kiểm tra đủ số lần chạy của từng thuật toán
    tính tỷ lệ hợp lệ và các loại thất bại
    tính thống kê chất lượng theo quy tắc đã chốt
    tính chênh lệch baseline/candidate
    lưu báo cáo từng instance

tổng hợp theo nhóm rồi theo quy tắc trọng số đã chọn
liệt kê ca hồi quy và ca thất bại để tái hiện
```

Dùng bộ giám sát bên ngoài để áp giới hạn cứng nếu có thể. Một thuật toán tự dừng theo đồng hồ vẫn cần chừa thời gian lưu và xuất nghiệm. Đừng chỉ kiểm tra đồng hồ sau một thao tác có thể kéo dài gần hết thời gian cho phép.

### Mã C++17 đối chiếu bảng số

Chương trình sau tính thống kê chất lượng cho **một bảng đã kiểm tra và không có lần thất bại**. Đây là công cụ phân tích bảng, không phải bộ chạy solver hay checker. Khi benchmark thật có lỗi, phải xử lý và báo chúng theo mục 6 trước; không xóa dòng lỗi để đưa một bảng “sạch” vào đây.

Định dạng đầu vào:

- Dòng đầu: số instance n, số seed k, chiều d (+1 tối đa hóa, −1 tối thiểu hóa).
- Mỗi dòng tiếp: id, điểm baseline tất định, rồi k điểm candidate.
- Điểm là số nguyên có dấu 64 bit.

```cpp
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    int n, k, d;
    if (!(cin >> n >> k >> d) || n <= 0 || k <= 0 ||
        (d != 1 && d != -1)) {
        cerr << "Invalid header\n";
        return 1;
    }

    cout << fixed << setprecision(4);
    long double macroSum = 0;
    int normalizedCount = 0;
    int meanWins = 0, meanTies = 0, meanLosses = 0;

    for (int i = 0; i < n; ++i) {
        string id;
        long long baseline;
        if (!(cin >> id >> baseline)) return 1;

        vector<long long> h(k);
        long double sum = 0;
        int wins = 0, ties = 0, losses = 0;
        for (auto &x : h) {
            if (!(cin >> x)) return 1;
            sum += static_cast<long double>(x);
            // So sánh trực tiếp để tránh tràn x - baseline.
            if (x == baseline) ++ties;
            else if ((d == 1 && x > baseline) ||
                     (d == -1 && x < baseline)) ++wins;
            else ++losses;
        }

        sort(h.begin(), h.end());
        long double mean = sum / k;
        long double median = static_cast<long double>(h[k / 2]);
        if (k % 2 == 0) {
            median = (static_cast<long double>(h[k / 2 - 1]) +
                      static_cast<long double>(h[k / 2])) / 2;
        }

        long long worst = d == 1 ? h.front() : h.back();
        long long best  = d == 1 ? h.back() : h.front();
        long double delta =
            d * (mean - static_cast<long double>(baseline));

        // So sánh tổng với k * baseline, tránh làm tròn mean.
        // long double đủ cho ví dụ; không thay số học chính xác
        // nếu dữ liệu cực lớn đòi hỏi phân biệt chênh lệch rất nhỏ.
        long double signedTotalDelta =
            d * (sum - static_cast<long double>(k) * baseline);
        if (signedTotalDelta > 0) ++meanWins;
        else if (signedTotalDelta < 0) ++meanLosses;
        else ++meanTies;

        cout << id << ": mean=" << mean
             << " median=" << median
             << " worst=" << worst << " best=" << best
             << " W/T/L=" << wins << "/" << ties << "/" << losses
             << " delta=" << delta;

        if (baseline == 0) {
            cout << " improvement_pct=NA\n";
        } else {
            long double r =
                delta / fabs(static_cast<long double>(baseline));
            macroSum += r;
            ++normalizedCount;
            cout << " improvement_pct=" << 100 * r << "\n";
        }
    }

    cout << "instance_mean_W/T/L=" << meanWins << "/"
         << meanTies << "/" << meanLosses << "\n";

    if (normalizedCount == n) {
        cout << "macro_improvement_pct="
             << 100 * macroSum / n << "\n";
    } else {
        cout << "macro_improvement_pct=NA"
             << " (some baseline scores are zero)\n";
    }
}
```

Đầu vào cho ví dụ:

```text
3 5 1
I01 100 101 102 104 103 100
I02 1000 990 1010 1020 1005 1025
I03 20 18 21 19 22 20
```

Hai dòng kết luận của chương trình:

```text
instance_mean_W/T/L=2/1/0
macro_improvement_pct=1.0000
```

Điểm cần giữ trong công cụ phân tích thật là: tổng hợp seed trong instance trước, kiểm soát chiều tối ưu, không chia cho 0 và không im lặng bỏ những instance khó.

## 10. Đánh giá tốc độ và độ ổn định

### Khi chất lượng cố định, so thời gian

Với bài có đáp án đúng duy nhất hoặc thuật toán luôn tìm được tối ưu, so:

- Thời gian trung vị.
- Phân vị thời gian cao nếu số lần đo đủ lớn.
- Thời gian lớn nhất quan sát.
- Tỷ lệ vượt giới hạn.
- Bộ nhớ đỉnh.

Trung bình thời gian có thể bị kéo mạnh bởi vài lần chạy rất chậm. Các lần chậm đó vẫn quan trọng vì hệ thống chấm thường không bỏ qua chúng.

### Khi thời gian cố định, so chất lượng

Với heuristic có ngân sách cố định, so chất lượng ở các mốc như 10 ms, 100 ms, 1 s. Đường **best-so-far theo thời gian** giúp thấy candidate:

- Tốt nhanh từ đầu.
- Khởi động chậm nhưng về sau tốt hơn.
- Hay mắc kẹt rồi thỉnh thoảng nhảy vọt.
- Chỉ thắng khi được thời gian dài hơn giới hạn thật.

Mỗi mốc phải có cùng quy tắc đo giữa các thuật toán. Nếu dừng ở nhiều mốc trong một lần chạy, cần lưu cả nghiệm tốt nhất theo thời gian chứ không chỉ nghiệm cuối.

### Khi đo thời gian đạt mục tiêu

Nếu đặt mục tiêu “đạt điểm ít nhất X trong 1 giây”, báo cả:

- Tỷ lệ lần chạy đạt X.
- Phân bố thời gian của các lần đạt.
- Các lần không đạt trước deadline.

Không báo trung bình thời gian chỉ của các lần thành công như thể đó là thời gian đạt mục tiêu chung. Những lần không đạt là quan sát bị giới hạn bởi deadline, không phải dữ liệu được quyền xóa.

## 11. Chống tự đánh lừa khi chỉnh heuristic

### Tách dữ liệu chỉnh và dữ liệu đánh giá

Có thể chia dữ liệu thành:

1. **Tuning:** dùng để chọn tham số và sửa thuật toán.
2. **Validation:** kiểm tra các quyết định trong quá trình phát triển.
3. **Final holdout:** chỉ đánh giá sau khi chốt phiên bản.

Giữ các instance sinh từ cùng một gốc hoặc gần như trùng nhau trong cùng phần để tránh rò rỉ. Giấu seed nhưng giữ nguyên mọi instance không kiểm tra được khả năng khái quát sang dạng dữ liệu mới.

Sau khi xem final holdout rồi chỉnh tiếp, nó không còn là một tập cuối chưa đụng tới. Cần ghi nhận điều này và tìm thêm dữ liệu độc lập nếu muốn có một đánh giá cuối mới.

### Thử càng nhiều cấu hình, càng dễ tìm thấy một “người thắng” do may mắn

Nếu thử hàng trăm tổ hợp tham số rồi chỉ công bố cấu hình tốt nhất trên đúng các instance đó, kết quả dễ bị quá khớp benchmark. Nhiều seed không chữa được việc đã tối ưu quá mức trên một tập instance cố định.

Cách giảm rủi ro:

- Đặt câu hỏi và chỉ số chính trước.
- Giới hạn không gian thử có chủ đích.
- Lưu toàn bộ cấu hình đã thử.
- Xác nhận cấu hình được chọn trên dữ liệu chưa dùng để chọn.
- Báo cả độ lớn cải thiện và độ biến động, không chỉ một nhãn “thắng”.

### Dùng ablation để hiểu nguyên nhân

Nếu candidate vừa đổi khởi tạo, vừa đổi cấu trúc dữ liệu, vừa tăng số restart, phép so sánh tổng thể chỉ cho biết cả gói thay đổi có ích hay không.

Muốn hiểu nguyên nhân, thử thêm:

- Baseline + riêng cách khởi tạo mới.
- Baseline + riêng lịch restart mới.
- Baseline + riêng tối ưu cài đặt.
- Toàn bộ candidate.

Mỗi biến thể vẫn phải dùng cùng bộ instance, seed và quy tắc ngân sách. Không thay cả benchmark khi đang cố đo ảnh hưởng của một thành phần.

## 12. Từ số liệu đến quyết định nộp bài

Một mẫu kết luận tốt cần có cả lợi ích và giới hạn:

> Candidate cải thiện macro trung bình 1% trên bộ thử này, có mean tốt hơn ở 2/3 instance và hòa ở 1/3. Mọi đầu ra đều hợp lệ. Tuy nhiên, có 3/15 lần chạy thua baseline; trường hợp xấu nhất giảm 10%. Kết quả hiện tại chưa đủ để khẳng định ổn định cho một lần chạy. Cần kiểm tra riêng nhóm có hồi quy hoặc dùng cơ chế giữ nghiệm baseline trước khi thay phiên bản hiện tại.

Không được suy ra từ ví dụ này rằng cơ chế giữ baseline đã được cài đặt hay sẽ miễn phí về thời gian. Đó là thay đổi mới và cần benchmark lại.

Một candidate đáng dùng có thể không thắng mọi instance. Quyết định phụ thuộc vào:

- Cách hệ thống chấm cộng điểm.
- Mức cải thiện có đủ lớn so với nhiễu hay không.
- Khả năng thất bại và mức hồi quy.
- Giới hạn tài nguyên trên dữ liệu lớn nhất.
- Độ phức tạp cài đặt và khả năng sửa lỗi trong thời gian thi.

Nếu candidate chỉ tốt trên một nhóm nhận biết được từ đầu vào, có thể cân nhắc thuật toán lai. Nhưng quy tắc chọn nhánh cũng là một phần của thuật toán: phải được chốt và đánh giá trên toàn bộ benchmark, kể cả chi phí chọn nhánh.

## 13. Bài tập tự kiểm tra

### Đề bài

**Bài 1. Chọn seed sau khi nhìn điểm**

Một người chạy 50 seed, chọn seed cho tổng điểm cao nhất rồi so kết quả đó với baseline. Vì sao đây chưa phải đánh giá chất lượng của một lần chạy? Nếu muốn dùng 50 restart khi nộp bài, cần so sánh thế nào?

**Bài 2. Trọng số bị thay đổi**

I01 chạy 100 seed, I02 chạy 10 seed. Cả hai có thang điểm so sánh được. Bạn muốn hai instance có trọng số bằng nhau. Có thể lấy trung bình trực tiếp 110 dòng log không?

**Bài 3. Thất bại trên instance khó**

Candidate hợp lệ ở 90/100 lần, mean score của 90 lần đó cao hơn baseline 5%. Baseline hợp lệ cả 100 lần. Có đủ cơ sở nói candidate tốt hơn 5% không?

**Bài 4. Tối thiểu hóa**

Baseline có chi phí 80. Bốn seed candidate cho 78, 82, 76, 80. Tính mean, median, số thắng/hòa/thua và phần trăm cải thiện theo mean.

**Bài 5. Điểm baseline bằng 0**

Trong bài tối thiểu hóa chi phí không âm, baseline đạt 0 còn candidate đạt 1. Có nên đặt mẫu số bằng 10⁻⁹ để tính tỷ lệ hay không? Báo cáo nào rõ nghĩa hơn?

### Tự đối chiếu

1. Seed đã được chọn bằng chính kết quả kiểm tra nên tạo thiên lệch. Nếu dùng 50 restart thật, benchmark wrapper 50 restart trong cùng tổng ngân sách với đối thủ, kể cả khởi tạo, kiểm tra và xuất nghiệm.
2. Không, trung bình trực tiếp đặt trọng số lớn gấp 10 cho I01. Tính trung bình trong từng instance rồi lấy trung bình hai instance.
3. Không. Đó là chất lượng có điều kiện trên các lần thành công. Phải báo thêm tỷ lệ hợp lệ 90% so với 100% và áp dụng đúng quy tắc phạt/chấm điểm. Không xóa 10 lần thất bại.
4. Mean = 79, median = 79; thắng/hòa/thua = 2/1/1. Cải thiện = (80 − 79) / 80 = 1,25%.
5. Không. Tỷ lệ đó phụ thuộc vào một hằng số tùy tiện và gây hiểu nhầm. Báo candidate tăng chi phí 1 đơn vị; baseline đã đạt cận dưới 0 nên là tối ưu trong bài này.

## 14. Checklist trước khi tin vào kết quả

- [ ] Baseline là phiên bản cố định, có ý nghĩa và đã kiểm tra tính hợp lệ.
- [ ] Instance bao phủ nhiều cấu trúc, kích thước và trường hợp biên.
- [ ] Seed sinh dữ liệu được tách khỏi seed thuật toán.
- [ ] Danh sách seed được chốt trước khi xem kết quả.
- [ ] Hai thuật toán có cùng quy tắc ngân sách và đo tài nguyên.
- [ ] Checker tính lại điểm và kiểm tra mọi ràng buộc.
- [ ] Log có cả timeout, crash và đầu ra không hợp lệ.
- [ ] Thống kê được tính trong từng instance trước khi tổng hợp.
- [ ] Chiều tối ưu, trường hợp mẫu số 0 và trọng số đều được xử lý rõ.
- [ ] Có mean, độ biến động, ca xấu và kết quả từng nhóm, không chỉ best.
- [ ] Không dùng tập final để tiếp tục chọn tham số rồi gọi nó là chưa từng dùng.
- [ ] Cải tiến cuối cùng được chạy lại nguyên gói như khi nộp bài.

**Nguyên tắc cốt lõi:** nhiều instance kiểm tra độ rộng, nhiều seed kiểm tra độ ổn định; chỉ một quy trình công bằng và có thể tái hiện mới biến những lần thắng thành bằng chứng đáng tin.
