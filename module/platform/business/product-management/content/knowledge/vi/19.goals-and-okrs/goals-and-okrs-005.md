# Thiết lập baseline, target, thời hạn và chủ sở hữu

> **Trọng tâm bài học:** biến một mong muốn cải thiện sản phẩm thành cam kết có điểm xuất phát, mức cần đạt, thời điểm xác nhận và người theo đuổi đến cùng. **Nguyên tắc cốt lõi:** baseline và target phải dùng cùng hợp đồng đo lường; chỉ kết luận sau khi đủ cửa sổ hành vi, dữ liệu được kiểm tra và các ngưỡng bảo vệ được đối chiếu.

## Mục tiêu học tập

- Phân biệt Objective, Key Result, sáng kiến và mốc triển khai bằng tiêu chí kết quả cần chứng minh.
- Thiết lập hợp đồng đo lường gồm đơn vị, cohort, tử số, mẫu số, cửa sổ hành vi và nguồn dữ liệu.
- Tính baseline gộp, target, mức tăng theo điểm phần trăm và mức tăng tương đối mà không đổi đơn vị.
- Lập lịch đánh giá có tính đến độ trưởng thành của cohort và độ trễ dữ liệu; chỉ định owner cùng quyền điều phối.
- Áp dụng bộ quy tắc nghiệm thu để xử lý thiếu dữ liệu, vi phạm ngưỡng bảo vệ và thay đổi cam kết có lưu lịch sử.

Một mục tiêu như “cải thiện trải nghiệm bắt đầu sử dụng” có thể thống nhất được mong muốn nhưng chưa đủ để điều hành công việc. Mỗi người vẫn có thể hiểu khác nhau về điểm xuất phát, mức cải thiện, ngày cần đạt và ai phải xử lý khi kết quả lệch hướng.

Trong quản trị sản phẩm, bốn thành phần cần được chốt cùng nhau là:

- **Baseline:** mức tham chiếu ban đầu, được đo trên một tập người dùng và khoảng thời gian xác định.
- **Target:** mức kết quả mong muốn hoặc ngưỡng cần đáp ứng, sử dụng cùng cách đo với baseline.
- **Thời hạn:** thời điểm kết quả phải được tạo ra, kèm thời điểm đủ dữ liệu để xác nhận.
- **Chủ sở hữu:** một cá nhân chịu trách nhiệm theo dõi, điều phối và đưa vấn đề ra quyết định, dù kết quả cần nhiều người cùng làm.

Bài học này hướng dẫn biến ý định sản phẩm thành một cam kết đo lường được. Bốn thành phần trên liên kết việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng, lập lộ trình, ra mắt và điều chỉnh sản phẩm bằng số liệu. Chúng không biến một giả thuyết chưa được kiểm chứng thành điều chắc chắn, nhưng làm rõ đội đang đặt cược vào điều gì.

## 1. Phân biệt hướng đi, kết quả và công việc

Một Objective thường mô tả hướng cải thiện có ý nghĩa với người dùng hoặc doanh nghiệp. Key Result mô tả bằng chứng định lượng cho thấy hướng cải thiện đó đã tiến triển. Sáng kiến là công việc đội dự định thực hiện để tạo ra kết quả.

