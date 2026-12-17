# Nhận diện nghịch lý Simpson, mùa vụ và thay đổi cơ cấu người dùng

> **Trọng tâm bài học:** Nhận diện khi tỷ lệ tổng bị chi phối bởi nghịch lý Simpson, nhịp mùa vụ hoặc thay đổi cơ cấu người dùng trước khi quyết định điều chỉnh sản phẩm. **Nguyên tắc cốt lõi:** Luôn đọc đồng thời tử số, mẫu số, tỷ lệ trong nhóm, trọng số và cửa sổ quan sát; chuẩn hóa giúp so sánh trên cùng nền nhưng không tự chứng minh quan hệ nhân quả.

## Mục tiêu học tập

- Giải thích vì sao tỷ lệ tổng là trung bình có trọng số, không phải trung bình đơn giản của các tỷ lệ nhóm.
- Nhận diện một trường hợp đảo chiều Simpson và phân biệt nó với dao động ngẫu nhiên.
- Tách biến động trong nhóm khỏi biến động cơ cấu bằng một phép chuẩn hóa minh bạch.
- Chọn cửa sổ so sánh phù hợp khi có mùa vụ, độ trễ chuyển đổi và dữ liệu chưa đủ tuổi.
- Biến phát hiện thành giả thuyết và bước kiểm chứng, thay vì suy diễn ngay thành quan hệ nhân quả.

## Vì sao PM cần đọc số liệu ở nhiều lớp?

Một tỷ lệ toàn sản phẩm có thể giảm ngay cả khi tỷ lệ của từng nhóm người dùng đều tăng. Một biểu đồ đi xuống vào cuối tuần có thể phản ánh nhịp sử dụng quen thuộc, không phải trải nghiệm vừa hỏng. Một chiến dịch thu hút nhiều người mới có thể kéo giảm tỷ lệ chuyển đổi chung dù sản phẩm phục vụ cả người mới và người cũ tốt hơn trước.

Nếu chỉ nhìn đường tổng, Product Manager có thể gỡ một cải tiến hữu ích, ưu tiên sai vấn đề hoặc định vị sản phẩm theo nhóm khách hàng không còn chiếm phần lớn lưu lượng. Nếu chỉ chọn các phân khúc đẹp, PM cũng có thể che khuất sự suy giảm thật của kết quả kinh doanh. Cần hiểu đồng thời hiệu quả trong nhóm, tỷ trọng nhóm và nhịp thời gian trước khi đổi lộ trình hay quyết định ra mắt.

Tất cả số liệu trong bài là dữ liệu giả định để học, không phải kết quả của một sản phẩm thực tế.

## 1. Ba hiện tượng cần phân biệt

| Hiện tượng | Điều đang xảy ra | Câu hỏi chẩn đoán |
|---|---|---|
| Nghịch lý Simpson | Hướng so sánh ở mức gộp đảo ngược hướng so sánh trong các nhóm được xét | Khi tách theo một yếu tố liên quan, chiều tăng hoặc giảm có đổi không? |
| Mùa vụ | Hành vi có nhịp lặp theo lịch hoặc chu kỳ sử dụng, chẳng hạn ngày trong tuần hoặc mùa tuyển sinh | Những thời điểm tương đương trong chu kỳ trước diễn biến thế nào? |
| Thay đổi cơ cấu người dùng | Tỷ trọng người dùng giữa các nhóm thay đổi, làm thay đổi mức trung bình toàn bộ | Nhóm nào đang chiếm nhiều hoặc ít mẫu số hơn trước? |

Ba hiện tượng có thể xuất hiện cùng lúc. Chẳng hạn, cuối tuần có nhiều người mới hơn; nhóm này có tỷ lệ hoàn tất thấp hơn nhóm cũ. Khi đó nhịp lịch và cơ cấu người dùng cùng tác động lên tỷ lệ tổng.

Thay đổi cơ cấu không luôn tạo ra nghịch lý Simpson. Nó có thể chỉ làm mức tăng nhỏ đi, làm mức giảm lớn hơn hoặc không làm đổi chiều. Một lần đảo chiều giữa hai kỳ cũng chưa đủ chứng minh có mùa vụ. Mùa vụ cần được đánh giá qua các chu kỳ lặp lại và hiểu biết về bối cảnh sử dụng.

## 2. Bắt đầu từ một chỉ số được định nghĩa rõ

Giả sử PM phụ trách ứng dụng đặt lịch dịch vụ. Chỉ số đang xem là:

> Tỷ lệ người dùng đủ điều kiện tạo được ít nhất một yêu cầu đặt lịch hợp lệ trong vòng 7 ngày kể từ lần đầu xem danh sách dịch vụ ở kỳ phân tích.

Để đọc đúng chỉ số, nhóm thống nhất các quy ước:

| Thành phần | Quy ước trong ví dụ |
|---|---|
| Đơn vị phân tích | Người dùng, không phải lượt xem hay phiên |
| Điều kiện vào mẫu số | Có lần xem danh sách đủ điều kiện trong kỳ; loại tài khoản kiểm thử theo quy tắc nhất quán |
| Mốc bắt đầu | Lần xem đủ điều kiện đầu tiên của người dùng trong kỳ |
| Điều kiện vào tử số | Có ít nhất một yêu cầu hợp lệ trong cửa sổ 7 ngày kể từ mốc bắt đầu |
| Chống đếm trùng | Một người dùng đóng góp tối đa một đơn vị vào tử số và mẫu số của một kỳ |
| Phân nhóm | Người mới hoặc người quay lại, xác định từ lịch sử trước mốc bắt đầu |
| Kỳ được báo cáo | Kỳ vào mẫu số, không phải kỳ mà yêu cầu cuối cùng được tạo |
| Độ chín dữ liệu | Chỉ so sánh các kỳ đã có đủ 7 ngày quan sát cho mọi người dùng, cộng khoảng chờ dữ liệu đến muộn nếu cần |

Một người có thể xuất hiện ở cả hai kỳ khác nhau; điều đó không làm sai phép tính mô tả. Tuy nhiên, khi kiểm định thống kê, cần xử lý sự phụ thuộc giữa các quan sát lặp của cùng người dùng.

Không trộn cách tính “người đã tạo yêu cầu trong tuần / người xem trong tuần” với cách tính theo cửa sổ 7 ngày. Ở cách thứ nhất, tử số có thể chứa người bắt đầu từ tuần trước; ở cách thứ hai, tử số được gắn đúng về nhóm người bắt đầu tương ứng. Hai chỉ số trả lời hai câu hỏi khác nhau.

Việc thống nhất định nghĩa phải đi trước việc tìm lời giải thích. Nếu kỳ A dùng người dùng còn kỳ B dùng phiên, một phép chuẩn hóa cơ cấu đẹp đến đâu cũng không cứu được so sánh đó.

## 3. Cơ chế của tỷ lệ tổng: mẫu số tạo ra trọng số

Với nhóm `g` trong kỳ `t`, đặt:

- `n(g,t)`: số người dùng đủ điều kiện của nhóm.
- `y(g,t)`: số người dùng đạt kết quả trong nhóm.
- `r(g,t) = y(g,t) / n(g,t)`: tỷ lệ trong nhóm.
- `w(g,t) = n(g,t) / N(t)`: tỷ trọng mẫu số của nhóm trong toàn bộ kỳ.

