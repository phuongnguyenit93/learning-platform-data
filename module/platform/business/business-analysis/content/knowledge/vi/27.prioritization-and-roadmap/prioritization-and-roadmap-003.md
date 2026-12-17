# Phân tích chi phí trì hoãn và giá trị thu được sớm

## 1. Mục tiêu và câu hỏi quyết định

Sau bài này, bạn có thể:

- xác định giá trị nào thay đổi khi một hạng mục được đưa vào sử dụng muộn hơn;
- phân biệt chi phí trì hoãn với chi phí xây dựng, tiền phạt và thời gian chờ trong quy trình;
- mô tả hồ sơ giá trị theo thời gian, gồm độ trễ áp dụng và cửa sổ cơ hội;
- so các thứ tự thực hiện trên cùng kỳ, nguồn lực và điều kiện;
- dùng tỷ số chi phí trì hoãn/thời lượng với đúng giới hạn;
- thiết kế lát giao sớm và việc học sớm để tạo kết quả có ích mà vẫn giữ quy tắc bắt buộc;
- trình bày ưu tiên có căn cứ, giả định và dấu hiệu cần xem lại.

Khi nguồn lực không đủ làm mọi việc cùng lúc, câu hỏi không chỉ là “hạng mục nào có giá trị lớn?”. Cần hỏi thêm: giá trị mất hoặc bị dời đi bao nhiêu nếu chậm một kỳ, và làm hạng mục đó trước khiến việc nào khác phải chờ?

Bài dùng dữ liệu, lịch, giá trị và các phép tính **giả lập hoặc đề xuất học tập**. Không có kết quả kinh doanh, thử nghiệm hoặc lịch triển khai thực tế được thực hiện khi soạn bài. Các con số giúp học cách phân tích; dự án thật cần nguồn, người xác nhận và phạm vi quyết định tương ứng.

## 2. Định nghĩa chi phí trì hoãn bằng hai lịch so sánh

### 2.1. Câu hỏi “chậm so với đâu?”

Chi phí trì hoãn — Cost of Delay, viết tắt CoD — diễn tả hệ quả giá trị khi nhận kết quả muộn hơn một lịch tham chiếu. Một phát biểu đủ nghĩa cần có:

```text
Hạng mục/phạm vi:
Lịch sớm khả thi và lịch muộn khả thi:
Mốc bắt đầu dùng hoặc nhận giá trị của mỗi lịch:
Khoảng trì hoãn và kỳ đánh giá chung:
Dòng giá trị, chi phí tăng thêm và đơn vị:
Đối chứng, giả định và phần chưa có dữ kiện:
Nguồn bằng chứng và người xác nhận:
```

Không lấy một ngày không thể thực hiện làm mốc sớm rồi gọi toàn bộ chênh lệch là khoản có thể tránh. Nếu sớm nhất khả thi là tuần 5, so với một lịch tuần 1 tưởng tượng chỉ giúp đặt câu hỏi về giới hạn, chưa chứng minh tổ chức có thể nhận giá trị ở tuần 1.

### 2.2. Công thức tổng quát và quy ước

Gọi S là một lịch gồm hoàn thành, sẵn sàng dữ liệu/người dùng, sử dụng và tạo giá trị. Trong cùng kỳ H:

```text
V(S) = tổng giá trị tăng thêm theo từng kỳ của lịch S
       − các chi phí tăng thêm thuộc cùng phạm vi phân tích

CoD(S_sớm, S_muộn) = V(S_sớm) − V(S_muộn)
```

Có thể lập riêng chênh lợi ích trước rồi bổ sung chi phí kéo dài, tăng tốc hoặc rủi ro. Khi đó ghi rõ tên từng phần, không vừa dùng giá trị ròng đã trừ chi phí vừa trừ chi phí đó thêm lần nữa.

Nếu chỉ lượng hóa được giờ công, hãy so giờ công và giữ tiền chi riêng. Không cộng trực tiếp giờ, điểm hài lòng và triệu đồng. Nếu đã định giá cùng cơ sở, báo rõ đó là giá trị công suất quy đổi hay dòng chi tiền giảm thực sự.

CoD dương cho thấy lịch muộn kém giá trị hơn trong phạm vi đã xét. Không mặc định mọi sự chờ đều xấu: nếu chờ giúp có dữ kiện tránh một sai lầm lớn, phần giá trị thông tin và chi phí phải được đưa vào so sánh. Một phép phân tích chỉ xét phần mất lợi ích chưa thể kết luận tăng tốc luôn đáng làm.

### 2.3. Những khái niệm dễ bị trộn

| Khái niệm | Câu hỏi | Quan hệ với CoD |
|---|---|---|
| Chi phí thực hiện | cần bỏ nguồn lực gì để làm? | dùng để xét khả thi và giá trị ròng, không tự là giá trị mất mỗi tuần |
| Chi phí trì hoãn | hai lịch nhận kết quả khác nhau làm giá trị thay đổi thế nào? | đối tượng chính của bài |
| Thời gian chờ của phiếu | phiếu nằm giữa hai mốc nghiệp vụ bao lâu? | một chỉ số có thể bị giải pháp tác động, không bằng số tuần backlog chờ dự án |
| Phạt/hạn chót | hệ quả cụ thể của việc trễ một mốc đã được xác lập là gì? | có thể là một thành phần CoD, không phải lúc nào cũng tồn tại |
| Tổn thất cơ hội | giá trị nào chưa nhận hoặc mất cửa sổ? | có thể lượng hóa bằng tiền, công suất hoặc kết quả khác |
| Giá trị hiện tại | quy đổi dòng giá trị khác thời điểm theo phương pháp nào? | dùng khi cần, không thay mô hình giá trị và lịch dùng thực tế |

Không tự tạo một mức phạt pháp lý hoặc hợp đồng để làm hạng mục gấp hơn. Một deadline do nội bộ mong muốn và một hạn chót có thẩm quyền là hai dữ kiện khác nhau.

### 2.4. Trì hoãn giá trị khác mất toàn bộ giá trị

Nếu một khoản lợi ích một lần được nhận muộn nhưng vẫn nhận đủ, chênh lệch có thể là thời điểm, rủi ro hoặc chi phí chờ, không phải toàn bộ khoản gốc bị mất. Nếu một cơ hội theo mùa kết thúc trước khi giải pháp sẵn sàng, phần giá trị đó có thể mất thật.

Một kỳ đánh giá ngắn có thể cho thấy giá trị nằm ngoài kỳ vì bị dời. Phải nói “chưa nhận trong kỳ” thay vì tự kết luận “mất vĩnh viễn”. Khi quyết định cần nhìn vòng đời, mở kỳ hoặc xử lý phần ngoài kỳ nhất quán cho cả hai lịch.

Hướng dẫn Green Book nhấn mạnh đánh giá chi phí/lợi ích theo thời gian, giả định và bất định trên một kỳ phù hợp. Bài tham khảo nguyên tắc này để giữ cùng cơ sở so sánh, không áp kỳ hay tỷ lệ của khu vực công Anh cho mọi tổ chức. Xem [GOV.UK — Green Book](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026).

## 3. Hồ sơ giá trị theo thời gian quyết định mức mất khi chậm

### 3.1. Không phải hạng mục nào cũng mất cùng mức mỗi tuần

| Hồ sơ giá trị giả lập | Hệ quả của trì hoãn | Dữ kiện cần có |
|---|---|---|
| Giá trị định kỳ ổn định | chậm một tuần có thể mất một tuần hưởng lợi trong cửa sổ xét | mức giá trị/tuần, thời gian áp dụng và giới hạn kỳ |
| Có cửa sổ/hạn chót | chậm trước một mốc có thể còn nhận đủ, qua mốc có thể mất một khoản lớn | nguồn mốc, thời lượng chuẩn bị, điều kiện nhận giá trị |
| Suy giảm dần | càng muộn, quy mô cơ hội còn lại càng ít | dữ kiện về nhu cầu, cơ chế suy giảm và thời kỳ |
| Tăng dần theo áp dụng | giao xong chưa hưởng đủ, cần thời gian làm quen/bao phủ | tốc độ áp dụng, năng lực hỗ trợ và dữ liệu |
| Tránh rủi ro | thời gian phơi nhiễm kéo dài hoặc sự kiện có thể xảy ra trước khi sửa | xác suất/tác động có căn cứ, không chỉ một điểm cảm tính |
| Mở khóa công việc khác | giá trị chủ yếu đến sau hạng mục phụ thuộc | mạng phụ thuộc, lịch và lợi ích không tính trùng |
| Tạo thông tin | thử sớm làm thay đổi một quyết định đầu tư sau | quyết định có thể đổi, chất lượng thử và giá trị tránh sai |