Yêu cầu Key Result cụ thể, có thời hạn và kiểm chứng được là nền tảng trong [hướng dẫn OKR của What Matters](https://www.whatmatters.com/faqs/okr-meaning-definition-example). Các quy tắc cohort và khóa dữ liệu dưới đây là cách vận hành hóa yêu cầu đó cho tình huống sản phẩm của bài học.

| Thành phần | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Objective | Giúp nhóm khách hàng mới nhận ra giá trị cộng tác sớm hơn | Vì sao cần thay đổi? |
| Key Result | Tăng tỷ lệ workspace mới hoàn tất kích hoạt trong 7 ngày từ 25% lên ít nhất 35% cho cohort tháng 9 | Kết quả nào chứng tỏ có tiến triển? |
| Sáng kiến | Thử luồng mời đồng nghiệp ngắn hơn và hướng dẫn tạo dự án đầu tiên | Chúng ta sẽ thử cách nào? |
| Mốc thực hiện | Hoàn tất kiểm tra sự kiện đo lường trước ngày 15/7 | Khi nào công việc hỗ trợ phải xong? |

“Ra mắt onboarding mới trước ngày 31/8” có thể là mốc triển khai cần thiết. Nó chưa tự chứng minh người dùng nhận được giá trị. Nếu đội hoàn thành giao diện nhưng tỷ lệ kích hoạt giảm, không nên kết luận Key Result thành công chỉ vì đã ra mắt đúng hẹn.

Ngược lại, có những mục tiêu về năng lực nền tảng mà đầu ra được nghiệm thu là kết quả trực tiếp cần quản lý, chẳng hạn hoàn thành một hệ thống đo lường đã được kiểm tra. Khi đó phải gọi đúng bản chất và có tiêu chí nghiệm thu; không dùng đầu ra thay thế âm thầm cho một kết quả người dùng đã cam kết.

Một cách viết ngắn gọn cho kết quả định lượng là:

> Với **nhóm đối tượng xác định**, đưa **chỉ số đã định nghĩa** từ **baseline** đến **target** trong **cửa sổ đánh giá**, do **một người phụ trách**, đồng thời giữ **các ngưỡng bảo vệ**.

Câu này cần một bản mô tả đo lường đi kèm. Chỉ ghi “25% → 35%” trong bảng OKR chưa đủ để người khác đo lại.

## 2. Chốt định nghĩa chỉ số trước khi chọn con số

### 2.1. Định nghĩa đủ để hai người tính ra cùng kết quả

Trước khi bàn target, hãy trả lời các câu hỏi sau:

| Nội dung | Điều cần chốt |
|---|---|
| Đơn vị quan sát | Người dùng, tài khoản, workspace, đơn hàng hay tổ chức? |
| Đối tượng đủ điều kiện | Ai được đưa vào phép đo, thuộc thị trường hoặc phân khúc nào? |
| Sự kiện thành công | Hành vi nào được tính là hoàn thành, có cần điều kiện chất lượng không? |
| Tử số và mẫu số | Cụ thể đếm gì, có tính mỗi đơn vị nhiều lần không? |
| Cửa sổ hành vi | Thành công phải xảy ra trong bao lâu kể từ mốc nào? |
| Cửa sổ chọn cohort | Những đơn vị bắt đầu ở khoảng ngày nào được đánh giá? |
| Loại trừ | Tài khoản nội bộ, thử nghiệm, gian lận, bot được nhận diện bằng quy tắc nào? |
| Nguồn dữ liệu | Bảng dữ liệu, sự kiện hoặc hệ thống nào là nguồn thống nhất? |
| Quy ước thời gian | Múi giờ, lịch cập nhật, độ trễ và thời điểm khóa dữ liệu? |
| Phiên bản | Ai xác nhận và thay đổi định nghĩa được ghi nhận ở đâu? |

Cohort là nhóm đối tượng có chung một mốc bắt đầu, chẳng hạn tất cả workspace được tạo trong tháng 9. Cửa sổ chọn cohort không giống cửa sổ chờ hành vi. Một workspace tạo vào ngày cuối tháng vẫn cần đủ thời gian để hoàn thành hành vi 7 ngày.

### 2.2. Ví dụ về hợp đồng đo lường

Trong một sản phẩm quản lý công việc, đội muốn khách hàng mới có trải nghiệm cộng tác đầu tiên. Chỉ số giả định được định nghĩa như sau:

- Đơn vị: workspace, không phải số tài khoản cá nhân.
- Mẫu số: workspace tự đăng ký mới của nhóm doanh nghiệp dưới 50 nhân sự, thỏa điều kiện phân khúc được ghi nhận lúc tạo.
- Tử số: các workspace trong mẫu số đã tạo ít nhất một dự án và có ít nhất một đồng nghiệp chấp nhận lời mời trong vòng 168 giờ kể từ lúc tạo workspace.
- Mỗi workspace chỉ được tính một lần, dù tạo nhiều dự án hoặc mời nhiều người.
- Hai điều kiện thành công đều phải xảy ra trước hoặc đúng hạn 168 giờ. Các hành vi sau hạn không bổ sung ngược vào tử số.
- Loại tài khoản nội bộ và thử nghiệm theo danh sách đánh dấu đã thống nhất. Không loại người dùng chỉ vì họ không thành công hoặc đã rời bỏ sản phẩm.
- Sự kiện được ghi bằng thời gian chuẩn; ranh giới ngày để xếp cohort dùng múi giờ `Asia/Ho_Chi_Minh`.
- Chỉ kết luận khi tất cả workspace trong cohort đã có đủ 168 giờ quan sát và đã qua thời gian chờ dữ liệu đến muộn đã thỏa thuận.

Công thức:

```text
Tỷ lệ kích hoạt 7 ngày
= Số workspace đủ điều kiện hoàn tất cả hai hành vi trong 168 giờ
  / Tổng số workspace đủ điều kiện trong cohort
  × 100%
```

Đây vẫn là một chỉ báo đại diện cho giá trị cộng tác, không phải bằng chứng rằng mọi workspace được kích hoạt đều trở thành khách hàng hài lòng hoặc trả tiền. Đội cần kiểm chứng mối liên hệ với các kết quả sau đó như sử dụng lặp lại hoặc duy trì khách hàng.

### 2.3. Tránh đổi phép đo giữa đường

Nếu baseline dùng “đã gửi lời mời” còn target dùng “đồng nghiệp đã chấp nhận lời mời”, hai giá trị không cùng nghĩa. Tương tự, thay từ tỷ lệ người dùng sang tỷ lệ workspace, đổi cửa sổ 7 ngày thành 14 ngày hoặc loại thêm một nhóm khách hàng đều có thể làm số liệu thay đổi dù sản phẩm không tốt hơn.

Khi bắt buộc đổi định nghĩa:

1. Ghi phiên bản mới và lý do.
2. Tính lại lịch sử theo định nghĩa mới nếu dữ liệu cho phép.
3. Hiển thị mức trước và sau điều chỉnh, không xóa dấu vết của cam kết cũ.
4. Nếu không thể tái tính, ghi rõ chuỗi dữ liệu bị ngắt và thống nhất cách đánh giá mới.

Không đặt baseline bằng 0 chỉ vì chưa có dashboard. “Chưa biết” và “bằng 0” là hai trạng thái hoàn toàn khác nhau.

## 3. Thiết lập baseline có thể tin cậy

### 3.1. Baseline cần mô tả điểm xuất phát phù hợp

Baseline không nhất thiết là giá trị mới nhất. Nó là mức tham chiếu được chọn có chủ đích để so sánh với kết quả cần đạt. Có thể dùng kỳ gần nhất đủ dữ liệu, trung bình nhiều kỳ hoặc một cohort tương đồng, tùy chu kỳ sử dụng và mức biến động.

Quy trình thực hiện:

1. Chốt định nghĩa và đối tượng đo trước.
2. Chọn kỳ đủ dài để phản ánh nhịp sử dụng, tránh chỉ lấy một ngày thuận lợi.
3. Kiểm tra dữ liệu đã trưởng thành, nghĩa là đã đủ thời gian chờ hành vi cần đo.
4. Ghi cả số thành công và tổng số quan sát, không chỉ phần trăm.
5. Kiểm tra lỗi ghi nhận, trùng sự kiện, thiếu định danh và dữ liệu đến muộn.
6. Phân tách những nhóm có cơ cấu hoặc hành vi khác nhau nếu sự khác biệt đó ảnh hưởng quyết định.
7. Ghi lý do kỳ này phù hợp làm mốc và những giới hạn còn lại.

Một bản ghi tốt có dạng:

> Baseline là 500/2.000 workspace, tương đương 25%, thuộc cohort từ 1/6 đến hết 28/6, theo định nghĩa kích hoạt phiên bản 1. Dữ liệu đã đủ cửa sổ 168 giờ và được khóa ngày 6/7 sau kiểm tra chất lượng.

Các ngày tháng trong bài đều thuộc tình huống học tập giả định, không phải số liệu thị trường.

### 3.2. Tính đúng khi gộp các nhóm

Giả sử trong kỳ baseline có hai nhóm:

| Nhóm | Workspace đủ điều kiện | Workspace kích hoạt | Tỷ lệ |
|---|---:|---:|---:|
| Nhóm A | 1.500 | 300 | 20% |
| Nhóm B | 500 | 200 | 40% |
| Tổng | 2.000 | 500 | 25% |

Tỷ lệ tổng là `500 / 2.000 = 25%`, không phải trung bình đơn giản `(20% + 40%) / 2 = 30%`. Mỗi workspace có trọng số như nhau; các nhóm không có trọng số ngang nhau khi quy mô khác nhau.

Nếu kỳ sau nhóm B chiếm tỷ trọng lớn hơn, tỷ lệ chung có thể tăng dù tỷ lệ của từng nhóm không đổi. Vì vậy, khi cơ cấu khách hàng thay đổi, nên báo cáo cả kết quả chung và kết quả theo nhóm. Có thể bổ sung một chỉ số chuẩn hóa theo cơ cấu cố định nếu cần, nhưng phải ghi công thức riêng và không thay thế âm thầm chỉ số chính.

### 3.3. Nhận diện bất định thay vì trình bày độ chính xác giả

“25%” không có cùng độ vững khi được tính từ 5/20 và 500/2.000 quan sát. Cỡ mẫu, biến động giữa các tuần và chất lượng ghi nhận đều ảnh hưởng cách diễn giải.

Với 500/2.000 workspace, nếu tạm giả định mỗi workspace là một quan sát độc lập và có xác suất thành công tương tự nhau, sai số chuẩn ước lượng tỷ lệ là:

```text
p = 0,25; n = 2.000
SE ≈ căn_bậc_hai[p × (1 − p) / n] ≈ 0,0097
Khoảng xấp xỉ 95%: p ± 1,96 × SE ≈ 23,1% đến 26,9%
```

Đây là minh họa về bất định lấy mẫu dưới các giả định nêu trên, không phải bảo đảm rằng giá trị tương lai sẽ nằm trong khoảng đó. Nếu dữ liệu là toàn bộ cohort, 25% là mô tả đúng cohort đã quan sát; khoảng ước lượng chỉ có ý nghĩa khi suy rộng đến một quá trình hoặc tổng thể phù hợp. Nó cũng không xử lý được lỗi tracking, thay đổi kênh thu hút, mùa vụ hoặc các workspace không độc lập.

Không có một ngưỡng số quan sát tối thiểu phù hợp cho mọi chỉ số. Hãy thống nhất trước với người phân tích dữ liệu mức thông tin cần có cho quyết định. Khi dữ liệu ít, báo cáo số đếm, khoảng bất định phù hợp và giới hạn suy luận; đừng dùng nhiều chữ số thập phân để tạo cảm giác chắc chắn.

Phép xấp xỉ đối xứng ở ví dụ không phải lựa chọn mặc định cho mẫu nhỏ hoặc tỷ lệ sát 0 hay 1. [NIST/SEMATECH về khoảng tin cậy cho tỷ lệ](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) trình bày các cách như Wilson và khoảng nhị thức chính xác để tra cứu khi cần phân tích sâu hơn.

### 3.4. Khi chưa có baseline

Đối với sản phẩm mới hoặc hành vi mới chưa được đo:

- Ghi baseline là **chưa xác định**, kèm nguyên nhân.
- Đặt một mốc có người phụ trách để hoàn thiện tracking và thu thập kỳ dữ liệu đầu tiên.
- Nếu cần target để lập kế hoạch, ghi rõ là **tạm thời**, dựa trên giả định nào và ngày xem xét lại.
- Không lấy số của đối thủ hoặc một sản phẩm khác làm baseline nội bộ. Chúng có thể là tham chiếu tham vọng, nhưng thường khác người dùng, định nghĩa và điều kiện vận hành.
- Phân biệt mốc “đo được chỉ số đáng tin cậy” với kết quả “cải thiện chỉ số”. Hoàn thành tracking không đồng nghĩa đã cải thiện giá trị cho người dùng.

## 4. Chọn target có căn cứ và đúng đơn vị

### 4.1. Bắt đầu từ giá trị, sau đó kiểm tra khả năng thực hiện

Target cần đủ ý nghĩa để thay đổi quyết định sản phẩm, không chỉ là một con số dễ đạt. Đồng thời, nó phải được đặt trong điều kiện nguồn lực và thời gian cụ thể.

Có thể xem xét năm nguồn căn cứ:

1. **Khoảng cách tới nhu cầu người dùng:** người dùng đang gặp trở ngại nào, mức cải thiện nào tạo ra khác biệt có ý nghĩa?
2. **Lịch sử nội bộ:** mức tốt nhất từng đạt trong điều kiện tương đồng, xu hướng và mức biến động thường thấy.
3. **Cấu trúc hành trình:** bước nào đang mất nhiều người dùng, tỷ lệ tối đa có thể cải thiện là bao nhiêu?
4. **Bằng chứng từ thử nghiệm hoặc nghiên cứu:** tác động đã được quan sát ở đâu, trên ai và trong điều kiện nào?
5. **Năng lực thực thi:** số vòng học hỏi còn kịp chạy, phụ thuộc liên đội, công suất hỗ trợ và chi phí triển khai.

Không cộng cơ học tác động kỳ vọng của nhiều sáng kiến nếu chúng tác động đến cùng người dùng hoặc cùng một điểm nghẽn. Một thay đổi có thể làm giảm dư địa của thay đổi tiếp theo.

Ví dụ, từ baseline 25%, đội cân nhắc target 35% vì mức tăng này có ý nghĩa đối với số nhóm đạt trải nghiệm cộng tác đầu tiên. Đội vẫn phải kiểm tra có đủ dư địa trong hành trình và đủ thời gian thử nghiệm hay không. “Lãnh đạo muốn số tròn” không phải luận cứ về tác động sản phẩm.

### 4.2. Điểm phần trăm khác phần trăm tăng tương đối

Từ 25% lên 35% có hai cách diễn đạt đều đúng nhưng không thay thế cho nhau:

```text
Mức tăng tuyệt đối = 35% − 25% = 10 điểm phần trăm
Mức tăng tương đối = (35% − 25%) / 25% = 40%
```

Nếu chỉ nói “tăng 10% từ mức 25%”, người đọc có thể hiểu là `25% × 1,10 = 27,5%`. Hãy ghi giá trị đầu, giá trị cuối và đơn vị thay đổi.

Khi baseline bằng 0, phép tính tăng tương đối theo công thức trên không xác định. Khi baseline rất nhỏ, phần trăm tăng tương đối có thể gây ấn tượng quá mức. Khi đó số đếm tuyệt đối và quy mô mẫu đặc biệt quan trọng.

### 4.3. Phân biệt tỷ lệ với quy mô tác động

Nếu dự báo cohort mục tiêu có 2.800 workspace:

- Giữ tỷ lệ 25% tương ứng khoảng 700 workspace kích hoạt.
- Đạt tỷ lệ 35% tương ứng 980 workspace kích hoạt.
- Chênh lệch là khoảng 280 workspace, với cùng giả định quy mô 2.800.

Đây là ước tính lập kế hoạch, không phải kết quả đã quan sát. Số 980 thay đổi khi lượng đăng ký thực tế thay đổi. Nếu Key Result cam kết tỷ lệ, không được đổi sang số đếm tuyệt đối chỉ vì lượng đăng ký tăng giúp số đếm đẹp hơn.

Ngược lại, một tỷ lệ tốt hơn trên mẫu số sụt mạnh có thể không tạo ra tổng giá trị mong đợi. Vì vậy cần xem đồng thời quy mô mẫu số, nhưng chỉ số bổ sung này không được dùng để thay đổi tiêu chí thành công sau khi đã biết kết quả.

### 4.4. Chọn đúng dạng target

| Dạng | Ví dụ | Lưu ý |
|---|---|---|
| Tối thiểu cần đạt | Tỷ lệ kích hoạt ít nhất 35% | Phải ghi rõ kỳ đánh giá và mẫu số |
| Trần không vượt | Tỷ lệ lỗi thiết lập không quá 1% | Cần xác định sự kiện lỗi và đơn vị đo |
| Khoảng mong muốn | Tồn kho hỗ trợ trong một dải vận hành đã thống nhất | Quá thấp hoặc quá cao đều có thể xấu |
| Mức duy trì | Giữ chất lượng dịch vụ khi tăng quy mô | Duy trì cũng có thể là kết quả có giá trị |
| Giảm thời gian | Đưa p90 thời gian xử lý từ 3 ngày xuống 1 ngày | Không thay p90 bằng trung bình khi báo cáo |

Không phải chỉ số nào cũng nên tăng. Với thời gian xử lý, lỗi hoặc tỷ lệ rời bỏ, hướng tốt thường là giảm. Với chỉ số có mức tối ưu theo khoảng, “càng nhiều càng tốt” là giả định sai.

### 4.5. Chốt mức cam kết và ngưỡng bảo vệ

Đội cần thống nhất target là mức phải đáp ứng theo kế hoạch hay một mức thử thách có bất định cao. Đây là quyết định quản trị của tổ chức, không có quy tắc chung rằng mọi OKR đều phải có cùng mức độ chắc chắn hoặc cùng cách chấm điểm.

Nếu dùng các mức tối thiểu, kỳ vọng và thử thách, phải chỉ rõ mức nào quyết định đánh giá chính thức. Không được công bố mức cao để tạo động lực rồi âm thầm chấm theo mức thấp khi kết thúc kỳ.

**Ngưỡng bảo vệ** là điều kiện không được làm xấu quá mức khi tối ưu chỉ số chính. Ví dụ:

- Tỷ lệ workspace gặp lỗi kỹ thuật khi thiết lập không vượt 1%.
- Số yêu cầu hỗ trợ liên quan onboarding không vượt 8 yêu cầu trên 100 workspace đủ điều kiện.
- Không vượt giới hạn chi phí, quyền riêng tư hoặc yêu cầu vận hành đã được phê duyệt.

Các ngưỡng phải được lựa chọn theo rủi ro thực tế, không sao chép từ ví dụ này. Cần quy định nguồn đo, cửa sổ đo và cách xử lý khi vi phạm. Không phải đánh đổi nào cũng được phép, ngay cả khi chỉ số chính vượt target.

## 5. Đặt thời hạn theo hành vi và độ trễ dữ liệu

### 5.1. Phân biệt bốn chiếc đồng hồ

Một kết quả thường liên quan ít nhất bốn mốc:

1. **Hạn triển khai:** thay đổi cần được đưa vào sử dụng khi nào?
2. **Cửa sổ đánh giá:** nhóm người dùng hoặc giao dịch nào được đưa vào kỳ đo?
3. **Hạn hành vi:** mỗi đối tượng có bao lâu để đạt điều kiện thành công?
4. **Ngày chốt báo cáo:** khi nào dữ liệu đã đủ và được xác nhận?

Với một chỉ số “trong 7 ngày”, việc kết thúc quý không làm biến mất nhu cầu chờ đủ 7 ngày. Báo cáo ngay vào ngày cuối quý có thể đánh giá thấp cohort mới nhất vì một phần người dùng chưa có đủ thời gian thành công.

Ví dụ cho quý III trong tình huống giả định:

| Mốc | Quy ước |
|---|---|
| Baseline | Workspace tạo từ 1/6 đến hết 28/6; dữ liệu khóa ngày 6/7 |
| Kỳ thực hiện | Từ tháng 7 đến hết tháng 9 |
| Cửa sổ cohort mục tiêu | Workspace tạo từ 1/9 đến hết 30/9 |
| Cửa sổ hành vi | Tối đa 168 giờ tính từ lúc tạo từng workspace |
| Hết thời gian quan sát | Đến hết ngày 7/10 để bao phủ workspace cuối cohort |
| Chốt kết quả | Ngày 8/10, nếu kiểm tra độ trễ và chất lượng dữ liệu đạt yêu cầu |

Ở đây “đạt target cho cohort tháng 9” không có nghĩa “tất cả hành vi phải xảy ra trước 23:59 ngày 30/9”. Nếu doanh nghiệp thực sự yêu cầu kết quả được xác nhận trước ngày 30/9, phải chọn cohort kết thúc đủ sớm, chẳng hạn hết ngày 22/9 và dành thời gian kiểm tra dữ liệu. Cần sửa hợp đồng thời gian ngay từ đầu, không cắt cửa sổ của người dùng cuối kỳ.

### 5.2. Lập kế hoạch ngược từ kết quả

Từ ngày chốt kết quả, đi ngược để dành đủ thời gian cho từng bước trong sơ đồ. Các mũi tên mô tả thứ tự thực hiện xuôi; nhánh chờ ngăn đội công bố kết luận khi dữ liệu chưa đủ:

```mermaid
flowchart TD
    A["Thiết lập đo lường và hiểu điểm nghẽn"] --> B["Thu thập đủ dữ liệu thử nghiệm"]
    B --> C["Ra quyết định từ bằng chứng"]
    C --> D["Triển khai an toàn trước cohort mục tiêu"]
    D --> E["Cohort tiếp cận trải nghiệm cần đánh giá"]
    E --> F["Chờ đủ cửa sổ hành vi của từng workspace"]
    F --> G["Chờ dữ liệu đến muộn và đối soát"]
    G --> H{"Dữ liệu đủ và đáng tin cậy?"}
    H -->|Chưa| I["Owner báo tạm thời và giao xử lý lỗi dữ liệu"]
    I --> G
    H -->|Có| J["So target và ngưỡng bảo vệ rồi chốt kết quả"]
```

Trong ví dụ, nếu muốn toàn bộ cohort tháng 9 được tiếp cận một thay đổi như điều kiện thông thường, thay đổi đó phải sẵn sàng trước đầu tháng 9. Nếu chỉ triển khai vào ngày 25/9, tỷ lệ chung của cả tháng sẽ pha trộn nhiều mức tiếp xúc khác nhau. Đội vẫn có thể báo cáo kết quả cohort đã cam kết, nhưng không được coi đó là phép đo thuần tác động của phiên bản mới.

Mốc trung gian có thể gồm:

- Ngày 15/7: xác nhận tracking và bản định nghĩa chỉ số.
- Ngày 31/7: hoàn tất tìm hiểu điểm nghẽn, bắt đầu thử nghiệm ưu tiên.
- Ngày 25/8: quyết định tiếp tục, điều chỉnh hoặc dừng dựa trên bằng chứng sẵn có.
- Trước ngày 1/9: hoàn tất triển khai nếu bằng chứng và điều kiện an toàn cho phép.

Các ngày này là giả định lập kế hoạch. Không được kết luận thử nghiệm “đã đủ bằng chứng” chỉ vì đến mốc lịch. Nếu dữ liệu chưa đủ, phải báo rủi ro và lựa chọn phương án, không làm nhẹ tiêu chuẩn đo lường để kịp hạn.

### 5.3. Quy định cách dùng dữ liệu tạm thời

Trong kỳ, dashboard có thể hiển thị:

- Cohort đã trưởng thành để theo dõi xu hướng có thể so sánh.
- Cohort chưa trưởng thành, gắn rõ nhãn **tạm thời, chưa đủ 168 giờ**.
- Chỉ báo sớm như tỷ lệ tạo dự án trong ngày đầu, dùng để tìm điểm nghẽn chứ không tự thay thế tỷ lệ kích hoạt 7 ngày.

Không trộn số của cohort chưa đủ thời gian với số đã trưởng thành rồi so trực tiếp với baseline. Nếu dự báo khả năng đạt target, tách nhãn **thực tế**, **ước tính** và **dự báo**.

## 6. Chỉ định chủ sở hữu và quyền quyết định

### 6.1. Một người chịu trách nhiệm chính, nhiều người cùng đóng góp

Ghi “đội Product” vào cột owner thường không đủ. Khi thiếu dữ liệu, có phụ thuộc bị chậm hoặc cần lựa chọn phạm vi, phải biết ai đưa vấn đề ra và theo đuổi đến khi có quyết định.

Chủ sở hữu Key Result có trách nhiệm:

- Bảo đảm các bên hiểu cùng định nghĩa, target và thời hạn.
- Duy trì một nguồn báo cáo đáng tin, có người phụ trách dữ liệu rõ ràng.
- Theo dõi tiến triển, nêu rủi ro và đề xuất hành động khi giả định không còn đúng.
- Điều phối các bên đóng góp và làm rõ các phụ thuộc.
- Báo cáo kết quả cuối kỳ, kể cả khi không đạt.
- Giải thích điều đội đã học và đề xuất bước tiếp theo.

Owner không nhất thiết tự viết truy vấn, phát triển tính năng hoặc xử lý mọi yêu cầu hỗ trợ. Owner cũng không thể bảo đảm mọi kết quả ngoài tầm kiểm soát. Trách nhiệm cần đi cùng quyền điều phối, khả năng tiếp cận dữ liệu và một đường leo thang khi phải nhờ cấp có thẩm quyền quyết định.

### 6.2. Tách các vai trò dễ bị nhập nhằng

| Vai trò trong tình huống | Người giả định | Trách nhiệm cụ thể |
|---|---|---|
| Chủ sở hữu Key Result | Lan, PM phụ trách kích hoạt | Điều phối tiến độ, trình bày đánh đổi, đề xuất hành động và báo cáo kết quả |
| Phụ trách dữ liệu | Minh, chuyên viên phân tích | Xác nhận định nghĩa triển khai, chất lượng dữ liệu và số liệu báo cáo |
| Phụ trách kỹ thuật | Huy, trưởng nhóm kỹ thuật | Ước lượng, triển khai, theo dõi lỗi và xử lý rủi ro kỹ thuật |
| Phụ trách hỗ trợ | Hà, trưởng nhóm hỗ trợ | Theo dõi yêu cầu onboarding, phản hồi vấn đề và năng lực tiếp nhận |
| Người duyệt thay đổi cam kết | Người phụ trách sản phẩm được chỉ định | Quyết định thay đổi phạm vi, target hoặc nguồn lực sau khi xem bằng chứng |

Đây là cách phân vai minh họa, không phải mọi tổ chức đều cần các chức danh này. Điều bắt buộc về mặt vận hành là không để các quyết định quan trọng rơi vào khoảng trống.

Không cần đặt cùng một người làm owner cho mọi Key Result chỉ vì họ là người có cấp bậc cao nhất. Hãy chọn người gần quyết định và có khả năng điều phối kết quả nhất. Nếu sản phẩm có nhiều chỉ số phụ thuộc nhau, người phụ trách mục tiêu chung cần giúp xử lý xung đột ưu tiên.

### 6.3. Làm rõ giới hạn và chuyển giao

Trước khi chốt owner, kiểm tra:

- Người này đã nhận trách nhiệm hay chỉ được điền tên?
- Họ có đủ thời gian và quyền ưu tiên các công việc liên quan không?
- Phụ thuộc nào thuộc đội khác, ai là đầu mối, đã có cam kết hay chưa?
- Khi cần thêm nguồn lực hoặc thay đổi kế hoạch, ai quyết định và trong bao lâu?
- Khi owner nghỉ phép hoặc chuyển vai trò, ai tiếp nhận?

Nếu chưa có người nhận trách nhiệm, ghi **chưa phân công** và xem đó là một vấn đề phải giải quyết. Không dùng một tên nhóm để che sự thiếu hụt này. Khi đổi owner, ghi ngày hiệu lực, bàn giao định nghĩa, dữ liệu, rủi ro và quyết định còn mở; không mặc định rằng đổi tên là đã bàn giao xong.

## 7. Ví dụ hoàn chỉnh: từ ý định tới cam kết có thể vận hành

### 7.1. Bối cảnh và giả thuyết

Một sản phẩm quản lý công việc muốn giúp workspace mới của doanh nghiệp nhỏ nhận ra giá trị cộng tác. Đội nghi ngờ luồng tạo dự án và mời đồng nghiệp đang tạo nhiều trở ngại. Đây là giả thuyết cần kiểm chứng, chưa phải nguyên nhân đã được chứng minh.

Mọi số liệu dưới đây là dữ liệu giả định cho bài học.

| Trường | Nội dung đã thống nhất |
|---|---|
| Objective | Giúp nhóm khách hàng mới sớm trải nghiệm giá trị cộng tác |
| Chỉ số chính | Tỷ lệ workspace tự đăng ký đủ điều kiện hoàn tất kích hoạt trong 168 giờ |
| Định nghĩa kích hoạt | Tạo ít nhất một dự án và có ít nhất một đồng nghiệp chấp nhận lời mời trong 168 giờ từ khi tạo workspace |
| Phân khúc | Doanh nghiệp dưới 50 nhân sự, theo thông tin ghi nhận lúc tạo workspace |
| Baseline | 500/2.000 workspace = 25%, cohort 1–28/6, dữ liệu khóa 6/7 |
| Target | Ít nhất 35% cho toàn bộ cohort tạo trong tháng 9; tăng 10 điểm phần trăm so với baseline |
| Hạn quan sát | Đến hết ngày 7/10; mỗi workspace vẫn có đúng cửa sổ 168 giờ |
| Ngày báo cáo chính thức | 8/10 nếu dữ liệu đạt kiểm tra chất lượng; nếu chưa đạt phải báo là đang chờ xác nhận |
| Chủ sở hữu | Lan, PM phụ trách kích hoạt |
| Phụ trách dữ liệu | Minh, xác nhận bảng cohort và truy vấn phiên bản 1 |
| Nhịp xem xét | Hằng tuần, xem riêng cohort đã trưởng thành, rủi ro và quyết định cần đưa ra |

Ngưỡng bảo vệ trong cùng tình huống:

| Chỉ số | Baseline giả định | Ngưỡng cho cohort mục tiêu | Quy tắc đo |
|---|---:|---:|---|
| Tỷ lệ gặp lỗi kỹ thuật khi thiết lập | 12/2.000 = 0,6% | Không quá 1% | Số workspace có ít nhất một lỗi thiết lập được ghi nhận trong 168 giờ / số workspace đủ điều kiện |
| Yêu cầu hỗ trợ onboarding | 120/2.000 × 100 = 6 | Không quá 8 yêu cầu/100 workspace | Tổng yêu cầu hỗ trợ onboarding được mở trong 168 giờ / số workspace đủ điều kiện × 100 |

Chỉ số hỗ trợ là **số yêu cầu trên 100 workspace**, không phải tỷ lệ workspace có yêu cầu: một workspace có thể mở nhiều yêu cầu. Phải giữ khác biệt này khi tính và diễn giải. Tình huống giả định rằng hệ thống phân loại yêu cầu hỗ trợ đủ tin cậy và dữ liệu được đối soát theo lịch báo cáo.

### 7.2. Câu Key Result và thông tin đi kèm

> Nâng tỷ lệ kích hoạt 7 ngày của workspace tự đăng ký thuộc doanh nghiệp dưới 50 nhân sự từ 25% lên ít nhất 35% cho cohort tháng 9, theo định nghĩa phiên bản 1; chốt kết quả ngày 8/10. Lan chịu trách nhiệm điều phối. Tỷ lệ lỗi thiết lập không vượt 1% và yêu cầu hỗ trợ onboarding không vượt 8/100 workspace.

Bản mô tả chi tiết vẫn phải được lưu cùng câu này để người khác thấy đầy đủ ngày baseline, điều kiện loại trừ và quy tắc khóa dữ liệu.

Các sáng kiến được ưu tiên có thể gồm nghiên cứu người dùng bỏ dở, thử lời mời ngắn hơn hoặc đơn giản hóa bước tạo dự án. Đây là các cách làm có thể thay đổi khi có bằng chứng mới. Không ghi sẵn rằng mỗi sáng kiến chắc chắn đóng góp một số điểm phần trăm.

### 7.3. Tự kiểm tra cách kết luận cuối kỳ

Giả sử cohort tháng 9 có kết quả đã được xác nhận:

- 2.800 workspace đủ điều kiện.
- 952 workspace kích hoạt trong 168 giờ.
- 28 workspace gặp ít nhất một lỗi thiết lập.
- 210 yêu cầu hỗ trợ onboarding.

Tính toán:

```text
Kích hoạt = 952 / 2.800 = 34%
Thay đổi so với baseline = 34% − 25% = +9 điểm phần trăm
Tăng tương đối so với baseline = 9 / 25 = 36%

Tỷ lệ gặp lỗi = 28 / 2.800 = 1%
Hỗ trợ = 210 / 2.800 × 100 = 7,5 yêu cầu/100 workspace
```

Kết luận đúng là: **chưa đạt target 35%; hai ngưỡng bảo vệ đã đáp ứng**. Để đạt 35% trên đúng 2.800 workspace cần ít nhất 980 workspace kích hoạt, nên kết quả thiếu 28 workspace so với ngưỡng đó. Không làm tròn 34% thành “xấp xỉ đạt” rồi đổi tiêu chí đánh giá.

Có thể nói kết quả quan sát đã cải thiện 9 điểm phần trăm so với baseline. Không thể chỉ từ so sánh trước và sau này kết luận onboarding mới gây ra toàn bộ mức tăng. Thay đổi cơ cấu khách hàng, kênh thu hút hoặc các thay đổi sản phẩm khác vẫn có thể góp phần. Nếu cần ước lượng tác động nhân quả, phải thiết kế thử nghiệm hoặc phương pháp đánh giá phù hợp từ trước.

Nếu tổ chức có quy tắc chấm mức tiến triển, hãy áp dụng quy tắc đã công bố. Không đồng nhất `34/35` với tỷ lệ hoàn thành phần cải thiện: tỷ số đó bỏ qua baseline. Cũng không mặc định mọi Key Result đều phải quy đổi thành một điểm số liên tục; báo cáo baseline, target, thực tế và lý do thường rõ hơn một con số đơn lẻ.

### 7.4. Phân tích lựa chọn thiết kế

1. **Đếm workspace thay vì lượt sự kiện:** giá trị cần tạo là một nhóm bắt đầu cộng tác; khử trùng theo workspace ngăn một nhóm hoạt động nhiều làm tăng giả số nhóm thành công. Chốt phân khúc lúc tạo cũng tránh chuyển nhóm sau khi đã biết kết quả.
2. **Đòi hỏi đồng thời tạo dự án và có người chấp nhận lời mời:** gửi lời mời chỉ thể hiện ý định, chưa chứng minh trải nghiệm cộng tác. Định nghĩa này mạnh hơn một lượt nhấp nhưng vẫn là chỉ báo đại diện cần kiểm chứng bằng duy trì sử dụng.
3. **Tách cohort tháng 9 khỏi ngày báo cáo tháng 10:** mỗi workspace được hưởng cùng 168 giờ, không bị thiệt vì đăng ký cuối tháng. Dữ liệu đến muộn có thể thay ngày xác nhận, không tự kéo dài thời gian hành vi được tính.
4. **Tách owner, người xác nhận dữ liệu và ngưỡng bảo vệ:** Lan điều phối nhưng Minh xác nhận số liệu; kiểm tra lỗi và hỗ trợ giúp tránh tối ưu kích hoạt bằng cách đẩy gánh nặng sang vận hành. [Atlassian Team Playbook](https://www.atlassian.com/team-playbook/plays/okrs) cũng phân công owner cho từng KR và yêu cầu bảo vệ chất lượng khi theo đuổi kết quả.

### 7.5. Bộ quy tắc nghiệm thu và nhánh ngoại lệ

Bảng sau là sản phẩm vận hành đi kèm bản ghi và câu KR, không phải một bộ target mới. Kiểm tra dữ liệu trước khi đánh giá kết quả; khi đã đủ dữ liệu thì đánh giá chỉ số chính và từng ngưỡng bảo vệ riêng biệt.

| Điều kiện đầu vào hoặc tình huống | Quy tắc xử lý và đầu ra | Người theo dõi |
|---|---|---|
| Workspace thuộc cohort tháng 9, phân khúc hợp lệ, không nằm trong danh sách nội bộ/thử nghiệm | Đưa một lần vào mẫu số, kể cả khi không quay lại sử dụng | Minh đối soát điều kiện lọc |
| Cả hai hành vi hợp lệ xảy ra từ lúc tạo đến đúng hạn 168 giờ | Đưa một lần vào tử số; sự kiện lặp không tăng số workspace thành công | Minh kiểm tra thời gian và khử trùng |
| Chấp nhận lời mời ở giờ thứ 169, dù dự án đã được tạo trước hạn | Giữ workspace trong mẫu số nhưng không tính kích hoạt; không nới cửa sổ vì thiếu target | Lan bảo vệ định nghĩa đã chốt |
| Hành vi xảy ra đúng hạn nhưng bản ghi chưa tới hệ thống báo cáo | Chờ dữ liệu và đối soát theo lịch đã thống nhất; dùng thời gian xảy ra hành vi, không thay bằng thời gian bản ghi tới | Minh xác nhận, Lan báo trạng thái chờ |
| Chưa trưởng thành toàn bộ cohort, thiếu sự kiện hoặc không có workspace đủ điều kiện | Ghi “chưa đủ điều kiện kết luận”; không biến mẫu số 0 thành tỷ lệ 0% và không tuyên bố đạt | Minh nêu lỗi, Lan giao hành động và ngày cập nhật |
| Dữ liệu hợp lệ, kích hoạt ít nhất 35%, lỗi không quá 1%, hỗ trợ không quá 8/100 workspace | Ghi đạt KR cùng số đếm, nguồn và thời điểm xác nhận; không suy ra quan hệ nhân quả chỉ từ trước–sau | Lan chốt báo cáo sau xác nhận của Minh |
| Dữ liệu hợp lệ nhưng chỉ số chính thấp hơn 35% | Ghi chưa đạt target, báo riêng từng ngưỡng bảo vệ và phân tích khoảng cách; không hạ target hồi tố | Lan đề xuất bước học hỏi tiếp theo |
| Dữ liệu hợp lệ, chỉ số chính đạt nhưng ít nhất một ngưỡng bảo vệ bị vượt | Ghi “đạt chỉ số chính, vi phạm ngưỡng bảo vệ”, không nghiệm thu KR như thành công toàn diện; dừng mở rộng thay đổi đang gây hại, điều tra và trình người có quyền quyết định cách khắc phục | Lan phối hợp Huy hoặc Hà theo loại vi phạm |

**Kiểm tra biên thời gian:** workspace tạo lúc 23:00 ngày 30/9 theo `Asia/Ho_Chi_Minh`, đã tạo dự án và có đồng nghiệp chấp nhận lúc 22:00 ngày 7/10, hoàn thành sau 167 giờ nên được tính. Nếu chấp nhận lúc 00:00 ngày 8/10 thì đã qua 169 giờ và không được tính, dù báo cáo chính thức cũng diễn ra ngày 8/10. Trường hợp chấp nhận đúng 23:00 ngày 7/10 được tính vì hợp đồng quy định trước hoặc đúng 168 giờ.

**Đầu ra cuối kỳ cho dữ liệu mục 7.3:** Lan công bố “34%, tăng 9 điểm phần trăm, chưa đạt 35%; lỗi 1% và hỗ trợ 7,5/100 đều trong ngưỡng”, kèm Minh xác nhận dữ liệu. Hành động kế tiếp trong tình huống học tập là Minh phân tách kết quả theo cơ cấu khách hàng và Lan xem lại giả thuyết với đội vào ngày 15/10; chưa tuyên bố onboarding là nguyên nhân của toàn bộ mức tăng và không đổi target của kỳ đã đóng.

## 8. Theo dõi và điều chỉnh mà không dời cột gôn

### 8.1. Một buổi kiểm tra tiến triển nên dẫn tới quyết định

Mỗi nhịp xem xét chỉ cần trả lời các câu cốt lõi:

1. Số liệu nào đã đủ điều kiện so sánh? Có vấn đề chất lượng dữ liệu không?
2. Thực tế đang ở đâu so với baseline, target và dự kiến tiến độ?
3. Ngưỡng bảo vệ có đang bị đe dọa không?
4. Bằng chứng mới làm giả thuyết nào mạnh hơn hoặc yếu đi?
5. Cần tiếp tục, dừng, thay thứ tự ưu tiên hay xin quyết định gì?
6. Ai làm việc tiếp theo và đến khi nào?

Một báo cáo “đã làm 80% backlog” không thay thế được câu trả lời về kết quả. Ngược lại, chỉ nêu chỉ số giảm mà không chỉ ra hành động hoặc điều cần điều tra cũng chưa giúp đội điều hành.

Không buộc tiến độ kết quả phải đi theo đường thẳng. Nếu phần lớn tác động chỉ có sau khi triển khai, đầu kỳ có thể ít thay đổi. Tuy vậy, các mốc học hỏi hoặc triển khai trễ vẫn là dấu hiệu cần xem lại xác suất đạt mục tiêu.

### 8.2. Những tình huống cần phân biệt

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Tracking bị lỗi, baseline tính sai | Sửa và tái tính nếu có thể; lưu số cũ, số mới, nguyên nhân và người xác nhận |
| Một sáng kiến không hiệu quả | Đổi cách làm hoặc ưu tiên dựa trên bằng chứng; chưa đủ lý do tự hạ target |
| Phụ thuộc quan trọng bị chậm | Owner đưa ra phương án, đánh giá ảnh hưởng và xin quyết định khi vượt quyền |
| Chiến lược hoặc phạm vi phân khúc thay đổi | Đánh giá lại cam kết, phê duyệt phiên bản mới và giữ lịch sử |
| Thấy khó đạt vào cuối kỳ | Báo dự báo không đạt, nguyên nhân và bước tiếp theo; không sửa target để làm đẹp kết quả |
| Có bằng chứng tác hại đáng kể | Ưu tiên giới hạn rủi ro theo quy tắc đã chốt, dù chỉ số chính đang tăng |

Khi thay đổi cam kết là hợp lý, ghi ít nhất ngày thay đổi, nội dung cũ và mới, bằng chứng, người quyết định và ảnh hưởng đến đánh giá. Target không phải bất biến trong mọi hoàn cảnh, nhưng không được sửa mà không để lại dấu vết.

## 9. Mẫu bản ghi áp dụng cho sản phẩm của bạn

Mẫu sau là điểm bắt đầu. Không điền số liệu chưa biết bằng con số có vẻ hợp lý.

```text
Objective:
Vấn đề người dùng hoặc giá trị cần cải thiện:

Tên chỉ số và phiên bản định nghĩa:
Đơn vị quan sát:
Đối tượng đủ điều kiện:
Tử số / mẫu số hoặc cách tính:
Sự kiện thành công và cửa sổ hành vi:
Quy tắc loại trừ, khử trùng và múi giờ:
Nguồn dữ liệu và người xác nhận:

Baseline: [giá trị, số đếm, kỳ cohort, ngày khóa dữ liệu]
Giới hạn của baseline:
Target: [giá trị, chiều tốt/xấu, đơn vị]
Mức thay đổi: [tuyệt đối và/hoặc tương đối, nếu có nghĩa]
Căn cứ chọn target và giả định quan trọng:
Mức cam kết đã thống nhất:

Cửa sổ cohort mục tiêu:
Hạn triển khai cần thiết:
Hạn quan sát đủ hành vi:
Độ trễ dữ liệu cho phép và ngày chốt báo cáo:
Ngưỡng bảo vệ: [định nghĩa, baseline, ngưỡng, cách xử lý vi phạm]

Chủ sở hữu Key Result:
Người phụ trách dữ liệu:
Các bên đóng góp và phụ thuộc:
Người có quyền duyệt thay đổi cam kết:
Nhịp cập nhật và nơi xem nguồn báo cáo thống nhất:
Mốc kiểm chứng giả định / quyết định tiếp theo:
Lịch sử thay đổi:
```

Một bản ghi đủ thông tin không nhất thiết dài. Điều quan trọng là không bỏ trống các quyết định khiến người thực thi hoặc người đánh giá hiểu khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Điền baseline bằng 0 khi chưa có tracking | Nhầm thiếu thông tin với không có thành công; mức cải thiện sau đó bị thổi phồng và tăng tương đối không xác định | Sai: “0% → 30%”. Đúng: “baseline chưa xác định; Minh xác nhận tracking và kỳ đo đầu tiên vào mốc đã chốt”; target chỉ ghi tạm thời nếu còn giả định |
| Lấy trung bình 20% và 40% thành 30% khi hai nhóm khác quy mô | Cho mỗi phân khúc cùng trọng số dù đơn vị đo là workspace; baseline tổng sai | Cộng số kích hoạt rồi chia tổng workspace; ví dụ 300/1.500 và 200/500 phải gộp thành 500/2.000 = 25% |
| Viết “tăng 10%” khi muốn đi từ 25% lên 35% | Trộn phần trăm tương đối với điểm phần trăm; hai bên cam kết mức cuối khác nhau | Ghi “25% → 35%, tăng 10 điểm phần trăm, tương đương tăng tương đối 40%” và giữ một đơn vị khi đối chiếu |
| Chốt tỷ lệ 7 ngày ngay ngày cuối tháng cho toàn bộ cohort tháng đó | Những workspace mới chưa đủ cơ hội hoàn thành; kết luận thấp giả hoặc không thể so với baseline | Chờ workspace cuối cohort đủ 168 giờ và qua kiểm tra dữ liệu; nếu cần báo sớm, chỉ so cohort trưởng thành và gắn nhãn phần chưa đủ |
| Ghi owner là “Product + Data” và chờ nhau khi truy vấn lỗi | Trách nhiệm và quyền quyết định bị bỏ trống; không ai đưa vấn đề tới người giải quyết | Chỉ định một owner KR đã nhận việc, một người xác nhận dữ liệu và người có thẩm quyền xử lý phụ thuộc; ghi cả người tiếp nhận khi bàn giao |
| Chỉ số chính vượt target nên bỏ qua lỗi thiết lập tăng | Tối ưu cục bộ chuyển chi phí sang người dùng và hỗ trợ, làm sai điều kiện thành công | Báo riêng chính và bảo vệ; ví dụ kích hoạt 36% nhưng lỗi 1,2% phải ghi vi phạm trần 1%, điều tra và xử lý theo quy tắc, không báo thành công toàn diện |
| Đổi kích hoạt từ “chấp nhận lời mời” thành “gửi lời mời” cuối kỳ | Thay phép đo để làm đẹp kết quả; baseline và thực tế không còn so được | Giữ kết quả theo phiên bản cũ; nếu thay đổi có lý do, lưu phiên bản, phê duyệt và tái tính lịch sử hoặc công bố chuỗi bị ngắt |

## Bài thực hành

### Bài 1: Sửa một Key Result mơ hồ

Một đội viết: “Tăng activation 20% trước cuối quý, team Growth phụ trách.” Hiện chỉ biết dashboard hiển thị 30%, nhưng chưa rõ đó là tỷ lệ của người dùng hay workspace, kỳ nào và hành vi nào được tính.

Yêu cầu:

1. Chỉ ra ít nhất sáu thông tin còn thiếu.
2. Giải thích hai cách hiểu khác nhau của “tăng 20%”.
3. Viết một phiên bản có chỗ trống được đánh dấu rõ, không tự bịa baseline đã được xác nhận.

### Bài 2: Kiểm tra baseline và target

Dữ liệu của hai phân khúc trong cùng kỳ đã trưởng thành:

- Phân khúc A: 800 workspace, trong đó 160 kích hoạt.
- Phân khúc B: 200 workspace, trong đó 100 kích hoạt.

Đội đặt target 32% cho kỳ sau và dự báo có 1.500 workspace đủ điều kiện.

Yêu cầu:

1. Tính baseline chung đúng.
2. Tính mức tăng theo điểm phần trăm và phần trăm tương đối.
3. Tính số workspace kích hoạt ở target và phần tăng so với giữ nguyên tỷ lệ baseline trên cùng quy mô dự báo.
4. Nêu một lý do không thể kết luận sản phẩm tốt hơn chỉ vì tỷ lệ chung kỳ sau tăng.

### Bài 3: Phát hiện lỗi thời hạn và trách nhiệm

Một Key Result đo tỷ lệ quay lại trong 14 ngày của tài khoản tạo từ 1/11 đến hết 30/11. Nhóm dự định chốt kết quả chính thức lúc cuối ngày 30/11. Dashboard đang cập nhật trễ tối đa 24 giờ. Cột owner ghi “Product + Data”; chưa ai có trách nhiệm xử lý khi truy vấn thiếu dữ liệu.

Yêu cầu:

1. Chỉ ra lỗi thời hạn.
2. Đề xuất mốc chốt dữ liệu đủ thận trọng với giả định hành vi được quan sát trong 336 giờ từ lúc tạo.
3. Phân công lại trách nhiệm chính và trách nhiệm dữ liệu.
4. Nêu cách hiển thị kết quả nếu vẫn cần báo tiến độ vào ngày 30/11.

### Bài 4: Thiết kế cam kết và quyết định khi ngưỡng bảo vệ bị vi phạm

Một sản phẩm đặt lịch muốn tăng tỷ lệ người dùng mới đặt thành công lịch hẹn đầu tiên trong 72 giờ. Các dữ kiện độc lập với case workspace ở trên:

- Baseline: cohort 1–21/7, có 180/600 người dùng mới hợp lệ thành công; dữ liệu đã xác nhận ngày 26/7.
- Người dùng hợp lệ là tài khoản tự đăng ký ở Việt Nam, không thuộc danh sách nội bộ/thử nghiệm; một người chỉ tính một lần. Thành công là lịch được nhà cung cấp xác nhận trong 72 giờ từ lúc tài khoản được tạo, theo định nghĩa v1.
- Dữ liệu lấy từ bảng cohort đăng ký và nhật ký xác nhận lịch do An phụ trách, xếp ngày theo `Asia/Ho_Chi_Minh`, độ trễ tối đa 24 giờ.
- Khảo sát bước xác nhận và thử nghiệm thăm dò gợi ý còn dư địa cải thiện; đội chọn target lập kế hoạch ít nhất 40% cho cohort 1–30/9, nhưng chưa coi tác động nhân quả là đã xác nhận.
- Quy tắc bảo vệ: không quá 2% người dùng đủ điều kiện gặp ít nhất một lỗi thanh toán trong 72 giờ. Khi vượt ngưỡng thì dừng mở rộng thử nghiệm, điều tra và trình người phụ trách sản phẩm quyết định khắc phục.
- Mai đã nhận vai trò owner; An xác nhận dữ liệu; Bình phụ trách kỹ thuật; người phụ trách sản phẩm duyệt thay đổi cam kết. Mai và An rà soát hằng tuần.
- Kết quả cohort tháng 9 đã đủ cửa sổ và được xác nhận: 1.000 người hợp lệ, 410 người đặt thành công, 25 người gặp lỗi thanh toán. Khi rà soát cuối kỳ, một bên đề nghị nâng trần lỗi từ 2% lên 3% để báo đạt.

Yêu cầu:

1. Viết bản cam kết ngắn có định nghĩa, baseline, target, người phụ trách, nguồn dữ liệu, ngưỡng bảo vệ và căn cứ chọn target; đánh dấu giới hạn bằng chứng.
2. Tính mức thay đổi cần đạt so với baseline và chọn ngày báo cáo đủ thận trọng cho cả cohort tháng 9.
3. Viết ít nhất ba quy tắc nghiệm thu, gồm nhánh dữ liệu chưa đủ và nhánh vi phạm bảo vệ; áp dụng để kết luận kết quả đã cho.
4. Viết quyết định xử lý đề nghị đổi trần lỗi cùng hành động kế tiếp có người phụ trách, không sửa lịch sử cam kết.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đối chiếu bài 1

Các mục thiếu có thể gồm định nghĩa activation, đơn vị quan sát, phân khúc, tử số và mẫu số, kỳ baseline, cỡ mẫu, target cuối, cửa sổ cohort mục tiêu, thời gian chờ hành vi, nguồn dữ liệu, ngày chốt báo cáo, người chịu trách nhiệm cụ thể và ngưỡng bảo vệ.

Nếu 30% là baseline hợp lệ thì:

- Tăng tương đối 20% cho target `30% × 1,20 = 36%`.
- Tăng 20 điểm phần trăm cho target `30% + 20% = 50%`.

Nhưng dữ liệu đề bài chưa đủ để xác nhận 30% là baseline. Một bản sửa phù hợp là:

> Tăng tỷ lệ [hành vi activation đã định nghĩa] của [đơn vị và phân khúc] từ [baseline cần xác minh, kỳ đo và cỡ mẫu] lên [target cuối cần chốt] cho cohort [ngày bắt đầu–kết thúc]; chốt kết quả ngày [đủ cửa sổ hành vi và độ trễ]. [Một người được chỉ định] chịu trách nhiệm điều phối; [người phụ trách dữ liệu] xác nhận số liệu. Không vượt [ngưỡng bảo vệ cần chốt].

Đây là bản nháp chưa thể coi là cam kết sẵn sàng thực thi. Các chỗ trống là công việc cần làm rõ, không phải phần được phép bỏ qua.

### Đối chiếu bài 2

```text
Baseline = (160 + 100) / (800 + 200) = 260 / 1.000 = 26%
Tăng tuyệt đối = 32% − 26% = 6 điểm phần trăm
Tăng tương đối = 6 / 26 ≈ 23,1%

Số kích hoạt ở target = 1.500 × 32% = 480
Số kích hoạt nếu giữ baseline = 1.500 × 26% = 390
Chênh lệch dự kiến trên cùng quy mô = 90 workspace
```

Không lấy trung bình đơn giản của 20% và 50% để ra 35%. Nếu phân khúc B, vốn có tỷ lệ 50%, chiếm tỷ trọng cao hơn ở kỳ sau, tỷ lệ chung có thể tăng mà tỷ lệ trong từng phân khúc không tăng. Cần kiểm tra cơ cấu và các yếu tố gây nhiễu trước khi diễn giải tác động sản phẩm.

### Đối chiếu bài 3

Tài khoản được tạo cuối ngày 30/11 chưa có đủ 336 giờ quan sát vào thời điểm chốt dự kiến. Cửa sổ hành vi của những tài khoản cuối cohort chỉ kết thúc vào cuối ngày 14/12. Với dữ liệu trễ tối đa 24 giờ, cần chờ qua cuối ngày 15/12 rồi kiểm tra tính đầy đủ; một mốc báo cáo phù hợp là ngày 16/12, nếu đối soát đạt yêu cầu và không có sự cố khác.

Có thể chỉ định một PM cụ thể làm owner Key Result, chịu trách nhiệm điều phối và báo rủi ro; một chuyên viên dữ liệu cụ thể chịu trách nhiệm truy vấn và kiểm tra chất lượng. Cần thêm người có thẩm quyền giải quyết khi hai bên không thể xử lý phụ thuộc, thay vì để “Product + Data” cùng chịu trách nhiệm một cách không rõ ràng.

Báo cáo ngày 30/11 vẫn có thể hiển thị cohort đã đủ 14 ngày và tách riêng cohort chưa trưởng thành, gắn nhãn tạm thời. Không gọi tỷ lệ của toàn bộ cohort tháng 11 ở ngày đó là kết quả chính thức. Nếu bắt buộc chốt trong tháng 11, phải thay đổi cửa sổ cohort từ trước và ghi rõ đó là một phạm vi khác.

### Đối chiếu bài 4

1. Bản cam kết có thể viết: “Với tài khoản tự đăng ký mới ở Việt Nam thuộc cohort 1–30/9, không gồm nội bộ/thử nghiệm, tăng tỷ lệ có lịch đầu tiên được nhà cung cấp xác nhận trong 72 giờ từ 180/600 = 30% của cohort 1–21/7, khóa 26/7, lên ít nhất 40% theo v1. Mỗi người tính một lần; đối soát bảng cohort và nhật ký xác nhận lịch theo `Asia/Ho_Chi_Minh`. Mai điều phối, An xác nhận dữ liệu; tỷ lệ người có lỗi thanh toán trong 72 giờ không quá 2%. Rà soát hằng tuần, công bố dự kiến 5/10 sau kiểm tra dữ liệu.” Căn cứ là điểm nghẽn và thử nghiệm thăm dò; mức 40% vẫn là giả thuyết lập kế hoạch, không phải tác động chắc chắn.
2. Baseline 30%; cải thiện cần đạt là 10 điểm phần trăm, tương đương `10/30 ≈ 33,3%` tương đối. Người đăng ký cuối ngày 30/9 có đủ 72 giờ vào cuối ngày 3/10; chờ thêm tối đa 24 giờ đến cuối ngày 4/10, rồi xác nhận ngày 5/10 nếu đối soát đạt. Không thể công bố kết quả chính thức cho toàn cohort ngay 30/9.
3. Ba quy tắc tối thiểu: chưa đủ quan sát/thiếu dữ liệu → chờ xác nhận; dữ liệu đủ và tỷ lệ thành công ít nhất 40%, lỗi không quá 2% → đạt cả hai; dữ liệu đủ nhưng lỗi vượt 2% → ghi vi phạm bảo vệ dù chỉ số chính đạt. Áp dụng: `410/1.000 = 41%`, chỉ số chính vượt target 1 điểm phần trăm; `25/1.000 = 2,5%`, vượt trần 0,5 điểm phần trăm, nên không nghiệm thu như thành công toàn diện. Cùng 1.000 người, trần cho phép tối đa 20 người gặp lỗi, thực tế nhiều hơn 5 người.
4. Không nâng trần hồi tố để báo đạt vì sẽ thay tiêu chí sau khi biết kết quả. Mai ghi đề nghị và lý do từ chối áp dụng cho kỳ đã đóng, dừng mở rộng theo quy tắc; Bình điều tra lỗi, An đối soát phạm vi ảnh hưởng. Mai tổng hợp phương án và trình người phụ trách sản phẩm trong lần rà soát kế tiếp. Nếu có căn cứ hợp lý để đổi ngưỡng cho kỳ tương lai, lưu phiên bản, ngày hiệu lực và người duyệt, giữ nguyên kết luận của tháng 9.

</details>

## Câu hỏi tự kiểm tra

1. Baseline khác “giá trị mới nhất trên dashboard” ở điểm nào?
2. Vì sao đưa tỷ lệ từ 25% lên 35% không phải là tăng tương đối 10%?
3. Mẫu số của cohort mục tiêu bằng 0 có đồng nghĩa kết quả bằng 0% và không đạt không?
4. Vì sao dữ liệu đến muộn và hành vi diễn ra muộn phải được xử lý khác nhau?
5. Chủ sở hữu KR khác người phụ trách truy vấn dữ liệu như thế nào, và cần làm gì khi owner chuyển vai trò?
6. Nếu thực tế cao hơn baseline và đạt target, vì sao vẫn chưa thể kết luận sáng kiến đã gây ra toàn bộ thay đổi hoặc KR thành công toàn diện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Baseline là mốc được chọn có lý do, đủ định nghĩa, kỳ đo, số đếm và chất lượng để so sánh. Giá trị mới nhất có thể chưa trưởng thành hoặc thuộc phân khúc khác nên chưa đủ làm mốc.
2. Mức chênh là 10 điểm phần trăm; chia cho mức xuất phát 25% được `10/25 = 40%` tương đối. Tăng tương đối 10% từ 25% chỉ cho 27,5%, nên phải ghi giá trị cuối.
3. Không. Phép chia cho 0 không xác định; ghi “không có đối tượng đủ điều kiện/chưa thể đánh giá” và điều tra lượng đầu vào hoặc bộ lọc. Gán 0% sẽ nhầm thiếu quan sát với có quan sát nhưng tất cả thất bại.
4. Một hành vi đúng trong 168 giờ có thể được ghi nhận trễ, nên cần chờ/đối soát theo hợp đồng dữ liệu và dùng thời gian xảy ra. Hành vi thực sự ở giờ 169 không đạt định nghĩa, kể cả hệ thống nhận ngay; không nới cửa sổ sau khi thấy số.
5. Owner giữ trách nhiệm điều phối, đề xuất quyết định, báo rủi ro và kết quả; người dữ liệu bảo đảm truy vấn và số liệu đáng tin. Khi chuyển vai trò, phải ghi ngày hiệu lực, người nhận và bàn giao định nghĩa, nguồn số, rủi ro, quyết định còn mở; đổi tên trên bảng chưa phải bàn giao xong.
6. So sánh trước–sau có thể bị ảnh hưởng bởi cơ cấu khách hàng, kênh thu hút và thay đổi khác nên chưa chứng minh nhân quả. Ngoài ra còn phải kiểm tra ngưỡng bảo vệ: đạt tỷ lệ kích hoạt nhưng gây lỗi vượt trần vẫn là vi phạm điều kiện đã chốt.

</details>

## Checklist nghiệm thu

Trước khi công bố một kết quả cần theo đuổi, xác nhận từng điều kiện sau:

- [ ] Tính lại được baseline từ số đếm, cohort và nguồn đã ghi; có người xác nhận chất lượng dữ liệu.
- [ ] Baseline và target dùng cùng phiên bản định nghĩa, đơn vị, phân khúc, quy tắc loại trừ và cửa sổ hành vi.
- [ ] Ghi giá trị target cuối cùng, chiều tốt/xấu và đơn vị thay đổi; không để “tăng X%” có hai nghĩa.
- [ ] Ghi căn cứ chọn target, mức cam kết được duyệt và giả định chưa được kiểm chứng.
- [ ] Kiểm tra quy mô mẫu số, cơ cấu khách hàng và bất định; quy định trạng thái không đánh giá được khi mẫu số bằng 0.
- [ ] Chọn ngày báo cáo sau khi đối tượng cuối cohort đủ cửa sổ hành vi và qua kiểm tra dữ liệu đến muộn.
- [ ] Ghi đủ từng ngưỡng bảo vệ, công thức, cửa sổ và hành động khi vượt ngưỡng, kể cả lúc chỉ số chính đạt.
- [ ] Có một owner đã nhận trách nhiệm, người xác nhận dữ liệu, người duyệt thay đổi và phương án bàn giao khi owner vắng mặt.
- [ ] Mỗi mốc lộ trình gắn với bằng chứng hoặc quyết định cần có; báo cáo tách thực tế trưởng thành, số tạm thời và dự báo.
- [ ] Lưu phiên bản cũ/mới, ngày hiệu lực, bằng chứng và người duyệt khi thay định nghĩa hoặc cam kết; không xóa kết quả không đạt.

## Ghi nhớ

**Điểm cần nhớ:** baseline cho biết đang ở đâu; target cho biết cần đi đến đâu; thời hạn quy định khi nào kết quả có ý nghĩa và đủ dữ liệu để xác nhận; chủ sở hữu bảo đảm kết quả được theo đuổi đến cùng. Cả bốn chỉ hữu ích khi cùng dựa trên một định nghĩa đo lường thống nhất, các giả định minh bạch và quyết định điều chỉnh có trách nhiệm.

## Tài liệu tham khảo

- [What Matters — What is an OKR? Definition and Examples](https://www.whatmatters.com/faqs/okr-meaning-definition-example)
  Tra cứu định nghĩa Objective/Key Result, tính đo lường được, thời hạn và sự khác nhau giữa cam kết với mức thử thách; không dùng ví dụ của nguồn làm benchmark cho sản phẩm của mình.
- [Atlassian Team Playbook — Objectives and Key Results](https://www.atlassian.com/team-playbook/plays/okrs)
  Tra cứu cách đặt kết quả, phân công owner, duy trì nhịp đánh giá và bảo vệ chất lượng; nhịp hoặc cách chấm điểm của Atlassian là lựa chọn của họ, không phải quy tắc bắt buộc cho mọi đội.
- [NIST/SEMATECH e-Handbook — Confidence intervals for a proportion](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm)
  Tra cứu bất định khi ước lượng tỷ lệ, khoảng Wilson và khoảng nhị thức chính xác; dùng để đánh giá độ vững của baseline khi suy rộng, không thay thế kiểm tra chất lượng tracking.