Khi các nhóm không chồng lấn và bao phủ toàn bộ mẫu số:

```text
N(t) = tổng n(g,t)
R(t) = tổng y(g,t) / tổng n(g,t)
     = tổng [w(g,t) × r(g,t)]

tổng w(g,t) = 1
```

Tỷ lệ tổng thay đổi khi tỷ lệ của nhóm thay đổi, khi trọng số thay đổi hoặc khi cả hai cùng thay đổi.

Hai quy tắc tính toán quan trọng:

1. Muốn gộp các nhóm, cộng tử số và mẫu số rồi chia. Không lấy trung bình đơn giản các phần trăm nếu mẫu số khác nhau.
2. Muốn giải thích cơ cấu của một tỷ lệ, dùng tỷ trọng của chính mẫu số chỉ số đó. Tỷ trọng lượt tải ứng dụng không phải trọng số phù hợp cho tỷ lệ chuyển đổi của người đã xem danh sách.

Với các chỉ số khác cũng phải xác định lại đơn vị và trọng số. Trung bình số yêu cầu trên người dùng khác với trung bình giá trị trên mỗi yêu cầu; trung vị không thể gộp bằng công thức trung bình có trọng số ở trên.

## 4. Sản phẩm mẫu: từng nhóm tốt hơn nhưng toàn bộ lại kém đi

Nhóm sản phẩm so sánh hai kỳ đã có đủ cửa sổ quan sát. Mỗi người được phân loại tại mốc bắt đầu, tránh dùng kết quả tương lai để quyết định họ thuộc nhóm nào.

| Kỳ | Nhóm | Người đủ điều kiện | Người tạo yêu cầu hợp lệ | Tỷ lệ nhóm | Tỷ trọng mẫu số |
|---|---|---:|---:|---:|---:|
| A | Người mới | 100 | 40 | 40% | 10% |
| A | Người quay lại | 900 | 630 | 70% | 90% |
| A | Tổng | 1.000 | 670 | 67% | 100% |
| B | Người mới | 800 | 400 | 50% | 80% |
| B | Người quay lại | 200 | 160 | 80% | 20% |
| B | Tổng | 1.000 | 560 | 56% | 100% |

### Đọc ở mức tổng

```text
Kỳ A: 670 / 1.000 = 67%
Kỳ B: 560 / 1.000 = 56%
Thay đổi: 56% − 67% = −11 điểm phần trăm
```

Đây là giảm 11 **điểm phần trăm**, không phải giảm 11% tương đối. Mức giảm tương đối là `11 / 67 ≈ 16,4%`.

### Đọc trong từng nhóm

- Người mới: từ 40% lên 50%, tăng 10 điểm phần trăm.
- Người quay lại: từ 70% lên 80%, tăng 10 điểm phần trăm.

Cả hai nhóm đều có tỷ lệ cao hơn, nhưng tỷ lệ tổng thấp hơn. Đây là đảo chiều Simpson trong cách phân nhóm đang xét.

### Điều gì tạo ra đảo chiều?

Kỳ A chủ yếu là người quay lại, nhóm vốn có tỷ lệ cao. Kỳ B chủ yếu là người mới, nhóm vẫn có tỷ lệ thấp hơn dù đã tiến bộ. Sự dịch chuyển từ tỷ trọng 10% lên 80% của người mới đủ lớn để kéo tỷ lệ gộp xuống.

Không có phép tính nào mâu thuẫn ở đây. Hai tầng trả lời hai câu hỏi:

- Mức tổng: Với cơ cấu thực sự của từng kỳ, bao nhiêu người đạt kết quả?
- Mức nhóm: Trong các nhóm có cùng nhãn phân loại, tỷ lệ quan sát thay đổi thế nào?

Kết quả tổng giảm là thật: số người tạo yêu cầu giảm từ 670 còn 560 trong mẫu này. Cải thiện tỷ lệ quan sát ở từng nhóm cũng là thật. Nhưng bảng chưa chứng minh một bản phát hành đã gây ra cải thiện, hay chiến dịch thu hút người mới đã gây ra toàn bộ mức giảm. Có thể còn thay đổi về kênh, nhu cầu, thiết bị, chất lượng nhà cung cấp hoặc cách đo bên trong mỗi nhóm.

**Kết luận có trách nhiệm:** “Tỷ lệ gộp giảm 11 điểm phần trăm trong khi cả hai nhóm tăng 10 điểm phần trăm. Tỷ trọng người mới tăng mạnh là yếu tố cơ cấu cần tách riêng khi đánh giá. Chưa đủ bằng chứng quy kết hiệu ứng cho bản phát hành.”

### Sản phẩm đầu ra: phiếu chẩn đoán gửi nhóm ra mắt

Phiếu dưới đây là đầu ra hoàn chỉnh cho kịch bản ứng dụng đặt lịch, dùng đúng bảng A/B phía trên. PM cần quyết định có đổi phạm vi ra mắt hay không; phiếu không thay quyền phê duyệt của nhóm sản phẩm bằng một phép tính.

| Trường trong phiếu | Nội dung đã điền |
|---|---|
| Câu hỏi quyết định | Có đủ bằng chứng để quy mức giảm tỷ lệ tạo yêu cầu 7 ngày cho bản phát hành và đổi phạm vi ra mắt không? |
| Phạm vi đầu vào | Hai kỳ hoàn chỉnh A/B; mỗi kỳ 1.000 người; nhóm mới/quay lại xác định trước mốc vào mẫu; dùng cùng định nghĩa và cửa sổ đã chín |
| Kết quả thực tế | A: 670/1.000 = 67%; B: 560/1.000 = 56%; giảm 11 điểm phần trăm và giảm 110 người đạt kết quả |
| Kiểm tra trong nhóm | Nhóm mới tăng 40% → 50%; quay lại tăng 70% → 80%; cả hai cùng tăng 10 điểm phần trăm |
| Cơ cấu và chuẩn hóa | Tỷ trọng người mới 10% → 80%; B theo cơ cấu A = 77%; phần trong nhóm +10, phần cơ cấu −21, cộng lại −11 điểm phần trăm |
| Phân loại phát hiện | Có đảo chiều Simpson mô tả theo nhóm mới/quay lại; chưa xác nhận mùa vụ hoặc hiệu ứng nhân quả của bản phát hành |
| Hành động hiện tại | Không kết luận rollback chỉ từ mức giảm gộp; đồng thời không tuyên bố cải tiến thành công. Kiểm tra lỗi thực tế ngay nếu có tín hiệu sự cố, độc lập với phân rã số học |
| Việc cần kiểm chứng | Người phân tích đối chiếu độ phủ sự kiện và cơ cấu kênh trong nhóm mới; PM kiểm tra giả thuyết nguồn cung với nhóm vận hành; đọc thêm tỷ lệ yêu cầu được chấp nhận, lịch diễn ra và hủy |
| Điều kiện chốt tiếp | Ghi nhận kết quả kiểm tra đo lường, lịch và chất lượng sau chuyển đổi; muốn tuyên bố hiệu quả bản phát hành phải có thiết kế đối chứng phù hợp, không chỉ bảng trước/sau |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ tỷ lệ thực tế cạnh tỷ lệ chuẩn hóa.** Số 56% trả lời giá trị đang tạo ra với người dùng thật; số 77% giúp so sánh cùng nền. Chỉ giữ một số sẽ che một nửa vấn đề.
2. **Đóng băng nhãn nhóm ở mốc bắt đầu và trọng số tham chiếu A.** Cách này tránh phân nhóm theo kết quả tương lai và cho phép người khác tái lập đúng phép phân rã; nó không loại bỏ mọi yếu tố gây nhiễu.
3. **Tách phát hiện, giả thuyết và quyết định.** Simpson là mô tả đã kiểm tra được bằng số học; chất lượng thu hút và nguồn cung là giả thuyết; thay đổi phạm vi ra mắt cần thêm bằng chứng về giá trị và rủi ro.