Có thể có nhiều dạng cùng lúc. Ví dụ cơ chế xử lý sự kiện giúp bớt đối soát định kỳ và tránh một đợt tồn lớn khi phát lại. Cần mô tả từng phần độc lập và quan hệ, không cộng cùng giờ khôi phục dưới cả hai tên.

### 3.2. Giá trị bắt đầu khi được sử dụng đúng

Phân biệt các mốc:

```text
bắt đầu làm → xong phần kỹ thuật → đủ dữ liệu/quyền/người dùng
→ đưa vào dùng → đạt mức áp dụng → có bằng chứng kết quả
```

Tỷ số ưu tiên dùng thời lượng bốn tuần là yếu nếu đó chỉ là thời gian lập trình, trong khi kết quả còn chờ hai tháng dữ liệu. Cũng không mặc định mọi công việc đều chờ lần đo cuối cùng mới có giá trị; giá trị có thể bắt đầu khi sử dụng, rồi cần thời gian để xác nhận.

Mô hình dự báo cần tách mốc bắt đầu hưởng lợi và mốc có đủ bằng chứng đánh giá. Một dashboard sẵn tuần 3 nhưng chưa có cấp lần đầu/mốc chờ đáng tin thì chưa tạo được kết quả đo mà nhu cầu yêu cầu.

## 4. Tình huống chính: giá trị sớm phải giữ điều kiện nghiệp vụ

### 4.1. Quy tắc giả lập bắt buộc

1. Kiểm tra số tiền là số nguyên dương theo đơn vị đồng trước tiên.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn tiền lẻ để đi tiếp. Chọn cấp chưa có nghĩa phê duyệt cuối cùng, chỉ định cá nhân, thanh toán hoặc ủy quyền.

Bài đề xuất khi chứng từ chưa biết thì cần xác minh, chưa chọn cấp. `FULL` phải là đã xác minh đủ, không chỉ tải tệp. Phần xử lý chưa biết cần chuyên gia đúng phạm vi xác nhận khi áp dụng thật.

Không tạo một lát “giao sớm chọn cấp” mà cho phiếu thiếu chứng từ đi tiếp. Không dùng CoD cao như quyền bỏ kiểm tra tiền hoặc đổi ngưỡng. Nếu cần xử lý rủi ro hiện tại, dùng cơ chế vận hành đã được cho phép, có người và ghi vết, trong khi giải pháp hoàn chỉnh được chuẩn bị.

### 4.2. Dữ liệu lập kế hoạch giả lập theo tuần

Bổ sung một mô hình học tập, không phải số liệu sản xuất:

| Nhóm trong một tuần ổn định | Số phiếu | Tình trạng giả lập |
|---|---:|---|
| Tiền không hợp lệ | 20 | phải dừng ở bước tiền |
| Tiền hợp lệ, thiếu chứng từ | 30 | 6 phiếu bị chuyển tới cấp duyệt trái điều kiện |
| Tiền hợp lệ, đủ chứng từ | 150 | 15 phiếu sai cấp lần đầu |
| Tổng | 200 | ba nhóm không chồng trong ảnh chụp xét |

Giả định đối chứng không thay đổi giữ 15 ca sai cấp/tuần; với cơ chế mới kỳ vọng còn 3 ca. Mỗi ca chuyển lại tránh được bớt 15 phút thao tác chủ động. Với nhóm chứng từ, tránh được 6 lượt chuyển không cần thiết, mỗi lượt bớt 10 phút thao tác. Việc xác minh/bổ sung thật vẫn phải làm.

Mức dự báo còn 3 ca là một giả thuyết vận hành để phân tích, không cho phép cố ý sai một số phiếu. Quy tắc chức năng vẫn yêu cầu đúng cho mọi phiếu đủ điều kiện; ca bắt buộc trước khi dùng phải khớp chuẩn.

```text
Giờ thao tác chuyển sai cấp tránh được = (15−3)×15/60 = 3 giờ/tuần
Giờ chuyển phiếu thiếu chứng từ tránh được = 6×10/60 = 1 giờ/tuần
Tổng gộp = 4 giờ/tuần
Giả định giám sát/đối soát tăng thêm = 0.5 giờ/tuần khi đã dùng
Công suất ròng = 3.5 giờ/tuần
```

Nếu quy đổi theo 200000 đồng/giờ, giá trị công suất ròng là 0.7 triệu/tuần. Chưa có kế hoạch giảm lương, tăng ca hoặc thuê ngoài nên chưa có khoản giảm chi tiền được xác nhận. Không gọi 0.7 là doanh thu hay tiền thực thu.

### 4.3. So hai lịch khả thi trên cùng 12 tuần

Giả định một phạm vi hoàn chỉnh tại đơn vị đầu tiên có thể được đưa vào dùng từ đầu tuần 5 nếu được thực hiện sớm, hoặc đầu tuần 9 nếu bị dời. Hai lịch cùng áp dụng đủ mức dùng ngay từ mốc đó để giữ phép tính đơn giản; phần 4.4 xem cách bỏ giả định này.

Trong ví dụ tạm giữ chi phí thiết lập, phạm vi và các chi phí khác bằng nhau, không chiết khấu trong cửa sổ ngắn 12 tuần. Công việc giám sát đã trừ trong công suất ròng; không trừ thêm lần nữa ở phép so này.

| Lịch | Số tuần hưởng công suất ròng trong tuần 1–12 | Giờ ròng dự báo | Giá trị công suất quy đổi |
|---|---:|---:|---:|
| Dùng từ đầu tuần 5 | 8 | `8×3.5 = 28` | 5.6 triệu |
| Dùng từ đầu tuần 9 | 4 | `4×3.5 = 14` | 2.8 triệu |
| Chênh hai lịch | 4 | **14 giờ** | **2.8 triệu** |

CoD cho phần công suất trong cửa sổ này là 14 giờ, quy đổi 2.8 triệu. Theo giả định còn có 48 ca chuyển sai cấp tránh được và 24 lượt chuyển phiếu thiếu chứng từ tránh được ở bốn tuần sớm hơn; đó là các chỉ số nguồn của cùng giờ đã định giá, không tự thêm một khoản tiền nữa.

Đây là giá trị chưa nhận trong bốn tuần chậm, chưa phải hóa đơn bị phạt hoặc thiệt hại tiền mặt đã xác nhận. Nếu phải trả 5 triệu tăng tốc, không thể chỉ so tiền chi 5 với 2.8 công suất rồi kết luận chắc có lợi tài chính; cần cùng cơ sở định giá và các lợi ích/chi phí khác có căn cứ. Phân tích này chưa chứng minh giảm thời gian chờ.

### 4.4. Khi cần thời gian áp dụng

Đổi giả định cho một phân tích riêng: sau khi đưa vào dùng, hai tuần đầu chỉ đạt 50% phạm vi công việc tương đương, sau đó mới đủ. Giám sát 0.5 giờ/tuần vẫn cố định từ tuần bắt đầu dùng.

```text
Hai tuần đầu: 4×0.5 − 0.5 = 1.5 giờ ròng/tuần
Các tuần đủ mức dùng: 4 − 0.5 = 3.5 giờ ròng/tuần
```

Nếu cửa sổ hỏi là tuần 1–8, lịch dùng từ tuần 5 tạo `2×1.5 + 2×3.5 = 10` giờ ròng, quy đổi 2 triệu; lịch dùng từ tuần 9 chưa có giá trị trong cửa sổ này. Không lấy 3.5×4 = 14 giờ cho lịch sớm khi mô hình đã đổi.