**Quy tắc nghiệm thu phiếu theo Given–When–Then:**

| Given — điều kiện | When — tình huống | Then — đầu ra bắt buộc |
|---|---|---|
| Nhóm bao phủ toàn bộ mẫu, không chồng lấn và đủ tuổi dữ liệu | Tổng giảm nhưng từng nhóm tăng như bảng A/B | Gắn nhãn đảo chiều Simpson; công bố cả kết quả thực tế, cơ cấu tham chiếu và kết quả chuẩn hóa |
| Một nhóm chưa đủ cửa sổ 7 ngày hoặc dữ liệu đến muộn chưa đầy đủ | Đến thời điểm họp ra mắt | Đánh dấu kỳ chưa chín, chưa dùng để kết luận xu hướng 7 ngày; chỉ báo chỉ số cửa sổ ngắn nếu tính lại nhất quán và đổi nhãn |
| Kỳ B có nhóm mới mà A không có, hoặc một nhóm có mẫu số bằng 0 | Chuẩn hóa yêu cầu tỷ lệ của nhóm chưa quan sát | Ghi tỷ lệ không xác định, không điền 0%; báo phần nhóm chung và tỷ lệ bao phủ ở từng kỳ, mô tả nhóm mới riêng |
| Có lỗi đặt lịch tái hiện được ảnh hưởng người dùng | Tỷ lệ chuẩn hóa vẫn tăng | Chuyển xử lý sự cố theo mức ảnh hưởng; không dùng chỉ số chuẩn hóa để phủ nhận lỗi |

Nhánh ngoại lệ về nhóm mới đặc biệt quan trọng: một báo cáo phần chung có thể hoàn toàn đúng nhưng không đại diện cho toàn bộ thị trường vừa mở rộng. Phiếu phải công bố phần dân số bị loại thay vì âm thầm giữ nguyên nhãn “toàn sản phẩm”.

## 5. Chuẩn hóa cơ cấu để so sánh trên cùng một nền

Chuẩn hóa trả lời một câu hỏi giả định mang tính mô tả:

> Nếu giữ cùng một bộ trọng số phân nhóm, các tỷ lệ quan sát của hai kỳ sẽ tạo ra kết quả tổng như thế nào?

Chọn cơ cấu kỳ A làm cơ cấu tham chiếu: 10% người mới, 90% người quay lại.

```text
R_A_chuẩn_hóa = 10% × 40% + 90% × 70% = 67%
R_B_chuẩn_hóa = 10% × 50% + 90% × 80% = 77%

Chênh lệch trên cùng cơ cấu tham chiếu = 77% − 67% = +10 điểm phần trăm
```

Kỳ B không thực sự đạt tỷ lệ 77%. Đây là tỷ lệ chuẩn hóa, phải được ghi nhãn để không bị nhầm thành kết quả thực tế 56%.

### Một phép tách chênh lệch có thể kiểm tra được

Ký hiệu tỷ lệ kỳ B khi dùng trọng số kỳ A là `R_B*`:

```text
R_B* = tổng [w(g,A) × r(g,B)]

R_B − R_A = (R_B* − R_A) + (R_B − R_B*)
```

Với dữ liệu trên:

| Thành phần | Cách tính | Giá trị |
|---|---|---:|
| Thay đổi tỷ lệ trong nhóm trên cơ cấu A | 77% − 67% | +10 điểm phần trăm |
| Chênh lệch gắn với cơ cấu, dùng tỷ lệ B làm nền | 56% − 77% | −21 điểm phần trăm |
| Thay đổi tổng quan sát | 56% − 67% | −11 điểm phần trăm |

Có thể kiểm tra thành phần cơ cấu trực tiếp:

```text
(80% − 10%) × 50% + (20% − 90%) × 80%
= 35% − 56%
= −21 điểm phần trăm
```

Đây là một phép phân rã số học theo một quy ước tham chiếu cụ thể. Nó không phải phép đo tác động nhân quả. Khi đổi kỳ tham chiếu hoặc cách phân bổ phần tương tác giữa trọng số và tỷ lệ, độ lớn từng thành phần có thể khác. Vì vậy, báo cáo phải nói rõ dùng cơ cấu nào, không trình bày một cách phân rã như chân lý duy nhất.

### Chọn cơ cấu tham chiếu theo quyết định

- Đánh giá diễn biến so với giai đoạn nền: có thể dùng cơ cấu giai đoạn nền.
- Theo dõi dài hạn: có thể cố định một cơ cấu tham chiếu đã thống nhất, thay vì đổi trọng số mỗi lần xem báo cáo.
- Lập kịch bản cho thị trường mục tiêu: có thể dùng cơ cấu mục tiêu, nhưng phải ghi đây là kịch bản, không phải dự báo đã được kiểm chứng.

Không chọn cơ cấu chỉ vì nó làm kết quả đẹp hơn. Khi thị trường mục tiêu đã đổi hẳn, một chỉ số chuẩn hóa theo cơ cấu cũ có thể ít phù hợp với quyết định hiện tại. Khi đó cần xem song song kết quả thực tế, kết quả chuẩn hóa và lý do đổi chiến lược.

### Giới hạn của chuẩn hóa

Nếu kỳ B có một nhóm hoàn toàn mới mà kỳ A không có, không được tự điền tỷ lệ kỳ A của nhóm đó bằng 0. Tỷ lệ chưa quan sát không đồng nghĩa với tỷ lệ bằng 0. Có thể so sánh riêng phần nhóm xuất hiện ở cả hai kỳ, đồng thời công bố phần dân số bị loại và mô tả nhóm mới riêng.

Nếu nhóm rất nhỏ hoặc trọng số quá cực đoan, kết quả có thể thiếu ổn định. Không làm trơn hoặc gộp nhóm sau khi nhìn kết quả chỉ để tạo một kết luận mong muốn. Mọi điều chỉnh cần có lý do, được ghi lại và kiểm tra độ nhạy.

## 6. Nhận diện mùa vụ và tránh so sánh lệch lịch

Mùa vụ là phần biến động có nhịp lặp. Nhịp đó có thể xuất hiện theo giờ, ngày trong tuần, tháng, kỳ nghỉ hoặc chu kỳ hoạt động của khách hàng. Một sản phẩm phục vụ doanh nghiệp có thể được dùng ít vào ngày nghỉ; một sản phẩm giải trí có thể có nhịp ngược lại.

Cần phân biệt:

- **Xu hướng:** hướng thay đổi kéo dài hơn một nhịp lặp.
- **Mùa vụ:** mẫu hình lặp theo chu kỳ có thể giải thích được.
- **Sự kiện bất thường:** chiến dịch, sự cố, thay đổi giá hoặc một tin tức có tác động riêng.
- **Nhiễu:** dao động không tạo thành mẫu hình đáng tin cậy với dữ liệu hiện có.

### Ví dụ: đổi tỷ lệ ngày trong tuần là đủ tạo ra một cú giảm

Giả sử hành vi mỗi loại ngày không thay đổi:

| Loại ngày | Người đủ điều kiện mỗi ngày | Tỷ lệ tạo yêu cầu | Người tạo yêu cầu mỗi ngày |
|---|---:|---:|---:|
| Ngày thường | 100 | 20% | 20 |
| Cuối tuần | 250 | 10% | 25 |

Một cửa sổ đủ tuần có 5 ngày thường và 2 ngày cuối tuần:

```text
Mẫu số = 5 × 100 + 2 × 250 = 1.000
Tử số  = 5 × 20 + 2 × 25 = 150
Tỷ lệ  = 150 / 1.000 = 15%
```

Cửa sổ khác chỉ có từ thứ Năm đến Chủ nhật, gồm 2 ngày thường và 2 ngày cuối tuần:

```text
Mẫu số = 2 × 100 + 2 × 250 = 700
Tử số  = 2 × 20 + 2 × 25 = 90
Tỷ lệ  = 90 / 700 ≈ 12,86%
```

Tỷ lệ gộp thấp hơn dù tỷ lệ trong từng loại ngày không đổi. Không nên kết luận sản phẩm xuống cấp từ so sánh một tuần đầy đủ với bốn ngày lệch lịch như vậy.

Lưu ý: tỷ trọng ngày không bằng tỷ trọng người dùng. Trong cửa sổ đủ tuần, cuối tuần chỉ chiếm 2/7 số ngày nhưng chiếm 500/1.000 mẫu số. Không thể sửa sai bằng cách lấy trung bình đơn giản của các tỷ lệ ngày.

### Chọn phép so sánh theo câu hỏi

| Câu hỏi | Cách so sánh có ích | Điều vẫn phải kiểm tra |
|---|---|---|
| Tuần này khác tuần trước thế nào? | Hai tuần hoàn chỉnh, cùng quy tắc bắt đầu tuần | Ngày nghỉ, sự cố, chiến dịch và cơ cấu lưu lượng |
| Sáng nay có bất thường không? | Cùng khung giờ của các ngày tương đương, cùng múi giờ | Ngày chưa kết thúc, độ trễ ghi nhận, lượng mẫu nhỏ |
| Mùa cao điểm năm nay ra sao? | Các giai đoạn có vị trí tương ứng trong mùa | Lịch nghỉ có thể dịch chuyển, sản phẩm và thị trường đã đổi |
| Bản ra mắt có cải thiện chỉ số không? | Thí nghiệm ngẫu nhiên phù hợp, hoặc thiết kế đánh giá có đối chứng rõ | Tính hợp lệ của phân bổ, thay đổi đồng thời, cửa sổ quan sát |

So sánh cùng kỳ năm trước không tự động loại bỏ mọi yếu tố gây nhiễu. Quy mô, nhóm khách hàng, mức giá và định nghĩa dữ liệu có thể đã khác. Cần xem đây là một góc nhìn, không phải bằng chứng nhân quả độc lập.

Đường trung bình trượt giúp nhìn bớt nhiễu nhưng có thể che một sự cố ngắn. Nếu dùng cửa sổ trượt có các ngày chồng lấn, không xem các điểm liền nhau là các quan sát độc lập. Giữ dữ liệu gốc bên cạnh đường làm mượt và đánh dấu rõ cửa sổ chưa hoàn tất.

## 7. Những thay đổi cơ cấu PM dễ bỏ sót

Không phải thay đổi cơ cấu nào cũng hiện ra ở nhãn “mới” và “quay lại”. Cần chọn chiều phân tích dựa trên cơ chế có thể ảnh hưởng tới hành vi.

| Chiều phân nhóm | Vì sao có thể đổi tỷ lệ tổng? | Cẩn trọng khi đọc |
|---|---|---|
| Nguồn thu hút | Kênh mở rộng có thể đưa vào người ít nhu cầu hơn | Kênh chưa xác định hoặc quy tắc gán nguồn thay đổi |
| Tuổi tài khoản | Người vừa bắt đầu và người thành thạo có hành vi khác nhau | Nhóm được phân theo lịch sử tại mốc nào? |
| Nền tảng, thiết bị | Tốc độ tải hoặc trải nghiệm khác nhau | Bản phát hành có phủ đồng đều các thiết bị không? |
| Khu vực | Nhu cầu, lịch hoạt động và nguồn cung khác nhau | Múi giờ và khả năng phục vụ không đồng nhất |
| Phân khúc khách hàng | Khách cá nhân, nhóm nhỏ và tổ chức có mục tiêu khác nhau | Nhãn phân khúc có bị cập nhật sau kết quả không? |
| Phiên bản ứng dụng | Người cập nhật sớm có thể khác người chưa cập nhật | Khác biệt quan sát chưa phải hiệu ứng của phiên bản |
| Gói sử dụng | Người trả phí có thể khác người dùng miễn phí | Chuyển gói có thể chính là kết quả của thay đổi đang đo |

Một nhóm rộng vẫn có thể thay đổi bên trong. Ví dụ, tỷ lệ người mới tăng nhưng đồng thời người mới từ tìm kiếm chủ động được thay bằng người mới từ một chiến dịch tiếp cận rộng. Phân nhóm “mới/quay lại” chưa chắc đã kiểm soát đủ khác biệt về ý định sử dụng.

Tuy vậy, không cắt dữ liệu theo mọi chiều rồi chọn câu chuyện hấp dẫn nhất. Càng nhiều lát cắt, càng dễ thấy một kết quả cực đoan do ngẫu nhiên. Nên bắt đầu từ vài chiều có giả thuyết rõ, công bố lát cắt đã xem và phân biệt phát hiện thăm dò với giả thuyết đã xác nhận.

### Đừng nhầm thay đổi đo lường với thay đổi người dùng

Trước khi giải thích cơ cấu, kiểm tra:

- Thay đổi định danh có làm một người bị tách thành nhiều người dùng mới không?
- Một nguồn dữ liệu bị thiếu có làm mất phần lớn người quay lại không?
- Có tăng tỷ trọng nhóm “không xác định” sau khi đổi cơ chế thu thập không?
- Bộ lọc bot, tài khoản nội bộ, lưu lượng thử nghiệm hoặc quy tắc gán nguồn có đổi không?
- Sự kiện có bị gửi trùng, bị mất hoặc chuyển từ ghi nhận phía máy khách sang phía máy chủ không?
- Dữ liệu các nền tảng có độ trễ khác nhau khiến một nhóm tạm thời trông nhỏ hơn không?

Không được âm thầm loại nhóm thiếu nhãn khỏi báo cáo. Hãy giữ nhóm “không xác định” để thấy độ phủ phân loại và nêu rõ ảnh hưởng của dữ liệu thiếu.

## 8. Tách nhóm không đồng nghĩa với tìm được nguyên nhân

Một sai lầm phổ biến là coi “so sánh trong cùng nhóm” như một phép kiểm soát hoàn chỉnh. Việc phân nhóm chỉ hữu ích khi phù hợp với câu hỏi và thời điểm đo.

Giả sử nhóm muốn biết một màn hình hướng dẫn mới có giúp người dùng tạo yêu cầu hay không. Họ tách người dùng thành “đã hoàn tất hướng dẫn” và “chưa hoàn tất hướng dẫn”. Nhưng việc hoàn tất hướng dẫn có thể bị chính màn hình mới tác động. Điều kiện hóa trên biến sau can thiệp có thể loại bỏ một phần hiệu ứng cần đo hoặc tạo thiên lệch chọn mẫu.