Phần lợi ích sau tuần 8 chưa được xem, không tự là mất vĩnh viễn. Nếu vẫn xét tuần 1–12 và hai lịch có cùng đường áp dụng dịch nhau bốn tuần, lịch sớm có 24 giờ, lịch muộn 10 giờ; chênh vẫn là 14 giờ trong cấu hình đó. Mức CoD phụ thuộc cả kỳ và hồ sơ, không thể khẳng định có ramp-up là chênh lệch luôn giảm theo một tỷ lệ cố định.

Bao phủ là tỷ trọng công việc thực được xử lý bằng cơ chế mới với cơ cấu tương đương, không phải chỉ số tài khoản đã tạo. Nếu người dùng chọn cơ chế mới cho toàn ca dễ, cần điều chỉnh phạm vi hoặc ghi hạn chế trước khi suy lợi ích.

## 5. Thứ tự thực hiện: giá trị lớn chưa chắc nên làm trước

### 5.1. Bài toán hai hạng mục độc lập

Xét một ví dụ riêng, không lấy giá trị tiền này từ mô hình công suất phiếu ở mục 4. Có một đội chỉ làm được một hạng mục tại một thời điểm; cả A/B đều có thể bắt đầu tại t0, không phụ thuộc nhau, không ngắt giữa chừng và không có chi phí chuyển đổi giữa hai việc.

Giả định thời lượng đã gồm các việc của đội để kết quả dùng được. Sau hoàn tất, giá trị tăng thêm ròng của vận hành bắt đầu ngay, không cần ramp-up; mức giá trị ổn định trong cửa sổ chung 10 tuần. Chi phí thực hiện và các dòng khác không đổi theo thứ tự, nên phép so chỉ trình phần giá trị thay đổi vì lịch.

| Hạng mục giả lập | Thời lượng | Giá trị định kỳ sau hoàn tất | Tỷ số giá trị mất mỗi tuần / thời lượng |
|---|---:|---:|---:|
| A | 4 tuần | 6 triệu/tuần | `6/4 = 1.5` |
| B | 2 tuần | 4 triệu/tuần | `4/2 = 2.0` |

A tạo giá trị mỗi tuần lớn hơn, nhưng chiếm đội lâu hơn. Cần tính việc để B chờ A so với để A chờ B, không chỉ nhìn 6 lớn hơn 4.

### 5.2. So hai lịch khả thi

Quy ước hoàn tất cuối tuần k thì giá trị bắt đầu đầu tuần k+1.

| Lịch | A hoàn tất | B hoàn tất | Giá trị A tới hết tuần 10 | Giá trị B tới hết tuần 10 | Tổng |
|---|---:|---:|---:|---:|---:|
| A rồi B | tuần 4 | tuần 6 | `6 tuần×6 = 36` | `4 tuần×4 = 16` | **52 triệu** |
| B rồi A | tuần 6 | tuần 2 | `4 tuần×6 = 24` | `8 tuần×4 = 32` | **56 triệu** |

Lịch B rồi A có phần giá trị cao hơn 4 triệu trong cùng cửa sổ, theo các giả định đã nêu. Đưa A trước làm A nhận thêm 2 tuần giá trị = 12 triệu so với B trước; đổi lại B mất 4 tuần giá trị = 16 triệu. Chênh là 4 triệu nghiêng về B trước.

Không trình bày 52 hoặc 56 là lợi nhuận toàn dự án, vì chi phí thực hiện chung chưa được trừ trong bảng này. Nó chỉ so thành phần giá trị đổi theo thứ tự; các phần bằng nhau triệt tiêu khi so lịch.

### 5.3. Từ phép đổi chỗ đến tỷ số CoD/thời lượng

Với hai công việc độc lập, giá trị mất mỗi đơn vị thời gian ổn định là cA/cB, thời lượng dA/dB:

```text
Đưa A trước làm B phải chờ dA: phần chờ thêm của B có giá trị cB×dA.
Đưa B trước làm A phải chờ dB: phần chờ thêm của A có giá trị cA×dB.
Ưu tiên A trong phép đổi chỗ này khi cB×dA <= cA×dB,
tương đương cA/dA >= cB/dB nếu thời lượng dương.
```

Trong ví dụ, để B chờ A tương ứng 16 triệu, để A chờ B tương ứng 12 triệu, nên B trước. Nếu thời lượng bằng nhau, ưu tiên mức mất mỗi tuần lớn hơn; nếu mức mất mỗi tuần bằng nhau, làm việc ngắn trước giúp nhận giá trị sớm hơn trong mô hình này.

Tỷ số không phải ROI và không phải một dòng tiền. Nếu c là triệu/tuần và d là tuần, đơn vị toán học là triệu/tuần²; dùng để so thứ tự trong cùng mô hình, không báo 2.0 là lợi nhuận hoặc giá trị thu mỗi tuần.

### 5.4. WSJF tương đối khác phép tính tiền trên lịch