Một ví dụ khác: chỉ phân tích người đã mở ứng dụng sau chiến dịch, trong khi bản thân chiến dịch ảnh hưởng tới việc mở ứng dụng. Các nhóm còn lại sau lựa chọn có thể không còn tương đương.

Thực hành phù hợp:

1. Nêu rõ đang mô tả hành vi hay ước lượng tác động của một thay đổi.
2. Ưu tiên các đặc điểm được xác định trước thay đổi khi cần phân tích hiệu ứng theo nhóm.
3. Với thí nghiệm, giữ phép đánh giá chính theo nhóm được phân bổ và điều kiện vào mẫu đã quy định trước; không tự lọc theo kết quả sau phân bổ.
4. Dùng phân tích phân khúc để kiểm tra khác biệt có cơ chế hợp lý, không thay thế tùy tiện kết quả chính.
5. Nếu chỉ có dữ liệu quan sát, ghi rõ các yếu tố chưa kiểm soát và thiết kế bước kiểm chứng tiếp theo.

Cũng cần xét độ bất định. Nhóm có 5 người và 4 kết quả không cung cấp độ chắc chắn tương đương nhóm có 5.000 người và 4.000 kết quả dù cùng tỷ lệ 80%. Không có một ngưỡng cỡ mẫu duy nhất phù hợp mọi quyết định; độ chính xác cần thiết, biến thiên và mức rủi ro của quyết định đều quan trọng. Khi cần khoảng tin cậy hoặc kiểm định, nhờ người phân tích chọn phương pháp phù hợp với đơn vị và sự phụ thuộc của dữ liệu.

## 9. Quy trình điều tra một đường chỉ số bất thường

```mermaid
flowchart TD
    A["Khóa câu hỏi và quyết định"] --> B["Kiểm tra định nghĩa, định danh và độ chín"]
    B --> C{"Dữ liệu đủ và nhất quán?"}
    C -->|Không| D["Sửa đo lường hoặc chờ đủ cửa sổ"]
    D --> B
    C -->|Có| E["Đối chiếu các vị trí lịch tương đương"]
    E --> F["Xuất tử số, mẫu số và trọng số từng nhóm"]
    F --> G["So tỷ lệ trong nhóm và chuẩn hóa cơ cấu"]
    G --> H["Kiểm tra nhóm mới, nhóm nhỏ và giả thuyết cạnh tranh"]
    H --> I["Báo kết quả thực tế cùng giới hạn và bước kiểm chứng"]
```

Sơ đồ có nhánh quay lại kiểm tra phép đo vì dữ liệu sai hoặc chưa chín không thể được sửa chỉ bằng chia nhỏ phân khúc. Các bước theo lịch và cơ cấu bổ sung cho nhau, không phải hai lựa chọn loại trừ.

### Bước 1: Khóa câu hỏi và phạm vi quyết định

Viết thành một câu có thể kiểm tra: “Tỷ lệ tạo yêu cầu 7 ngày của nhóm vào mẫu trong hai tuần hoàn chỉnh thay đổi thế nào, và có đủ bằng chứng để dừng mở rộng bản phát hành không?”

Phân biệt quyết định vận hành khẩn cấp với đánh giá hiệu quả dài hơn. Khi có dấu hiệu lỗi nghiêm trọng, vẫn kiểm tra sự cố trực tiếp; không chờ đủ một mùa mới xử lý.

### Bước 2: Xác minh phép đo

Kiểm tra tử số, mẫu số, định danh, múi giờ, mốc cắt dữ liệu và cửa sổ chuyển đổi. Tách thời điểm sự kiện thực sự xảy ra khỏi thời điểm hệ thống nhận được sự kiện. Kiểm tra độ đầy đủ của dữ liệu trước khi gọi một kỳ là hoàn tất.

### Bước 3: Đặt biến động vào lịch

Hiển thị ngày trong tuần, ngày nghỉ, chiến dịch, thay đổi nguồn cung và các mốc phát hành. So sánh các khoảng có độ dài và vị trí lịch tương đương; nếu không thể, công bố khác biệt thay vì coi hai khoảng là tương đương.

### Bước 4: Xuất tử số, mẫu số và cơ cấu

Một bảng phân tích tối thiểu có thể dùng cấu trúc sau:

```text
kỳ | nhóm | mẫu_số | tử_số | tỷ_lệ | tỷ_trọng_mẫu_số | độ_chín_dữ_liệu
```

Xác minh các nhóm cộng lại bằng tổng. Nếu người dùng có thể thuộc nhiều nhóm, cần quy tắc gán duy nhất cho phân rã này hoặc một thiết kế khác; không cộng các mẫu số chồng lấn như các phần độc lập.

### Bước 5: So sánh trong nhóm và trên cùng cơ cấu

Đọc thay đổi từng nhóm, rồi tính tỷ lệ chuẩn hóa với trọng số đã chọn. Chú thích nhóm thiếu dữ liệu, nhóm mới xuất hiện và mức bất định. Kiểm tra xem kết luận có phụ thuộc quá mạnh vào một cách phân nhóm hợp lý duy nhất hay không.

### Bước 6: Đưa ra các giả thuyết cạnh tranh

Ví dụ:

- Luồng mới thật sự dễ dùng hơn, nhưng tỷ trọng người mới tăng mạnh.
- Nguồn cung cuối tuần hạn chế làm giảm tỷ lệ, không phải giao diện.
- Dữ liệu chuyển đổi gần đây chưa đến đủ.
- Sự kiện thành công bị mất ở một phiên bản hoặc nền tảng.

Mỗi giả thuyết cần một dấu hiệu có thể kiểm chứng. “Người dùng không thích nữa” quá rộng để dẫn tới hành động.

### Bước 7: Quyết định theo bằng chứng và giá trị người dùng

Không chỉ tối ưu tỷ lệ tổng. Khi mở rộng sang khách hàng mới, tỷ lệ có thể thấp hơn nhưng số người nhận giá trị vẫn tăng. Ngược lại, tỷ lệ cao hơn sau khi bỏ phần lớn người dùng khó phục vụ có thể không phù hợp mục tiêu thị trường.

Với ứng dụng đặt lịch, kiểm tra thêm yêu cầu được nhà cung cấp chấp nhận, lịch thực sự diễn ra, tỷ lệ hủy và phản hồi người dùng. Việc tạo yêu cầu dễ hơn nhưng sinh nhiều yêu cầu không phù hợp chưa phải thành công sản phẩm.

Chỉ dùng dữ liệu cần cho câu hỏi; ưu tiên báo cáo tổng hợp, tránh đưa thông tin định danh hoặc các nhóm nhạy cảm không cần thiết vào bảng phân tích.

## 10. Chuyển phát hiện thành hành động sản phẩm

| Điều quan sát được | Hành động hợp lý tiếp theo | Kết luận cần tránh |
|---|---|---|
| Tỷ lệ tổng giảm, các nhóm đều tăng, tỷ trọng nhóm thấp hơn tăng mạnh | Đánh giá riêng chất lượng thu hút, nhu cầu nhóm mới và giá trị sau chuyển đổi; kiểm chứng cải tiến bằng thiết kế phù hợp | “Bản phát hành thất bại” hoặc “bản phát hành chắc chắn thành công” |
| Cơ cấu gần như ổn định, một nhóm quan trọng giảm rõ | Kiểm tra hành trình, dữ liệu lỗi và nghiên cứu người dùng ở nhóm đó | “Không ảnh hưởng vì tổng vẫn ổn” |
| Giảm chủ yếu vào những vị trí lịch lặp lại | So với các chu kỳ tương đương và kiểm tra cơ chế theo lịch | “Cuối tuần luôn giảm nên bỏ qua mọi cảnh báo” |
| Chỉ nhóm chưa đủ cửa sổ quan sát có tỷ lệ thấp | Chờ đủ độ chín hoặc báo chỉ số cửa sổ ngắn với nhãn khác | So tỷ lệ 2 ngày với tỷ lệ 7 ngày như cùng một chỉ số |
| Tỷ trọng nhóm chưa xác định tăng đột biến sau thay đổi theo dõi | Sửa và xác minh đo lường trước khi diễn giải cơ cấu | Tự bỏ nhóm chưa xác định để biểu đồ trông bình thường |
| Tỷ lệ chuẩn hóa tăng nhưng kết quả thực tế vẫn giảm | Nêu cả hai; xem lại sự phù hợp giữa định vị, nguồn thu hút và năng lực phục vụ | Dùng chỉ số chuẩn hóa thay thế hoàn toàn kết quả thực tế |

Đối với ưu tiên tính năng, phát hiện hữu ích nhất thường là: **nhóm nào đang gặp vấn đề nào, nhóm đó quan trọng với định hướng sản phẩm ra sao và bằng chứng nào còn thiếu**. Một phân rã số học chỉ mở đường cho câu trả lời; nó không tự chọn thay PM mục tiêu hay lộ trình.

### Mẫu thông báo ngắn cho cuộc họp sản phẩm

> Hai kỳ đã đủ thời gian quan sát cho thấy tỷ lệ tạo yêu cầu 7 ngày giảm từ 67% xuống 56%. Trong cả nhóm mới và quay lại, tỷ lệ đều tăng 10 điểm phần trăm. Tỷ trọng người mới tăng từ 10% lên 80%; nếu giữ cơ cấu kỳ A, tỷ lệ kỳ B là 77%. Đây là số chuẩn hóa, không phải kết quả thực tế và chưa chứng minh tác động của bản phát hành. Cần kiểm tra chất lượng nguồn thu hút và tỷ lệ yêu cầu được chấp nhận ở nhóm mới trước khi quyết định có đổi phạm vi ra mắt hay không.

Mẫu này giữ kết quả thực tế, cách giải thích số học và giới hạn bằng chứng trong cùng một thông báo. Không để người đọc chỉ thấy con số đẹp hoặc chỉ thấy con số đáng lo.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy tổng giảm rồi gỡ bản phát hành dù mọi nhóm đều tăng | Bỏ qua tỷ trọng mẫu số; có thể gỡ một thay đổi hữu ích và bỏ sót vấn đề thu hút | Xuất tử/mẫu và trọng số từng nhóm; đối chiếu mức tổng với mức nhóm, rồi kiểm chứng tác động thay vì kết luận từ tương quan |
| Lấy (50% + 80%)/2 = 65% làm tỷ lệ B trong ví dụ | Trung bình đơn giản gán trọng số 50/50, khác thực tế 80/20; làm sai kết quả kinh doanh | Cộng 400 + 160 rồi chia 800 + 200, được 56%; nếu chuẩn hóa thì ghi rõ trọng số riêng |
| So bốn ngày lệch lịch với một tuần đủ rồi gọi là xu hướng giảm | Lịch và tỷ trọng người đủ điều kiện khác nhau; tạo cảnh báo giả về trải nghiệm | So hai tuần hoàn chỉnh hoặc cùng loại ngày và khung giờ; vẫn đọc trọng số theo người dùng, không chỉ đếm số ngày |
| So nhóm quan sát 2 ngày với tỷ lệ 7 ngày đã chín | Nhóm gần đây còn ít thời gian chuyển đổi; nhìn như suy giảm dù chưa biết kết quả cuối | Chờ đủ 7 ngày cộng độ trễ, hoặc tính lại cả hai theo cùng cửa sổ ngắn và đổi tên chỉ số |
| Báo “B đạt 77%” mà không ghi chuẩn hóa, hoặc chọn trọng số đẹp nhất | Nhầm kịch bản với thực tế; người ra quyết định đánh giá quá cao kết quả | Báo đồng thời B thực tế 56% và B chuẩn hóa 77% theo cơ cấu A; chốt lý do chọn cơ cấu trước khi diễn giải |
| Bỏ người thiếu nhãn hoặc điền 0% cho nhóm không có mẫu | Dữ liệu chưa quan sát bị biến thành thất bại; độ phủ và cơ cấu bị che giấu | Giữ nhóm chưa xác định; mẫu số 0 thì tỷ lệ không xác định. Công bố phần chung và tỷ lệ bị loại nếu phải giới hạn phạm vi |
| Chỉ xét người hoàn tất hướng dẫn rồi kết luận màn hình mới tốt hơn | Điều kiện vào nhóm chịu ảnh hưởng của thay đổi; các nhóm sau chọn lọc không còn tương đương | Dùng nhãn có trước can thiệp cho phân tích phù hợp; với thử nghiệm giữ so sánh chính theo phân bổ và điều kiện mẫu đã quy định |

## Bài thực hành

### Bài 1: Phân biệt đảo chiều và hiệu quả trong nhóm

Một công cụ quản lý công việc đang theo dõi tỷ lệ tổ chức tạo được không gian làm việc đầu tiên trong 7 ngày. Mỗi tổ chức chỉ thuộc một phân khúc; phân khúc được xác định trước khi bắt đầu cửa sổ. Hai kỳ đều đã đủ độ chín.

| Kỳ | Phân khúc | Tổ chức đủ điều kiện | Tổ chức đạt kết quả |
|---|---|---:|---:|
| A | Nhóm nhỏ | 600 | 120 |
| A | Tổ chức lớn | 400 | 160 |
| B | Nhóm nhỏ | 900 | 225 |
| B | Tổ chức lớn | 100 | 45 |

Yêu cầu:

1. Tính tỷ lệ của từng nhóm và tỷ lệ tổng ở hai kỳ.
2. Có đảo chiều Simpson trong cách phân nhóm này không? Giải thích bằng cả tỷ lệ và cơ cấu.
3. Dùng cơ cấu kỳ A để chuẩn hóa tỷ lệ kỳ B.
4. Tách thay đổi tổng thành thay đổi trên cơ cấu A và chênh lệch gắn với cơ cấu, theo cách trong bài.
5. Viết hai câu báo cáo cho PM, không khẳng định tác động nhân quả của một bản phát hành.
6. Nêu thêm hai kiểm tra trước khi đưa vấn đề này vào quyết định ưu tiên tính năng.

### Bài 2: Tìm phép so sánh chưa hợp lệ

Một bảng điều khiển có hai dòng:

- Nhóm vào mẫu thứ Hai: đã đủ 7 ngày quan sát, tỷ lệ hoàn tất 7 ngày là 30%.
- Nhóm vào mẫu thứ Sáu: mới quan sát được 2 ngày, bảng hiện 18%.