SAFe dùng WSJF như một cách ưu tiên với CoD tương đối chia cho thời lượng tương đối hoặc đại lượng kích thước đại diện. Các thành phần tương đối thường phản ánh giá trị người dùng/nghiệp vụ, tính nhạy thời gian và giảm rủi ro/mở cơ hội. Xem [SAFe — WSJF](https://framework.scaledagile.com/wsjf).

Nếu dùng điểm tương đối, giữ thang và phạm vi nhất quán, ghi lý do và hạn chế. Điểm 13 không tự tương đương 13 triệu/tuần; story point không tự là tuần lịch. Không lấy tỷ số điểm rồi nhân số tuần để tạo thiệt hại bằng tiền.

Bài toán A/B vừa tính dùng mức giá trị theo thời gian và thời lượng đã định nghĩa, nên có thể đối chiếu hai lịch bằng tiền giả lập. Một bảng WSJF điểm tương đối có thể hỗ trợ trao đổi khi chưa có dữ liệu tiền, nhưng cần xem lại trước khi kết luận về giá trị tài chính hoặc lịch cam kết.

### 5.5. Các giả định có thể làm tỷ số không còn đủ

| Điều khác ví dụ A/B | Việc cần làm thêm |
|---|---|
| B cần A xong trước | chỉ xét thứ tự khả thi, không xếp B trước vì tỷ số cao |
| Hai đội hoặc kỹ năng khác nhau | lập ràng buộc nguồn lực, xem phần có thể song song |
| Có thời gian chờ ngoài đội | xét lịch mốc dùng được và cơ hội làm việc khác trong lúc chờ |
| Giá trị theo hạn chót/suy giảm | tính hồ sơ theo lịch cụ thể, không dùng một rate ổn định |
| Có giá trị trong lúc đang làm | phân rã thành lát có kết quả thực, không đợi giả định tất cả tới cuối |
| Chuyển việc tốn công hoặc đang làm dở | dùng thời lượng còn lại và chi phí dừng/khởi động, không đổi liên tục theo điểm mới |
| Lợi ích hai việc chồng nhau | tính giá trị gói không trùng trước khi xếp |
| Cả hai cần cùng một nguồn chậm | mô hình phụ thuộc và sẵn sàng, không chỉ thời gian xây |

Không dùng tỷ số để hợp thức hóa việc bỏ qua một hạng mục nền tảng có giá trị trực tiếp thấp. Nếu nó mở khóa giá trị của các việc khác, cần quan hệ phụ thuộc và hồ sơ lợi ích toàn gói, đồng thời tránh nhận toàn bộ lợi ích hai lần.

## 6. Cửa sổ cơ hội và chi phí kéo dài làm CoD thay hình dạng

### 6.1. Một giá trị một lần tại hạn chót

Ví dụ độc lập: một tính năng phục vụ một đợt hoạt động giả lập chỉ tạo 20 triệu giá trị một lần nếu sẵn sàng trước hoặc vào cuối tuần 6; hoàn tất cuối tuần 7 thì không còn giá trị của đợt đó. Đây là giả định cơ hội kinh doanh, không phải quy định pháp luật hay mức phạt có thật.

Giả sử các chi phí và giá trị khác giữ nguyên, không chiết khấu trong khoảng ngắn:

- từ hoàn tất tuần 5 sang tuần 6: vẫn nhận đủ 20 triệu, chênh riêng của khoản này là 0;
- từ hoàn tất tuần 6 sang tuần 7: mất 20 triệu của đợt hoạt động;
- không tính 20 triệu mỗi tuần trì hoãn, vì đây là một khoản một lần.

CoD biên trong mô hình này nhảy khi đi qua mốc. Có thể vẫn nên hoàn tất trước tuần 6 để giữ dư địa nếu lịch không chắc; điều đó cần phân tích rủi ro lịch. Không gọi chênh tiền bằng 0 ở tuần 5→6 là bằng chứng có thể bỏ mọi phần dự phòng thời gian.

Nếu hoàn tất kỹ thuật tuần 6 nhưng còn cần hai tuần đào tạo trước khi dùng, đã không đáp ứng cửa sổ. Mốc phải là kết quả thật sự sẵn sàng cho đợt hoạt động, không chỉ trạng thái task “Done”.

### 6.2. Chậm có thể làm phát sinh chi phí song song

Ví dụ khác với bài phiếu và bài A/B: đội xác nhận hai lịch khả thi cho cùng một phạm vi. Lịch sớm bắt đầu dùng đầu tuần 3, lịch muộn đầu tuần 6. Kỳ chung kết thúc tuần 12.

Giả định:

- giá trị tăng thêm bằng tiền của vận hành mới là 6 triệu/tuần, đã trừ chi phí vận hành mới;
- số này chưa chứa phí duy trì hệ thống cũ;
- lịch muộn cần giữ hệ thống cũ thêm ba tuần, 4 triệu/tuần; khoản này không nằm trong 6 triệu;
- lịch sớm cần trả thêm 8 triệu để tăng tốc, đã có phạm vi ước lượng không trùng chi phí khác;
- các phần còn lại giữ nguyên, chưa chiết khấu trong ví dụ ngắn.

```text
Giá trị nhận sớm hơn: (10−7) tuần×6 = 18 triệu
Chi phí hệ thống cũ tránh được: 3×4 = 12 triệu
Chi phí tăng tốc thêm: 8 triệu
Chênh giá trị ròng của lịch sớm = 18 + 12 − 8 = 22 triệu
```

Theo bộ giả định này, lịch sớm có lợi hơn 22 triệu trên các phần thay đổi. Không cộng lại 18 vào 22 như lợi ích khác; 22 đã chứa 18. Nếu 6 triệu/tuần đã trừ cả phí hệ thống cũ tránh được thì không thêm 12 nữa.

Giá trị 6 triệu/tuần là giả định tiền của ví dụ riêng, không thay cho 0.7 triệu công suất quy đổi của phiếu. Giữ hai mô hình độc lập. Cũng chưa suy rằng tổ chức đủ tiền trả tăng tốc đúng mốc hoặc nguồn lực không bị lấy khỏi một việc khác có giá trị.

### 6.3. Tăng tốc chưa chắc đáng hơn làm việc khác

Nếu công sức tăng tốc lấy từ đội đang làm B, phải tính phần B bị chậm. Nếu thêm người chưa có kỹ năng hoặc làm thay đổi chất lượng, lịch sớm có thể không khả thi như giả định. Nếu giảm thời gian kiểm thử khiến phiếu thiếu chứng từ đi tiếp, đó không còn cùng chất lượng/phạm vi để so.

Một quyết định tăng tốc cần xem:

- giá trị nhận sớm và các khoản kéo dài thật sự tránh được;
- tiền/công sức tăng thêm và chi phí cơ hội của nguồn lực;
- khả năng đáp ứng điều kiện chức năng/chất lượng;
- năng lực nhận việc của người dùng và hệ thống nguồn;
- độ chắc của hai lịch và phần ngoài kỳ.

CoD cho phép đặt giới hạn kinh tế để thảo luận việc rút thời gian. Nó không tự là hạn mức mua thêm nguồn lực hoặc quyền bỏ điều kiện chấp nhận.

## 7. Tạo giá trị sớm bằng lát hoàn chỉnh thay vì một phần chưa dùng được

### 7.1. Lát có thể dùng được phải có kết quả nghiệp vụ

Trong tình huống phiếu, một lát cho đơn vị đầu tiên có thể gồm:

- nhận đúng dữ liệu tiền của phạm vi đã xác định;
- kiểm tra nguyên dương trước chứng từ;
- xác minh hoặc giữ trạng thái chứng từ rõ ràng;
- chỉ chọn cấp khi đủ điều kiện, đúng điểm biên;
- phân công người xử lý theo quyền có hiệu lực;
- ghi tối thiểu cấp lần đầu và mốc cần đo;
- xử lý lỗi và nhận hỗ trợ trong phạm vi pilot đã cho phép.

Có thể lùi báo cáo phân tích nâng cao hoặc một kênh chưa thuộc pilot nếu phạm vi thực sự được chốt như vậy. Không giả vờ đã hỗ trợ toàn quy trình khi mới làm một màn hình, hoặc mở kênh chưa có kiểm tra như một lối đi tắt.

Mô hình khái niệm đề xuất:

```mermaid
flowchart LR
    S[Nguồn và quy tắc đã rõ] --> C[Lát tiếp nhận và định tuyến đúng tại một phạm vi]
    C --> U[Người dùng sử dụng có hỗ trợ]
    U --> V[Kết quả và log tối thiểu]
    V --> L[Đo, học và điều chỉnh]
    L --> E[Mở phạm vi tiếp khi đủ bằng chứng]
```

Đây là sơ đồ tư duy lộ trình, không phải BPMN/DMN thực thi. Mỗi bước cần điều kiện và người có quyền; học được từ pilot chưa tự cho phép mở rộng.

### 7.2. Lát mỏng không phải chia nhỏ tên task

Các task “làm form”, “viết API”, “làm bảng quyết định” có thể đều cần thiết nhưng chưa tạo giá trị độc lập. Không gán cho mỗi task toàn bộ 0.7 triệu/tuần của lát phiếu rồi cộng thành ba lần lợi ích.

Nếu một phần chỉ có giá trị khi phần sau hoàn tất, ghi nó là phụ thuộc. Có thể ưu tiên phần đó để mở đường, nhưng CoD nằm ở lịch của kết quả có thể dùng, không mặc nhiên ở từng tên công việc kỹ thuật.

Một lát chỉ đổi giao diện để người dùng thấy “giám đốc” mà không chặn tiền/chứng từ chưa đáp ứng nhu cầu. Lát đúng có thể giữ quy mô nhỏ hơn, nhưng vẫn đầy đủ điều kiện của phạm vi được sử dụng.

### 7.3. Giảm chờ quyết định và dữ liệu có thể hiệu quả hơn viết nhanh

Dữ liệu chưa rõ nghĩa, thiếu người phê duyệt quy tắc hoặc chưa có đầu mối xác minh có thể làm giá trị muộn dù lập trình xong. BA có thể tạo giá trị sớm bằng làm rõ điều kiện gọi, xác nhận điểm biên, thống nhất trạng thái chứng từ và sắp xếp bằng chứng cho người có quyền quyết định.

Đo thời gian giữa các mốc để biết nơi nào làm kết quả chậm. Không quy toàn bộ chậm cho đội phát triển hoặc giả định thêm người viết mã sẽ rút mọi mốc. Cũng không gán deadline mới cho chuyên gia chưa có xác nhận nguồn lực.

## 8. Giá trị học sớm và chi phí của việc chờ để học

### 8.1. Thông tin chỉ có giá trị nếu có thể đổi quyết định

Một thử nghiệm sớm có thể làm rõ khả năng cấu hình chặn API, nguồn chứng từ hoặc log. Nếu kết quả có thể khiến nhóm đổi phương án, phạm vi hoặc tránh một khoản đầu tư, nó có giá trị thông tin.

Một demo đẹp không làm đổi quyết định gì hoặc chỉ kiểm tra điều đã biết không tự đáng ưu tiên. Cần hỏi:

```text
Quyết định nào đang chờ?
Điều chưa biết nào có thể đổi lựa chọn?
Phép thử có phân biệt được các khả năng đó không?
Sau mỗi kết quả, tổ chức thật sự được phép và có thể làm gì?
Chi phí phép thử và giá trị bị dời trong lúc thử là gì?
```

Chưa có doanh thu trực tiếp không có nghĩa việc kiểm tra dữ liệu không có giá trị. Ngược lại, không nhận toàn bộ lợi ích sản phẩm vào một POC rồi nhận lại lần nữa ở triển khai.

### 8.2. Ví dụ giá trị kỳ vọng có điều kiện

Ví dụ riêng với giả định mạnh để hiểu cách tính:

- có 40% khả năng một lựa chọn đang xét không phù hợp; đây là xác suất giả lập, không được suy từ một nhãn “rủi ro cao”;
- nếu không biết trước, tổ chức có thể bỏ ra 20 triệu chi không cần thiết trong nhánh đó;
- phép thử một tuần tốn 3 triệu, giả định nhận diện chính xác nhánh không phù hợp và cho phép tránh toàn bộ 20 triệu mà không có chi phí thay thế khác;
- tuần thử làm dời một kết quả khác, mất giá trị bằng tiền 2 triệu theo cùng phạm vi;
- các nhánh còn lại không đổi.

```text
Khoản chi tránh được kỳ vọng = 0.40×20 = 8 triệu
Giá trị thông tin ròng theo giả định = 8 − 3 − 2 = 3 triệu
```

Phép thử có vẻ đáng làm trong mô hình đó. Không gọi 3 triệu là tiền chắc chắn sẽ thu. Nếu thử có thể sai, không phát hiện được vấn đề, kết quả không được dùng để đổi lựa chọn hoặc khoản 20 đã không thể tránh, phép tính phải đổi.

Giả định thử hoàn hảo thường không đúng trong thực tế; cần thiết kế kịch bản theo độ tin cậy của thử và quyết định sau kết quả khi điều đó trọng yếu. Bài chưa cung cấp dữ liệu để áp 40%/20 triệu cho phương án phiếu thật hoặc các CRM.

### 8.3. Không dùng CoD cao để cấm mọi thử nghiệm

Làm ngay không kiểm tra có thể tạo tác động sai hoặc phải làm lại lâu hơn. CoD của việc chờ thử là một phần so sánh với giá trị thông tin và rủi ro tránh được. Cần cùng góc nhìn, thời kỳ và khả năng hành động, không chọn trước kết luận “luôn thử” hoặc “luôn giao nhanh”.

Thử theo phạm vi nhỏ, đủ phân biệt giả định quan trọng, có tiêu chí và mốc xem lại. Nếu kết quả chưa đủ, báo chưa đủ kết luận; không đổi nó thành đã đạt chỉ để giữ lịch lộ trình.

## 9. Kiểm tra độ nhạy và ràng buộc trước khi chốt thứ tự

### 9.1. Một ước lượng thuận lợi không đủ cho kết luận chắc chắn

Với A bốn tuần, 6 triệu/tuần và B hai tuần, 4 triệu/tuần ở mục 5, B trước tạo thêm 4 triệu. Nếu giá trị định kỳ của B có khoảng có căn cứ 2–5 triệu/tuần, thứ tự có thể đổi.

Điểm hòa của phép đổi chỗ:

```text
cB×4 = 6×2
⇒ cB = 3 triệu/tuần
```

Trong các giả định còn giữ, B có giá trị dưới 3 thì A trước tốt hơn, trên 3 thì B trước tốt hơn, đúng 3 thì phần giá trị theo lịch bằng nhau. Cần làm rõ dữ kiện của B hoặc chấp nhận ưu tiên có điều kiện nếu khoảng hợp lý đi qua điểm hòa.

Khoảng 2–5 không tự là phân phối xác suất, trung bình 3.5 không tự là giá trị kỳ vọng. Không chọn 4 chỉ vì nó giữ thứ tự mong muốn. Cũng không khẳng định thứ tự luôn nhạy từ một kịch bản không được người quyết định chấp nhận; cần kiểm tra vùng giả định thật sự có căn cứ.

### 9.2. Tách chênh lệch có thể thay đổi và chi phí đã chìm

Nếu đã làm một phần A, quyết định là dùng nguồn lực từ hiện tại trở đi. Xem thời lượng còn lại, chi phí ngắt/khôi phục, phần giá trị đã tạo và ràng buộc cam kết. Không đưa toàn công sức đã trả trước vào mẫu số chỉ để tiếp tục A bằng mọi giá; cũng không bỏ qua chi phí chuyển việc thật sự còn ở phía trước.

Không đổi thứ tự liên tục theo mỗi bảng điểm mới. Mỗi lần chuyển có thể làm tăng việc dở dang, chậm cả hai và mất phần thời gian đã dùng để khởi động. Cập nhật lộ trình khi dữ kiện có ý nghĩa đổi, theo cơ chế được giao, thay vì biến tỷ số thành lệnh điều phối tự động.

### 9.3. Xem cả danh mục và điểm nghẽn

Một việc có CoD cao nhưng chưa sẵn nguồn dữ liệu có thể chưa bắt đầu được. Có thể ưu tiên làm rõ dữ liệu hoặc phần mở khóa, đồng thời dùng năng lực khác cho việc độc lập. Một việc ít giá trị trực tiếp nhưng giữ hệ thống không hỏng có thể là điều kiện để các giá trị khác tồn tại.

Danh sách cần thể hiện:

- điều kiện bắt buộc hoặc mốc có thẩm quyền;
- phụ thuộc kỹ thuật, nghiệp vụ và dữ liệu;
- nguồn lực hiếm, lịch sẵn sàng và khả năng làm song song;
- giá trị theo kết quả dùng được, không chỉ theo task;
- phần có thể tách mà không mất điều kiện đúng;
- dấu hiệu để xem lại ưu tiên.

Không xếp một hạng mục không có tiền quy đổi ở đáy chỉ vì chưa có số. Giữ tác động chất lượng, rủi ro và bằng chứng định tính phù hợp. Nếu phải dùng thang điểm tương đối, công bố giới hạn, không trộn với triệu/tuần của hạng mục khác trong cùng phép chia.

### 9.4. Dự báo thứ tự khác cam kết thời điểm

Một lịch ưu tiên có thể là đề xuất theo giả định nguồn lực và dữ liệu. Để thành kế hoạch có thể cam kết cần người thực hiện, năng lực, phạm vi, điều kiện và quyền đã được xác nhận. Bảng CoD không tự tạo deadline đã được nhận.

Giữ các lớp thông tin:

```text
Mục tiêu/kết quả mong muốn
Ước lượng CoD và hồ sơ giá trị tại ngày phân tích
Lịch đề xuất và giả định nguồn lực
Kế hoạch/cam kết đã được chấp nhận nếu có
Kết quả thực tế và dữ kiện cập nhật
```

Nếu dự báo đổi, ghi lý do và bản mới, không sửa lịch/mục tiêu cũ để biến chậm thành đúng kế hoạch. Nếu người có quyền thay phạm vi hoặc mốc, lưu quyết định tương ứng và tính lại các hệ quả.

## 10. Đo giá trị vận hành sớm với đúng chỉ số

### 10.1. Thời gian chờ của phiếu khác thời gian dự án chờ làm

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu khi số tiền hợp lệ và chứng từ đủ. Lúc phê duyệt xong khác lúc bắt đầu xử lý. Nếu cần đo chờ ở tiếp nhận/bổ sung, dùng chỉ số riêng có mốc rõ.

Ví dụ độc lập với các phép tính CoD, cùng ngày và múi giờ:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Trạng thái ở 11:00 | Giá trị đo được |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | đã bắt đầu | chờ đã kết thúc 30 phút |
| W2 | 08:10 | chưa bắt đầu | còn mở đã xác nhận | tuổi mở 170 phút; chờ đã kết thúc chưa có |

Không ghi W2 chờ bằng 0 hoặc cộng tuổi mở với chờ đã kết thúc như hai giá trị cùng loại. Nếu chỉ thiếu timestamp mà không biết trạng thái, chưa được tự gọi là đang mở.

Chậm triển khai cơ chế mới bốn tuần không có nghĩa mỗi phiếu chờ thêm bốn tuần. Muốn ước lượng tác động lên hàng đợi cần dữ liệu lưu lượng, năng lực người xử lý, làm lại và cơ chế phân công. Ngược lại, rút một tuần xây dựng không tự rút một tuần chờ của phiếu.

### 10.2. Sai cấp lần đầu và lỗi tiếp nhận

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu tiền hợp lệ, đủ chứng từ bị chọn sai cấp ngay lần đầu
  / số phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Trong tập tuần giả lập của mục 4, tỷ lệ đối chứng là `15/150 = 10%`, dự báo với cơ chế mới là `3/150 = 2%`. Chênh là 8 điểm phần trăm, hoặc giảm tương đối 80% trong mô hình; chưa phải kết quả đã đạt sau triển khai.

Sáu phiếu thiếu chứng từ bị chuyển tới cấp duyệt là vi phạm tiếp nhận riêng. Không đưa chúng vào mẫu số 150 phiếu đủ điều kiện để làm tỷ lệ thấp đi. Sửa cấp về sau không xóa cấp định tuyến lần đầu.

Nếu cấp lần đầu thiếu log, báo số đủ bằng chứng, số chưa xác định và độ bao phủ; không điền cấp mong đợi vào cấp thực tế. Mẫu số bằng không nghĩa chưa có dữ liệu đo trong tập đó, không phải 0% sai cấp.

### 10.3. Kiểm tra cơ chế giá trị thay vì chỉ nhìn ngày giao

Sau khi dùng lát sớm, đối chiếu:

| Giả định dự báo | Dữ kiện cần thu |
|---|---|
| khối lượng tương đương đi qua cơ chế mới | số phiếu, kênh, loại, trạng thái và mức áp dụng |
| lỗi/chuyển lại giảm như giả thuyết | cấp lần đầu, kết quả tiếp nhận, đối chứng và các thay đổi cùng kỳ |
| bớt 15/10 phút thao tác trên mỗi ca | đo thao tác có định nghĩa và cách lấy mẫu |
| tăng thêm 0.5 giờ giám sát/tuần | công sức vận hành thực, không chỉ thời gian hệ thống chạy |
| có người dùng công suất giải phóng | công việc được tiếp nhận hoặc khoản chi thật giảm nếu có |
| quy tắc được áp dụng đúng | ca bắt buộc, log, phiên bản và sự cố |

Một ngày giao sớm có thể làm nhóm học sớm rằng dữ liệu chưa đủ, dù lợi ích công suất chưa đạt như dự báo. Báo riêng kết quả học và kết quả vận hành; không nhận lợi ích dự báo như đã đạt chỉ vì công cụ được đưa vào dùng.

Cần đường cơ sở và dữ liệu trước/sau hoặc đối chứng phù hợp để đánh giá cải thiện. Loại phiếu, người xử lý, lịch làm và hỗ trợ pilot có thể khác; một chỉ số thấp hơn chưa tự chứng minh nguyên nhân là giải pháp. Bài chưa có dữ liệu để khẳng định giảm chờ thực hoặc tiết kiệm tiền thực.

## 11. Các tình huống độc lập trên lộ trình

### 11.1. Hoàn tiền: ưu tiên từ phơi nhiễm có căn cứ

Dữ kiện riêng: đơn hàng 900000 đồng có hai lần hoàn gốc R1 300000, R2 200000; R2 gửi lại cùng mã. Giả định hai lần gốc đã được ghi nhận thành công và không có khoản khác trong phạm vi. Số dư đúng là 400000, bản R2 gửi lại không tạo khoản hoàn thứ ba.

Nếu xem ưu tiên cơ chế chống lặp, cần tần suất yêu cầu gửi lại, mức thực sự bị hoàn lặp nếu không sửa, khả năng thu hồi và công sức đối soát. Không lấy giá trị đơn 900000 làm CoD mỗi ngày hoặc tự nhận 200000 tránh mất trên mọi bản gửi lại khi cơ chế cũ đã chặn đúng.

Có thể ưu tiên một biện pháp tạm có trách nhiệm để giảm phơi nhiễm trong khi xây cơ chế bền vững, nếu được cho phép và có cách vận hành thực. Nhưng kiểm tra thủ công một cờ đã điền chưa chứng minh chống lặp khi hai bản tới gần đồng thời; hệ thống thực thi phải bảo đảm phần khóa/trạng thái phù hợp.

Không cộng cùng khoản 200000 dưới cả “tránh mất” và “thu hồi” cho chính một tình huống. Giữ tiền đã ra, tiền thu hồi và tổn thất dự kiến thành những trạng thái có lịch khác nhau. Tiền hoàn hợp lệ không tự là chi phí tạo giải pháp; ngưỡng duyệt phiếu 20 triệu không được suy thành chính sách hoàn tiền.

### 11.2. Hai CRM: giá trị sớm phải cùng mức bao phủ

Bài Fit-Gap dùng CRM_A/CRM_B giả lập, độc lập với A/B tuần tự ở mục 5. Có thể so lịch một lát sử dụng cùng nhu cầu, dữ liệu và mức bao phủ, gồm chi phí lấp gap và thời gian chuyển dữ liệu.

Một CRM demo được ngay không tự tạo giá trị sớm nếu chưa có lịch sử khách hàng hoặc người sử dụng. Một CRM cần mở rộng có thể có một lát cấu hình nhỏ dùng được trước, nhưng cần xác nhận phần nào thực sự có giá trị độc lập. `UNKNOWN` là thiếu bằng chứng, không tự là không đáp ứng hoặc có thể tạo lợi ích ngay.

Hai CRM là các phương án thay thế; không cộng toàn lợi ích của cả hai để lập một lộ trình chỉ chọn một bên. Nếu đề xuất kết hợp, mô tả lại gói, dữ liệu và lợi ích không trùng. Bài không gán tính năng, giá hay lịch cho một sản phẩm thật.

### 11.3. Ba hồ sơ nhà cung cấp: khẩn cấp không bù điều kiện

Bài lựa chọn dùng ba hồ sơ NCC_1, NCC_2, NCC_3, độc lập với hai CRM. Giả định NCC_1 và NCC_3 đã chứng minh đủ điều kiện; NCC_2 chưa chứng minh đủ. Loại NCC_2 trước khi chấm trong vòng hiện tại.

Lời hứa giao sớm hoặc CoD cao của việc chờ không làm NCC_2 tự đủ điều kiện. Không cho điểm giao hàng cao để bù, cũng không cho điểm 0 rồi đưa vào xếp hạng như đã được chấm. Nếu cơ chế đánh giá cho bổ sung, việc xác minh điều kiện có thể được ưu tiên khi nó hỗ trợ quyết định, nhưng chỉ chấm sau khi người có quyền xác nhận đủ.

Mốc hết hiệu lực báo giá hoặc lịch nhà cung cấp phải có nguồn thực nếu dùng như tính nhạy thời gian. Không tạo một hạn chót giả để thúc ép lựa chọn. Chọn bên cung cấp, cho phép dùng giải pháp và thay chính sách là những quyền có thể khác nhau.

### 11.4. API giao hàng: học và khôi phục sớm không phải xử lý nhiều bản hơn

Đối soát theo cặp mã vận đơn–mã sự kiện. Giả định WB001 có nguồn kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ; thực nhận E1, E3, E3 gửi lại rồi E2.

E3 lặp không tăng số sự kiện duy nhất hoặc được áp tác động lần hai. E2 chưa nhận sau E3 có thể đến muộn; khi tới cần khép khoảng trống theo hợp đồng, không chọn trạng thái chỉ từ dòng nhận cuối. Muốn nghi thất lạc cần nguồn kỳ vọng và mốc chờ đã thống nhất. Một bản nhận thiếu `eventId` khác sự kiện hoàn toàn chưa nhận.

CoD của cơ chế đối soát có thể liên quan tới giờ xử lý thủ công còn tiếp diễn, trạng thái chưa xác định hoặc tác động nghiệp vụ khác có bằng chứng. Đếm bốn lần nhận không chứng minh bốn kết quả giao hàng tạo giá trị. Không lấy tổng giá trị hàng hóa nhân mọi bản đến muộn thành thiệt hại nếu không có quan hệ đã chứng minh.

Một thử nghiệm nhỏ có thể làm rõ khóa, lịch sử và thứ tự trước khi đầu tư rộng. Một lát vận hành sớm vẫn cần cơ chế đối soát/khôi phục cho phạm vi đó. Phát lại hàng loạt có thể tạo tác động lặp nếu phần chống trùng chưa đủ; việc “nhận nhanh hơn” chưa tự là giá trị khi dữ liệu bị xử lý sai.

## 12. Quy trình phân tích và đưa vào lộ trình

### 12.1. Các bước đề xuất

1. Xác định kết quả dùng được của từng hạng mục, quyền và điều kiện bắt buộc.
2. Chốt lịch tham chiếu khả thi, khoảng trì hoãn và kỳ đánh giá chung.
3. Lập hồ sơ giá trị theo thời gian, mức áp dụng và phần chi phí thay đổi theo lịch.
4. Tách tiền, công suất, chất lượng; loại trùng lợi ích giữa task, lát và dự án.
5. Xác định thời lượng, nguồn lực, thời gian chờ ngoài đội và phụ thuộc.
6. So các lịch khả thi; dùng tỷ số khi các giả định phù hợp, kiểm tra hạn chót hoặc dạng phi tuyến riêng.
7. Xét lát sớm và việc học có thể thay đổi quyết định.
8. Kiểm tra độ nhạy của giá trị, thời lượng, lịch dùng và kịch bản.
9. Trình khuyến nghị thứ tự/phạm vi, giới hạn, điều kiện và dấu hiệu xem lại.
10. Đối chiếu thực tế sau sử dụng, cập nhật hồ sơ giá trị và lộ trình có phiên bản.

Không nhất thiết phải quy mọi tác động thành tiền để bắt đầu. Khi thông tin chưa đủ, giữ trạng thái chưa định lượng, lý do và việc cần xác minh; không gán CoD bằng 0 chỉ vì chưa đo được.

### 12.2. Thẻ CoD đề xuất

```text
itemId, phiên bản, chủ sở hữu:
Kết quả nghiệp vụ/lát dùng được:
Điều kiện bắt buộc và quyền áp dụng:
Nguồn dữ liệu, đường cơ sở và đối chứng:
Lịch sớm/muộn khả thi, mốc bắt đầu giá trị:
Hồ sơ giá trị theo kỳ, đơn vị và mức áp dụng:
Chi phí kéo dài, tăng tốc và phần đã nằm trong giá trị ròng:
Thời lượng, nguồn lực hiếm, phụ thuộc:
Phần tiền / công suất / chất lượng / học được:
CoD trong khoảng và kỳ được xét:
Tỷ số ưu tiên nếu dùng, đơn vị và giả định:
Độ nhạy, phần chưa biết và cách kiểm tra:
Thứ tự/phạm vi được đề xuất và lý do:
Người xác nhận, người quyết định, lịch đã nhận nếu có:
Ngày chốt dữ kiện, điều kiện xem lại và kế hoạch đo:
```

### 12.3. Khuyến nghị mẫu có giới hạn

Cho bài A/B độc lập ở mục 5:

> Đề xuất B trước A với một đội tuần tự trong phạm vi 10 tuần. Dưới giả định hai hạng mục độc lập, thời lượng 2/4 tuần và giá trị ròng định kỳ B/A là 4/6 triệu/tuần, lịch B→A tạo phần giá trị 56 triệu so với 52 triệu của A→B. Lựa chọn nhạy nếu giá trị B giảm dưới 3 triệu/tuần hoặc phụ thuộc/nguồn lực thay đổi. Cần xác nhận dữ liệu và lịch thực hiện trước khi coi các mốc là kế hoạch đã cam kết.

Khuyến nghị cho tình huống phiếu phải dùng mô hình giờ công của chính nó, không sao chép 56 triệu từ ví dụ độc lập. Người có quyền xem bằng chứng, ưu tiên và điều kiện để quyết định; tỷ số không tạo quyền triển khai hoặc đổi ngưỡng.

## 13. Bài tập

### Bài 1 — Định nghĩa khoảng trì hoãn

Một người nói: “Dự án có lợi ích 100 triệu nên chậm ba tuần mất 300 triệu”. Chỉ ra thông tin còn thiếu. Viết thẻ ngắn có lịch sớm/muộn khả thi, kỳ đánh giá, hồ sơ giá trị, đơn vị và phần chi phí liên quan.

Nếu 100 triệu là lợi ích một lần vẫn được nhận đủ nhưng muộn, có được tự nhân số tuần không? Nếu deadline chỉ do một nhóm mong muốn, có được coi là mức phạt hợp đồng không?

### Bài 2 — Tính giá trị sớm của tình huống phiếu

Dùng dữ kiện tuần: tránh 12 ca chuyển sai cấp, bớt 15 phút/ca; tránh 6 lượt chuyển phiếu thiếu chứng từ, bớt 10 phút/lượt; tăng thêm 0.5 giờ giám sát. Đơn giá công suất 200000 đồng/giờ.

1. Tính giờ gộp, giờ ròng và giá trị quy đổi mỗi tuần.
2. Với cùng 12 tuần, dùng đầu tuần 5 so với đầu tuần 9, tính hai kết quả và chênh.
3. Có được gọi chênh đó là tiền lương đã tiết kiệm hoặc thêm tiền từ số ca tránh được không?
4. Đổi sang hai tuần áp dụng đầu 50%, sau đó 100%, xét chỉ tuần 1–8: tính lại lịch sớm và nêu phần ngoài kỳ.

### Bài 3 — Xếp hai hạng mục độc lập

Dùng A bốn tuần, 6 triệu/tuần; B hai tuần, 4 triệu/tuần. Cùng một đội tuần tự, giá trị chỉ sau hoàn tất, kỳ chung 10 tuần, các giả định còn lại như bài.

1. Tính phần giá trị của hai lịch A→B/B→A và chênh lệch.
2. Tính tỷ số và nêu vì sao nó không phải ROI.
3. Nếu B phụ thuộc A thì thứ tự tỷ số có được áp thẳng không?
4. Nếu cB có khoảng 2–5, tìm điểm hòa và nêu giới hạn kết luận.
5. Nếu WSJF dùng điểm tương đối, có nhân kết quả với tuần để ra triệu tiền mất được không?

### Bài 4 — Hạn chót, tăng tốc và học sớm

1. Một cơ hội chỉ tạo 20 triệu một lần nếu hoàn tất tới hết tuần 6, tuần 7 không còn cơ hội. So tuần 5→6 và tuần 6→7 trong mô hình đơn giản đã nêu.
2. Ví dụ dùng đầu tuần 3 thay vì 6 tới hết tuần 12: giá trị tiền ròng mới 6 triệu/tuần, chưa gồm phí cũ; phí cũ tránh thêm ba tuần, 4 triệu/tuần; tăng tốc tốn thêm 8 triệu. Tính chênh và nêu khoản không được cộng lại.
3. POC một tuần tốn 3 triệu, làm dời giá trị 2 triệu; giả định 40% tránh được chi không cần thiết 20 triệu nhờ thử hoàn hảo. Tính giá trị thông tin kỳ vọng và nêu ít nhất hai giả định cần kiểm tra.

### Bài 5 — Giữ điều kiện đúng và đo thực tế

1. Đề xuất giao riêng chọn cấp trước, chưa có bước chứng từ, để nhận giá trị sớm. Vì sao chưa phải lát dùng được cho nhu cầu?
2. Nêu đầu ra cho tiền lẻ, thiếu chứng từ, `19999999/FULL` và `20000000/FULL`.
3. W1 vào 08:00, bắt đầu 08:30; W2 vào 08:10 còn mở đã xác nhận lúc 11:00: tính chỉ số, phân biệt với bốn tuần trì hoãn dự án.
4. Tính tỷ lệ 15/150 và 3/150 trong mô hình, xử lý nhóm thiếu chứng từ và log cấp lần đầu vắng thế nào?
5. Trong bài hoàn tiền, CRM, ba hồ sơ và API, nêu một phát biểu CoD/giá trị sớm cần tránh vì thiếu căn cứ hoặc trộn dữ kiện.

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

Chưa biết 100 triệu thuộc kỳ nào, là lợi ích một lần hay định kỳ, gộp hay ròng, có áp dụng/lịch gì và giá trị đổi ra sao khi chậm. Cần lịch khả thi, mốc dùng được, cùng đối chứng/kỳ và phần chi phí tăng tốc/kéo dài nếu có.

Không nhân khoản một lần vẫn nhận đủ với số tuần. Chênh có thể do thời điểm, rủi ro hoặc chi phí khác cần mô hình. Deadline mong muốn không tự tạo phạt hợp đồng; chỉ đưa hệ quả có nguồn và phạm vi được xác nhận vào mô hình.

### Đáp án Bài 2

Chuyển sai cấp cho `12×15/60 = 3` giờ; nhóm chứng từ cho `6×10/60 = 1` giờ; gộp 4, ròng 3.5 giờ/tuần, quy đổi 0.7 triệu/tuần.

Lịch đầu tuần 5 có 8 tuần hưởng: 28 giờ ròng, 5.6 triệu. Lịch đầu tuần 9 có 4 tuần: 14 giờ, 2.8 triệu. Chênh là 14 giờ, 2.8 triệu công suất quy đổi, chưa là tiền chi giảm. Số ca nguồn không tạo khoản tiền thứ hai khi chính giờ từ các ca đó đã được định giá.

Ở nhánh hai tuần đầu 50%, lịch dùng từ tuần 5 tới hết tuần 8 cho `2×1.5+2×3.5 = 10` giờ ròng, quy đổi 2 triệu. Lịch dùng tuần 9 chưa có lợi ích trong cửa sổ 1–8; chưa xét sau tuần 8 không có nghĩa mất toàn bộ giá trị về sau.

### Đáp án Bài 3

A→B: A hoàn tất cuối tuần 4, nhận `6×6 = 36`; B hoàn tất cuối tuần 6, nhận `4×4 = 16`; tổng 52 triệu. B→A: B nhận `8×4 = 32`, A `4×6 = 24`, tổng 56; B trước hơn 4 triệu trên phần giá trị đổi theo lịch.

Tỷ số A = 1.5, B = 2.0, ưu tiên B trong giả định của phép so. Đây là mức giá trị mất mỗi tuần chia thời lượng, không phải lợi nhuận trên tiền đầu tư; nếu dùng triệu/tuần và tuần thì đơn vị là triệu/tuần².

Nếu B phụ thuộc A, B trước không khả thi; phải xét mạng phụ thuộc, kết quả gói và các lịch được phép. Điểm hòa cB = 3 triệu/tuần trong các giả định còn lại. Khoảng 2–5 đi qua ngưỡng nên thứ tự nhạy, cần dữ kiện/ưu tiên có căn cứ; không gán xác suất từ khoảng.

WSJF điểm tương đối không tự là tiền/tuần hoặc tuần lịch. Không nhân với tuần để báo triệu mất; giữ thang, lý do và giới hạn, hoặc xây mô hình tiền theo lịch riêng khi có dữ kiện.

### Đáp án Bài 4

Ở phần giá trị một lần, tuần 5 và 6 đều nhận 20 nên chênh 0 nếu mọi phần khác giữ nguyên, chưa chiết khấu. Tuần 6→7 làm mất 20 của cửa sổ đó. Không mất 20 mỗi tuần. Rủi ro trễ thực tế và chuẩn bị trước khi dùng vẫn cần xét để chọn biên thời gian.

Nhận sớm ba tuần giá trị là 18 triệu, tránh thêm phí cũ 12, trừ tăng tốc 8 cho chênh ròng 22 triệu. Không cộng lại 18 vào 22. Nếu 6 triệu đã bao gồm phí cũ tránh được thì không cộng 12 lần nữa; trong đề đã tách rõ.

Giá trị thông tin kỳ vọng của POC là `0.40×20−3−2 = 3` triệu. Cần xác suất có căn cứ, thử có thể nhận diện nhánh, quyết định sau thử được đổi và khoản chi còn tránh được; nếu thử sai hoặc cần thêm chi phí thay thế thì mô hình đổi. 3 là kỳ vọng theo giả định, chưa là tiền chắc chắn.

### Đáp án Bài 5

Chọn cấp khi chưa kiểm tra chứng từ có thể tạo công việc trái điều kiện. Lát dùng được phải giữ tiền → chứng từ → cấp cho phạm vi thực sự được sử dụng, có người, dữ liệu và log phù hợp. Có thể thu hẹp phạm vi đơn vị/kênh đã được chốt, không bỏ điều kiện bắt buộc của phiếu trong phạm vi đó.

Tiền lẻ bị dừng ở tiền, không làm tròn; tiền hợp lệ thiếu chứng từ trả bổ sung, chưa chọn cấp. `19999999/FULL` thuộc trưởng bộ phận, `20000000/FULL` thuộc giám đốc. Chọn cấp chưa có nghĩa đã phê duyệt/thanh toán.

W1 chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút, chưa có chờ đã kết thúc. Chậm dự án bốn tuần không tự làm mỗi phiếu chờ thêm bốn tuần; cần dữ liệu quy trình để đánh giá tác động. Không dùng tuổi mở như thời gian chờ đã kết thúc hoặc gán 0.

Mô hình tỷ lệ là đối chứng 10%, dự báo 2%, chênh 8 điểm phần trăm/giảm tương đối 80%; chưa có số thực sau triển khai. Nhóm thiếu chứng từ bị chọn cấp theo dõi vi phạm tiếp nhận riêng; log lần đầu vắng là chưa xác định, báo độ bao phủ, không coi đúng theo kỳ vọng.

Phát biểu cần tránh có thể là: “mỗi tuần chậm chống lặp mất toàn giá trị đơn 900000”; “demo CRM xong là đã có lợi ích”; “NCC_2 giao nhanh nên được bỏ điều kiện”; hoặc “bốn bản tin E1/E3/E3/E2 tạo bốn kết quả nghiệp vụ”. Cần dữ kiện đối chứng, phạm vi và đơn vị đúng; ba hồ sơ phải loại bên chưa chứng minh đủ trước khi chấm, bản trùng không thành kết quả mới, E2 chưa nhận cần nguồn kỳ vọng/mốc chờ trước khi nghi thất lạc.

## 15. Những lỗi làm ưu tiên thiếu căn cứ

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Giá trị tổng được gọi là CoD mỗi tuần | thiệt hại bị nhân sai | xác định hồ sơ theo thời gian và đơn vị |
| Mốc sớm không khả thi | giá trị tưởng có thể tránh bị phóng đại | so lịch có căn cứ và nêu lịch giả định riêng |
| Hoàn thành mã bằng bắt đầu giá trị | bỏ chờ dữ liệu/người dùng/tích hợp | lập đủ mốc dùng thực và áp dụng |
| Dùng một rate cho cửa sổ/hạn chót | thứ tự sai ở gần mốc | mô hình giá trị theo lịch, phần một lần riêng |
| Chỉ nhìn CoD tuyệt đối | việc dài có thể làm nhiều giá trị khác chờ | so lịch và thời lượng/ràng buộc |
| Tỷ số thay mọi phụ thuộc | chọn lịch không thể làm | xét nguồn lực, kỹ năng và mạng phụ thuộc |
| Điểm tương đối được đổi thành tiền | báo con số không có nguồn | giữ thang tương đối hoặc lập mô hình tiền riêng |
| Phần kỹ thuật nào cũng nhận toàn lợi ích | danh mục bị tính trùng | gắn giá trị với lát dùng được và quan hệ đóng góp |
| Tăng tốc bằng bỏ quy tắc/chất lượng | không còn cùng kết quả để so | giữ điều kiện bắt buộc, thu hẹp phạm vi có quyền |
| Gọi công suất quy đổi là tiền thu | sai đánh giá khả năng chi trả | tách tiền, công suất và chất lượng |
| Không tính nguồn lực làm việc khác bị chậm | tăng tốc một việc làm mất giá trị hệ thống | xét lịch toàn nhóm và chi phí cơ hội |
| Bỏ phần giá trị học được | làm ngay có thể tạo chi phí sai lớn hơn | so giá trị thông tin với công sức và trì hoãn |
| Dự báo thành deadline đã nhận | nguồn lực và quyền bị suy rộng | ghi lịch đề xuất, điều kiện và cam kết riêng |
| Đo ngày giao rồi tuyên bố giảm chờ | thiếu bằng chứng tác động thực | theo dõi chỉ số vận hành và đối chứng |

Ưu tiên theo thời gian cần giữ rõ lịch khả thi, hồ sơ giá trị và điều kiện tạo kết quả. Một con số CoD hữu ích khi nó giải thích được chênh lệch giữa các lựa chọn, phần nào còn là giả định và dữ kiện nào có thể khiến thứ tự cần thay đổi.