Một người kết luận: “Trải nghiệm mới làm tỷ lệ hoàn tất giảm 12 điểm phần trăm.”

Hãy chỉ ra điều chưa hợp lệ, cách sửa phép so sánh và một hạn chế vẫn còn sau khi sửa. Không tự suy ra tỷ lệ ngày thứ bảy từ số 18% hiện có.

### Bài 3: Đặt giả thuyết theo mùa vụ

Tỷ lệ đặt lịch giảm ở ba cuối tuần liên tiếp. Đồng thời, sản phẩm vừa mở rộng sang khu vực mới trong cùng khoảng thời gian. Chưa có dữ liệu của các cuối tuần trước đó trong bảng đang xem.

Hãy đề xuất một bảng dữ liệu bổ sung và hai giả thuyết cạnh tranh. Nêu vì sao chưa thể gán toàn bộ biến động cho mùa vụ chỉ từ ba điểm cuối tuần này.

### Bài 4: Thiết kế báo cáo khi xuất hiện nhóm mới

Một sản phẩm đang mở rộng thị trường. Hai kỳ dưới đây là hai tuần hoàn chỉnh, cùng múi giờ, cùng chỉ số đạt kết quả trong 7 ngày; dữ liệu đều đã chín. Người dùng chỉ thuộc một khu vực, nhãn được xác định tại mốc vào mẫu.

| Kỳ | Khu vực | Người đủ điều kiện | Người đạt kết quả |
|---|---|---:|---:|
| A | Cũ | 1.000 | 400 |
| A | Mới | 0 | 0 |
| B | Cũ | 700 | 280 |
| B | Mới | 300 | 30 |

Yêu cầu đầu ra là một phiếu báo cáo ngắn gồm: (1) tỷ lệ thực tế của mỗi kỳ và tỷ lệ trong từng khu vực quan sát được; (2) phép so sánh trên phần khu vực chung cùng tỷ lệ bao phủ mẫu số ở A/B; (3) cách biểu diễn tỷ lệ A của khu vực mới và vì sao không được giả lập thành 0%; (4) kết luận có hay không đảo chiều Simpson như định nghĩa trong bài; (5) ba điều kiện nghiệm thu để báo cáo không đánh lừa quyết định mở rộng. Không tự dự đoán khu vực mới sẽ cải thiện và không coi phép so sánh khu vực cũ là đại diện toàn bộ B.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

### Đáp án Bài 1

| Kỳ | Nhóm nhỏ | Tổ chức lớn | Tỷ lệ tổng |
|---|---:|---:|---:|
| A | 120/600 = 20% | 160/400 = 40% | 280/1.000 = 28% |
| B | 225/900 = 25% | 45/100 = 45% | 270/1.000 = 27% |

Từng nhóm đều tăng 5 điểm phần trăm nhưng tổng giảm 1 điểm phần trăm. Có đảo chiều Simpson trong cách phân nhóm này. Tỷ trọng nhóm nhỏ, vốn có tỷ lệ thấp hơn, tăng từ 60% lên 90%.

```text
Tỷ lệ B chuẩn hóa theo cơ cấu A
= 60% × 25% + 40% × 45%
= 15% + 18%
= 33%

Thay đổi trên cùng cơ cấu A = 33% − 28% = +5 điểm phần trăm
Chênh lệch gắn với cơ cấu   = 27% − 33% = −6 điểm phần trăm
Thay đổi tổng              = +5 − 6 = −1 điểm phần trăm
```

Một báo cáo phù hợp: “Tỷ lệ tổng giảm từ 28% xuống 27%, trong khi cả hai phân khúc đều tăng 5 điểm phần trăm và cơ cấu dịch chuyển mạnh sang nhóm nhỏ. Tỷ lệ B chuẩn hóa theo cơ cấu A là 33%; cần kiểm tra nguồn thu hút và các thay đổi đồng thời trước khi quy kết hiệu quả cho sản phẩm.”

Hai kiểm tra có thể chọn: chất lượng ghi nhận và định danh tổ chức; khác biệt kênh thu hút trong nhóm nhỏ; độ bất định của nhóm tổ chức lớn chỉ có 100 quan sát ở kỳ B; mức sử dụng thực sự sau khi tạo không gian làm việc. Không cần đưa mọi lát cắt vào quyết định nếu chưa có giả thuyết liên quan.

### Đáp án Bài 2

Hai dòng chưa có cùng thời gian để phát sinh kết quả. Số 18% sau 2 ngày không phải kết quả hoàn chỉnh của cửa sổ 7 ngày. Cần chờ nhóm thứ Sáu đủ 7 ngày và đủ độ trễ nhận dữ liệu, hoặc tính lại cả hai nhóm theo cửa sổ 2 ngày và đặt tên chỉ số tương ứng.

Sau khi đồng nhất cửa sổ, vẫn có thể khác về ngày trong tuần, cơ cấu người dùng và thay đổi đồng thời. So sánh hai nhóm theo thời gian chưa đủ chứng minh trải nghiệm mới gây ra chênh lệch.

### Đáp án Bài 3

Bảng bổ sung nên có ngày, loại ngày, khu vực, tử số, mẫu số, tỷ lệ và trạng thái độ chín dữ liệu; cần thêm các ngày thường lân cận cùng các chu kỳ trước nếu có. Giữ cùng định nghĩa chỉ số và múi giờ khi xuất dữ liệu.

Hai giả thuyết cạnh tranh:

1. Nhu cầu hoặc khả năng đáp ứng dịch vụ có nhịp cuối tuần, khiến tỷ lệ giảm trong cùng khu vực.
2. Khu vực mới có tỷ lệ thấp hơn và chiếm tỷ trọng lưu lượng lớn hơn vào cuối tuần, làm tỷ lệ tổng giảm dù khu vực cũ không đổi.

Ba cuối tuần liên tiếp trong thời gian mở rộng chưa tách được ảnh hưởng lịch khỏi thay đổi cơ cấu và các yếu tố đồng thời. Cần xem diễn biến trong từng khu vực, trọng số khu vực và dữ liệu trước mở rộng; nếu cần kết luận nhân quả, phải có thiết kế đánh giá mạnh hơn việc nhìn biểu đồ này.

### Đáp án Bài 4

- **Thực tế:** A = 400/1.000 = 40%; B = (280 + 30)/(700 + 300) = 31%, giảm 9 điểm phần trăm. Khu vực cũ giữ 40% ở cả hai kỳ; khu vực mới B đạt 30/300 = 10%.
- **Phần chung:** chỉ có khu vực cũ, tỷ lệ 40% → 40%, không đổi. Phần chung bao phủ 1.000/1.000 = 100% mẫu số A nhưng chỉ 700/1.000 = 70% mẫu số B; 30% B không nằm trong phép so sánh này.
- **Nhóm thiếu dữ liệu:** tỷ lệ A của khu vực mới là không xác định vì 0/0, không phải 0%. Không thể so thay đổi trong nhóm này hoặc chuẩn hóa hai kỳ bằng một cơ cấu có trọng số dương cho khu vực mới khi thiếu tỷ lệ A. Nếu chỉ dùng cơ cấu A với trọng số 0 cho khu vực mới, phải nói rõ chỉ số không phản ánh nhóm mới.
- **Kết luận:** tổng giảm gắn với việc xuất hiện nhóm tỷ lệ thấp; chưa có đảo chiều Simpson theo nghĩa từng nhóm cùng cải thiện nhưng tổng giảm. Nhóm cũ không đổi, còn nhóm mới không có tỷ lệ A để so sánh. Chưa thể quy mức giảm cho chất lượng sản phẩm hay mùa vụ.
- **Ba điều kiện nghiệm thu:** báo đồng thời kết quả thực tế và phần chung có nhãn phạm vi; ghi tỷ lệ không xác định cùng độ phủ 100%/70%; giữ phần khu vực mới riêng và nêu bước kiểm tra nhu cầu, nguồn cung, chất lượng kết quả trước khi quyết định mở rộng. Các điều kiện này ngăn việc che 300 người thuộc thị trường mới bằng một tỷ lệ phần chung ổn định.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào trung bình đơn giản của các tỷ lệ nhóm cho đúng tỷ lệ tổng? Điều kiện trọng số nào cần kiểm tra trước khi dùng cách đó?
2. Mọi thay đổi cơ cấu người dùng có phải nghịch lý Simpson không? Dấu hiệu bổ sung nào xác định trường hợp đảo chiều trong bài?
3. Vì sao tỷ lệ chuẩn hóa cao hơn không đồng nghĩa số người thực sự nhận giá trị đã tăng?
4. Vì sao nhãn “đã hoàn tất hướng dẫn” có thể là một biến phân nhóm sai khi đánh giá màn hình hướng dẫn mới?
5. Đường trung bình trượt 7 ngày có chứng minh mùa vụ và tạo ra các quan sát độc lập theo ngày không? Vì sao?
6. Khi tỷ lệ chuẩn hóa tăng nhưng có bằng chứng một nhóm gặp lỗi đặt lịch, PM nên ưu tiên đọc bằng chứng nào và vì sao?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Khi các nhóm có cùng mẫu số**, trung bình đơn giản đúng bằng trung bình có trọng số. Trong trường hợp đặc biệt các tỷ lệ bằng nhau, hai cách cũng cho cùng số; nói chung phải kiểm tra trọng số mẫu số, không dựa vào sự trùng khớp ngẫu nhiên để thay phép gộp tử/mẫu.
2. **Không.** Cơ cấu có thể chỉ khuếch đại hoặc làm yếu mức tăng/giảm. Trường hợp đảo chiều trong bài cần hướng thay đổi gộp ngược với hướng nhất quán trong các nhóm so sánh được; chỉ thấy trọng số đổi chưa đủ.
3. Chuẩn hóa dùng một cơ cấu giả định cố định, không phải số lượng và cơ cấu thực của kỳ. Số người đạt kết quả còn phụ thuộc quy mô mẫu số và tỷ lệ thực tế; vì vậy cần công bố cả tử số, mẫu số và kết quả gộp thực.
4. Hoàn tất hướng dẫn có thể là kết quả của chính màn hình mới. Chọn người theo biến sau can thiệp có thể làm mất một phần hiệu ứng hoặc tạo chọn lọc; không thể coi đó là hai nhóm nền tương đương.
5. **Không cho cả hai.** Làm mượt chỉ giảm dao động hiển thị, không chứng minh mẫu lặp do lịch; cần xem nhiều chu kỳ tương đương và bối cảnh. Hai điểm trượt liền nhau dùng chung phần lớn ngày nên không độc lập.
6. Kiểm tra và xử lý lỗi trực tiếp theo mức ảnh hưởng người dùng, đồng thời giữ phân tích tổng hợp để hiểu phạm vi. Tỷ lệ chuẩn hóa là chỉ số tóm tắt, không bác bỏ lỗi tái hiện được hoặc cho phép bỏ qua nhóm đang chịu hại.

</details>

## Checklist nghiệm thu

- [ ] Ghi tử số, mẫu số và đơn vị phân tích giống nhau cho mọi kỳ; tổng tử/mẫu theo nhóm khớp mức tổng.
- [ ] Chỉ gắn nhãn chỉ số 7 ngày hoàn chỉnh khi mọi người dùng đã đủ cửa sổ và khoảng chờ dữ liệu đến muộn đã quy định.
- [ ] Ghi độ dài, vị trí lịch và múi giờ của hai cửa sổ; chú thích ngày nghỉ, sự cố, chiến dịch thay vì mặc định chúng tương đương.
- [ ] Tính được tỷ lệ và tỷ trọng của từng nhóm bằng chính mẫu số chỉ số, không dùng tỷ trọng lượt tải hoặc tỷ trọng số ngày thay thế.
- [ ] Xác minh các nhóm không chồng lấn, bao phủ mẫu số; giữ nhóm thiếu nhãn và ghi tỷ lệ không xác định khi mẫu số bằng 0.
- [ ] Công bố kết quả thực tế cạnh kết quả chuẩn hóa, ghi rõ cơ cấu tham chiếu và kiểm tra tổng trọng số bằng 1.
- [ ] Khi thiếu nhóm ở một kỳ, ghi phần nhóm chung và tỷ lệ bao phủ ở cả hai kỳ, không tự gán tỷ lệ chưa quan sát bằng 0%.
- [ ] Kiểm tra thời điểm xác định nhãn nhóm; không âm thầm lọc theo một kết quả bị thay đổi đang đo tác động.
- [ ] Nêu nhóm mẫu nhỏ, độ bất định và lát cắt thăm dò; không gọi vài điểm trùng lịch là bằng chứng chắc chắn về mùa vụ.
- [ ] Phân biệt mô tả số học, giả thuyết và kết luận nhân quả; chỉ ra bằng chứng còn thiếu cùng bước kiểm chứng tiếp theo.
- [ ] Gắn hành động với chất lượng sau chuyển đổi và giá trị người dùng; báo cáo tổng hợp, không đưa định danh hay nhóm nhạy cảm không cần thiết.

## Ghi nhớ

**Điểm cốt lõi:** Đọc tỷ lệ tổng cùng với mẫu số, tỷ lệ trong nhóm, cơ cấu và lịch. Báo cáo kết quả thực tế để thấy sản phẩm đang tạo ra bao nhiêu giá trị; dùng phân tích trong nhóm và chuẩn hóa để hiểu điều gì đang thay đổi. Chỉ chuyển từ giải thích số học sang kết luận về nguyên nhân khi có thiết kế và bằng chứng phù hợp.

## Tài liệu tham khảo

1. [Census and Statistics Department, Hong Kong — Are you seeing the whole truth? Let’s explore Simpson's Paradox](https://www.censtatd.gov.hk/en/chat20250903.html)
   Dùng để tra ví dụ chính thức về đảo chiều giữa tỷ lệ tổng và tỷ lệ theo nhóm, cùng vai trò của cơ cấu dân số.
2. [NIST/SEMATECH e-Handbook — Seasonality](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc443.htm)
   Dùng để tra cách nhận diện mùa vụ trong chuỗi thời gian và các cách quan sát mẫu lặp theo chu kỳ.
3. [CDC/NCHS — Age adjustment](https://www.cdc.gov/nchs/hus/sources-definitions/age-adjustment.htm)
   Dùng để tra nguyên tắc chuẩn hóa trực tiếp bằng trọng số của một quần thể tham chiếu và phân biệt tỷ lệ điều chỉnh với kết quả quan sát thực tế; bài này vận dụng nguyên lý trọng số sang nhóm người dùng, không dùng chuẩn tuổi làm chuẩn sản phẩm.
