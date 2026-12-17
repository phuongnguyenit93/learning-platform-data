# So sánh chi phí vòng đời, thời gian tạo giá trị và khả năng mở rộng

## 1. Mục tiêu và phạm vi đánh giá

Sau bài này, bạn có thể:

- lập phạm vi chi phí từ chuẩn bị đến vận hành, thay đổi và kết thúc sử dụng;
- so sánh phương án trên cùng kỳ hạn, khối lượng công việc và giả định;
- định nghĩa mốc tạo giá trị có bằng chứng, phân biệt với hoàn thành xây dựng hoặc đưa hệ thống vào vận hành;
- đánh giá khả năng mở rộng theo lưu lượng, người dùng, dữ liệu, tổ chức và năng lực quản trị;
- kiểm tra kết luận khi kỳ hạn, tốc độ tăng trưởng hoặc lịch thực hiện thay đổi;
- trình bày đánh đổi và phần chưa biết để người có quyền lựa chọn.

Một phương án có giá mua thấp chưa chắc có tổng chi phí thấp. Một phương án vận hành sớm chưa chắc tạo giá trị sớm nếu thiếu dữ liệu, người sử dụng hoặc bước xử lý tiếp theo. Một hệ thống đáp ứng nhiều yêu cầu mỗi giây chưa chắc giúp quy trình mở rộng nếu người xác minh chứng từ đã quá tải.

Bài dùng các phương án, số tiền, lịch và kịch bản **giả lập** để luyện phân tích. Không có báo giá sản phẩm, kết quả kiểm thử tải hoặc đo lường trước/sau thực tế. Các con số minh họa không phải định mức, cam kết dự án hay khuyến nghị mua.

## 2. Ba góc nhìn cần đặt cạnh nhau

| Góc nhìn | Câu hỏi cần trả lời | Điều dễ bị nhầm |
|---|---|---|
| Chi phí vòng đời | tổ chức phải bỏ những nguồn lực nào để đạt và duy trì cùng kết quả trong kỳ xét? | giá mua hoặc phí thuê bao được coi là toàn bộ chi phí |
| Thời gian tạo giá trị | từ mốc chung đến khi nào có bằng chứng về một kết quả có ích đã định nghĩa? | ngày demo, hoàn thành mã hoặc go-live được coi là giá trị đã hiện thực hóa |
| Khả năng mở rộng | khi phạm vi hoặc nhu cầu tăng, điều gì phải thay và với chi phí, thời gian, chất lượng nào? | chỉ đếm máy chủ hoặc số tài khoản tối đa |

Ba góc nhìn có quan hệ. Mở rộng có thể làm đổi bậc phí, công sức hỗ trợ và thời điểm lợi ích. Làm sớm một phần có thể tạo giá trị trước nhưng tăng chi phí vận hành song song. Bổ sung năng lực dự phòng có thể làm chi phí ban đầu cao hơn, trong khi giảm công việc nâng cấp sau này.

Đánh giá không phải tìm một lựa chọn thắng mọi mặt bằng mọi giá. Cần chỉ ra phương án nào tốt hơn theo từng điều kiện, phần đánh đổi và điều gì cần được xác minh trước khi quyết định.

## 3. Chốt nhu cầu và cùng phạm vi trước khi tính

### 3.1. Tình huống nền tảng: tiếp nhận và định tuyến phiếu

Dữ kiện giả lập của bài:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng phiếu thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn tiền lẻ để phiếu sai trở thành hợp lệ. Chọn cấp chưa đồng nghĩa phê duyệt cuối cùng, gán một cá nhân hoặc thanh toán.

Bài đề xuất trạng thái chứng từ chưa biết là cần xác minh và chưa chọn cấp. `FULL` nghĩa đã xác minh đủ, không chỉ có tệp tải lên. Cách xử lý dữ liệu thiếu này cần được chuyên gia xác nhận khi dùng thực tế.

Mọi phương án được so phải có đường thực hiện đúng các điều kiện trên. Phương án rẻ hoặc nhanh nhưng bỏ qua tiền/chứng từ không được dùng một lợi thế khác để bù. Nếu một hướng chỉ đáp ứng phạm vi hẹp, ghi phạm vi đó trước khi so, không đặt cạnh một gói đầy đủ rồi gọi là rẻ hơn.

### 3.2. Hai phương án dùng cho tính toán

Để so sánh, giả lập hai **gói giải pháp cho phiếu**, không phải hai CRM hay ba hồ sơ nhà cung cấp:

- **Gói A:** cấu hình và bổ sung một số thành phần vào hệ thống hiện có.
- **Gói B:** xây hoặc tích hợp thành phần quản lý quyết định/quy trình có phạm vi phù hợp, đi cùng chuyển đổi và vận hành.

Tên gọi chỉ mô tả cơ chế. Bài không mặc định A đơn giản, B hiện đại, hay cả hai đã được chứng minh khả thi. Các bảng chi phí giả định cả hai có thể được hoàn thiện để đáp ứng cùng phạm vi cơ sở; việc kiểm chứng khả năng và điều kiện vẫn phải thực hiện trước lựa chọn thật.

Gói phải gồm con người, quy trình, dữ liệu, công cụ và quản trị. Logic quyết định tốt không tự tạo đủ chứng từ hoặc người xử lý; các phần đó cần nằm trong kế hoạch vận hành tương ứng.

### 3.3. Phiếu giả định chung cho phép so

| Thành phần | Giả định học tập dùng chung |
|---|---|
| Mốc bắt đầu | t0 là lúc bắt đầu cùng phạm vi kế hoạch đã được cho phép |
| Kỳ phân tích | 36 tháng tính từ cùng t0, gồm cả thời gian chuẩn bị |
| Mức sử dụng cơ sở | 50 tài khoản sử dụng, 2000 phiếu mỗi tháng ở trạng thái ổn định |
| Phạm vi | tiếp nhận, chứng từ, chọn cấp, hàng đợi, dấu vết và báo cáo cần thiết |
| Đơn vị chi phí | triệu đồng, cùng mặt bằng giá quy ước tại t0 |
| Giá và thời điểm | không giả định lạm phát, tỷ giá hoặc chiết khấu trong ví dụ cộng chi phí |
| Chi phí nội bộ | quy đổi giờ/ngày công tăng thêm theo đơn giá thống nhất, có nguồn để kiểm tra |
| Cuối kỳ | có kịch bản kết thúc/chuyển giao ở tháng 36 để nhìn chi phí thoát |
| Phần ngoài phạm vi | giá trị lợi ích bằng tiền, thuế và biến động tài chính chưa được mô hình hóa |

Số tài khoản chưa nói số người dùng đồng thời, tải giờ cao điểm hay số tệp đính kèm. Cần thêm các dữ kiện đó cho bài toán mở rộng. Không suy chúng từ khối lượng trung bình tháng.

Giả định 36 tháng từ t0 khác với “36 tháng vận hành sau go-live”. Nếu dùng cách thứ hai, phương án triển khai chậm sẽ có ngày kết thúc khác và chưa phản ánh cùng cửa sổ ra quyết định. Chọn cách nào cũng được khi có lý do, nhưng phải nói rõ và bổ sung góc nhìn về thời điểm tạo giá trị.

## 4. Lập chi phí vòng đời trên cùng cơ sở

### 4.1. Nhóm chi phí cần xem

| Giai đoạn | Khoản có thể phát sinh | Câu hỏi để không bỏ sót |
|---|---|---|
| Chuẩn bị | khảo sát, làm rõ quy tắc, đánh giá lựa chọn | phần nào là công việc tăng thêm của từng phương án? |
| Thiết lập | cấu hình/xây dựng, tích hợp, hạ tầng, kiểm thử | giá chào đã gồm môi trường và mọi kênh chưa? |
| Dữ liệu | làm sạch, ánh xạ, chuyển đổi, đối soát | lịch sử có đủ, trạng thái và đơn vị có giữ nghĩa không? |
| Chuyển tiếp | đào tạo, hỗ trợ ban đầu, chạy song song | còn phải trả hoặc duy trì giải pháp cũ bao lâu? |
| Vận hành | thuê bao, hạ tầng, lưu trữ, giám sát, hỗ trợ | phí theo tài khoản, giao dịch, dữ liệu hay bậc năng lực? |
| Nhân lực nội bộ | quản trị, xác minh, hỗ trợ và đối soát tăng thêm | ai làm, có lấy mất năng lực của công việc khác không? |
| Thay đổi | cập nhật quy tắc, nâng cấp, hồi quy, đổi nguồn | thay ngưỡng có phụ thuộc người/nhà cung cấp nào? |
| Gián đoạn/phục hồi | công sức khắc phục và tổn thất được mô hình hóa | có căn cứ để tính xác suất/tác động chưa? |
| Kết thúc/chuyển khỏi | xuất dữ liệu, chuyển đổi, đối soát, kết thúc hợp đồng | có giữ được lịch sử và quy tắc áp dụng không? |

Không phải khoản nào cũng có giá trị dương ở mọi phương án. Ghi rõ “không phát sinh theo giả định X” khác với ô trống chưa được khảo sát. Phí xuất dữ liệu bằng không cũng chưa bảo đảm dữ liệu xuất ra đủ nghĩa và dùng được ở hệ thống mới.

Tài liệu về tổng chi phí sở hữu của GOV.UK nhấn mạnh chi phí trực tiếp và gián tiếp trong vòng đời, đồng thời đặt chi phí trong một đánh giá phương án rộng hơn về mức đáp ứng và hỗ trợ. Bài dùng nguyên tắc đó làm tham khảo phương pháp, không coi hướng dẫn của khu vực công Anh là quy định cho tổ chức khác. Xem [GOV.UK — Total Cost of Ownership: things to consider](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/78970/Total-Cost-of-Ownership-things-to-consider-v1.pdf).

### 4.2. Giữ nguồn gốc và loại chi phí

Mỗi khoản nên có:

```text
costId, phương án và phiên bản:
phạm vi công việc, khối lượng và đơn giá:
đơn vị tiền, mặt bằng giá và thời điểm phát sinh:
một lần / định kỳ / theo mức dùng / bậc thang:
chi tiền / công sức nội bộ quy đổi / loại khác:
nguồn ước lượng, ngày và người xác nhận:
đã gồm trong khoản nào khác chưa:
khoảng ước lượng, điều kiện và phần chưa có dữ kiện:
```

Công sức nội bộ quy đổi không tự là khoản tiền ngân hàng sẽ chi thêm. Có thể cần báo cả tổng nguồn lực kinh tế và dòng chi tiền. Không cộng một chi phí cơ hội vào tổng rồi lại tính toàn bộ thời gian đó như một khoản mất doanh thu nếu chúng phản ánh cùng nguồn lực.

Chi phí đã phát sinh, không thể thay đổi theo lựa chọn, nên được nhận diện riêng. Nó có thể quan trọng để giải thích tổng chương trình, nhưng không nên làm phương án tương lai trông kém hơn chỉ để bảo vệ khoản đã chi. Với chi phí chung, nêu rõ đã loại khỏi chênh lệch hay phân bổ cùng cách; không để mất các chi phí khác nhau giữa phương án.

### 4.3. Công thức đơn giản và điều nó chưa làm

Trong ví dụ không chiết khấu:

```text
Chi phí trong kỳ = chuẩn bị/thiết lập + chuyển tiếp
                 + tổng chi phí vận hành theo từng kỳ
                 + công sức nội bộ tăng thêm
                 + thay đổi trong phạm vi
                 + kết thúc/chuyển giao theo kịch bản
```

Không trừ lợi ích dự kiến vào số này rồi vẫn gọi là tổng chi phí. Nếu có giá trị thu hồi hoặc khoản hoàn lại, ghi riêng và tránh đếm đôi. Nếu muốn so giá trị ròng hoặc hoàn vốn, cần mô hình lợi ích, thời điểm và phương pháp tài chính tương ứng.

Khi dòng tiền ở các thời điểm cách xa nhau, có thể cần quy về hiện tại theo chính sách phân tích đã được xác nhận:

```text
PV_cost = Σ [C_t / (1 + r)^t]
```

Cần cùng đơn vị kỳ của `t` và lãi suất `r`, cùng quy ước đầu/cuối kỳ, và tính nhất quán giữa giá danh nghĩa/thực. Bài không chọn tỷ lệ chiết khấu cho tổ chức và không dùng một mức tham khảo để tạo kết luận tài chính giả. Ví dụ dưới chỉ cộng các khoản ở cùng mặt bằng giá để minh họa phạm vi và đánh đổi.

## 5. Ví dụ chi phí vòng đời: giá đầu thấp có thể đổi kết luận về sau

### 5.1. Bảng chi phí giả lập 36 tháng

Đơn vị tất cả là triệu đồng. Năm 1 = tháng 1–12, năm 2 = tháng 13–24, năm 3 = tháng 25–36. Các khoản định kỳ là tổng trong từng đoạn lịch từ t0, đã phản ánh thời gian bắt đầu theo kế hoạch của mỗi gói, không mặc nhiên là cùng số tháng sau go-live.

| Khoản | A | B | Ghi chú phạm vi |
|---|---:|---:|---|
| Thiết lập, tích hợp, dữ liệu, đào tạo và công sức triển khai ban đầu | 300 | 480 | nhóm khoản một lần, cùng mức bao phủ cơ sở |
| Vận hành song song/chuyển tiếp tăng thêm | 24 | 48 | chưa nằm trong phí giải pháp mới hoặc công sức ban đầu |
| Vận hành bên ngoài năm 1 | 180 | 120 | thuê bao/hạ tầng/hỗ trợ trong phạm vi |
| Vận hành bên ngoài năm 2 | 200 | 132 | giả định giá và mức dùng đã nêu |
| Vận hành bên ngoài năm 3 | 220 | 144 | không gồm khoản mở rộng ở kịch bản tăng trưởng |
| Công sức vận hành nội bộ năm 1 | 72 | 60 | phần tăng thêm, không gồm người đã tính vào triển khai |
| Công sức vận hành nội bộ năm 2 | 84 | 66 | cùng cách quy đổi |
| Công sức vận hành nội bộ năm 3 | 96 | 72 | cùng cách quy đổi |
| Thay đổi/bảo trì tăng thêm năm 1 | 40 | 30 | không tính lặp công việc đã nằm trong hỗ trợ |
| Thay đổi/bảo trì tăng thêm năm 2 | 50 | 35 | phạm vi thay đổi giả lập tương đương |
| Thay đổi/bảo trì tăng thêm năm 3 | 60 | 40 | cùng giả định phạm vi |
| Xuất/chuyển dữ liệu, đối soát và kết thúc ở tháng 36 | 90 | 50 | kịch bản thoát giả lập, không phải đã có báo giá |
| **Tổng** | **1416** | **1277** | không chiết khấu, chưa tính lợi ích bằng tiền |

Cách kiểm tra tổng:

```text
A = 300 + 24 + (180+200+220) + (72+84+96) + (40+50+60) + 90
  = 1416

B = 480 + 48 + (120+132+144) + (60+66+72) + (30+35+40) + 50
  = 1277
```

Theo bộ số này, A cần ít hơn 180 triệu cho nhóm thiết lập ban đầu, và ít hơn 204 triệu nếu tính cả khoản chuyển tiếp một lần. Nhưng toàn kỳ 36 tháng có kịch bản thoát, B thấp hơn 139 triệu. Chưa thể chọn B chỉ từ chênh lệch đó vì còn thời gian tạo giá trị, năng lực, bất định và khả năng đáp ứng.

### 5.2. Thấy tác động của kỳ hạn

| Mốc chi phí lũy kế của kế hoạch | A | B | So sánh theo bảng số |
|---|---:|---:|---|
| Nhóm khoản một lần đầu kỳ | 324 | 528 | A thấp hơn 204 |
| Hết năm 1 | 616 | 738 | A thấp hơn 122 |
| Hết năm 2 | 950 | 971 | A thấp hơn 21 |
| Hết tháng 36, có kết thúc/chuyển giao | 1416 | 1277 | B thấp hơn 139 |

Các mốc năm 1/2 là chi phí lũy kế trong kế hoạch tiếp tục 36 tháng, không phải tổng vòng đời của một phương án dừng ngay ở mốc đó. Nếu thực sự muốn dừng sau 12 hoặc 24 tháng, cần tính lại nghĩa vụ hợp đồng, xuất dữ liệu và chi phí thoát tại mốc mới. Không lấy tổng lũy kế làm tổng chi phí của một kịch bản kết thúc khác.

Chênh lệch lũy kế đổi dấu chưa phải thời điểm hoàn vốn của B. Hoàn vốn cần xác định dòng lợi ích và dòng tiền phù hợp, không chỉ so hai đường chi phí. Bài không nội suy tháng giao nhau từ số liệu theo năm khi chưa biết lịch chi cụ thể.

### 5.3. Phần chưa biết phải hiển thị cạnh tổng

Ví dụ, nếu chi phí chuyển dữ liệu chưa được thử hoặc chưa có báo giá, giữ một khoảng cùng căn cứ, không ghi 90 như chắc chắn. Nếu phạm vi bảo trì chưa rõ, ghi việc cần làm rõ và dùng kịch bản.

Để kiểm tra kết luận B thấp hơn 139 có vững không, hỏi: khoản nào có thể thay đổi đủ lớn để đảo chiều? Nếu có chi phí riêng của B chưa được tính thêm trên 139 triệu, thứ tự tổng có thể khác, khi các khoản khác giữ nguyên. Điều đó là một câu hỏi phân tích biên, không phải cho phép thêm tùy ý một khoản để đổi kết luận.

Báo tổng, từng nhóm chi, giả định và khoảng quan trọng. Không dùng hai số tròn đẹp để che việc một bên mới chỉ có giá license còn bên kia đã gồm tích hợp và vận hành.

## 6. So sánh thời gian tạo giá trị bằng một mốc chung

### 6.1. Định nghĩa trước khi điền lịch

“Thời gian tạo giá trị” trong bài là khoảng từ t0 tới mốc có bằng chứng về một kết quả có ích đã định nghĩa. Đây là quy ước phân tích cần thống nhất, không phải một công thức duy nhất cho mọi tổ chức.

Một chuỗi mốc có thể là:

```text
sẵn sàng kỹ thuật → sẵn sàng dữ liệu và người dùng → dùng trong phạm vi thử
→ có bằng chứng kết quả đầu tiên → đạt mức bao phủ mục tiêu → duy trì kết quả
```

Các mốc không tương đương:

| Mốc | Nó có thể chứng minh | Điều chưa tự chứng minh |
|---|---|---|
| Demo/POC | một phần ý tưởng hoặc cơ chế thực hiện được trong điều kiện thử | người dùng thực tế đã nhận lợi ích |
| Go-live | phiên bản đã được đưa vào môi trường sử dụng | đủ dữ liệu, áp dụng đúng, có khối lượng sử dụng thực |
| Kết quả đầu tiên | một nhóm hoặc hành trình có kết quả hữu ích theo tiêu chí đã chốt | toàn phạm vi đạt mục tiêu hoặc kết quả bền vững |
| Mức bao phủ mục tiêu | phần người/hồ sơ được xác định đã sử dụng và có bằng chứng | chi phí/hiệu quả được duy trì khi tăng trưởng tiếp |
| Giá trị bền vững | kết quả giữ trong khoảng theo dõi và điều kiện được xác định | mọi thay đổi tương lai đều không cần điều chỉnh |

Nếu người dùng chưa được đào tạo hoặc danh mục người nhận chưa hoàn chỉnh, phần mềm chạy sớm vẫn có thể chưa tạo được hành trình sử dụng đúng. Lịch phải chứa các phụ thuộc nghiệp vụ, dữ liệu và quyết định, không chỉ việc lập trình.

### 6.2. Phát biểu giá trị đầu tiên có thể kiểm tra

Ví dụ tiêu chí học tập đề xuất cho một đơn vị pilot:

- có thể xử lý cùng tập nhiệm vụ đã xác định, theo đúng tiền → chứng từ → cấp;
- người dùng thực hiện được công việc với cơ chế hỗ trợ được công bố;
- những phiếu đủ điều kiện được định tuyến tới đúng cấp, còn phiếu bị chặn có hành động phù hợp;
- có log cấp lần đầu và mốc chờ đủ để đối soát;
- người sở hữu xác nhận kết quả hữu ích trong phạm vi đơn vị, qua một khoảng theo dõi đã thống nhất.

Đây là **giá trị đầu tiên của năng lực xử lý và nhìn được kết quả**, chưa phải tuyên bố giảm chờ hay tiết kiệm tiền. Nếu mục tiêu giá trị được chọn là “giảm tỷ lệ sai cấp” hoặc “giảm chờ”, phải có đường cơ sở, tiêu chí mức thay đổi và thiết kế đánh giá phù hợp. Thời điểm xác nhận có thể muộn hơn.

Không tính “đã thu đủ log” thành đã đạt lợi ích giảm chờ nếu người quyết định đang hỏi về hiệu suất. Có thể ghi đó là mốc tạo năng lực đo để phân biệt với mốc giá trị hiệu suất.

IIBA mô tả đo hiệu suất giải pháp là xác định phép đo rồi dùng dữ liệu để đánh giá hiệu quả so với giá trị mang lại. Cách tiếp cận này đòi hỏi bằng chứng sau sử dụng, thay vì chỉ dựa vào việc hoàn tất xây dựng. Xem [IIBA — Measure Solution Performance](https://www.iiba.org/contentassets/4d27c079bbe0422899ef646c6945c48f/all-task-cards-solution-evaluation.pdf).

### 6.3. Lịch giả lập trên cùng phạm vi kết quả

Giả định A/B cùng đánh giá một đơn vị pilot, cùng nhóm nhiệm vụ và cùng tiêu chí kết quả đầu tiên ở mục 6.2. Đặt cùng một cửa sổ thu bằng chứng bốn tuần sau khi pilot bắt đầu. Bảng là kế hoạch giả lập, không phải kết quả đã xảy ra.

| Mốc kể từ t0 | A | B | Điều cần xác minh |
|---|---|---|---|
| Sẵn sàng kỹ thuật cho pilot | tuần 10 | tuần 20 | kết quả ca bắt buộc, môi trường và tích hợp |
| Bắt đầu dùng tại đơn vị pilot | tuần 12 | tuần 24 | dữ liệu, người dùng, quyền và hỗ trợ sẵn sàng |
| Dự kiến chốt bằng chứng kết quả đầu tiên | tuần 16 | tuần 28 | bốn tuần dữ liệu đủ nghĩa và được đối soát |
| Đạt mức bao phủ mục tiêu toàn phạm vi | chưa có căn cứ ước lượng | chưa có căn cứ ước lượng | kế hoạch mở rộng, năng lực và chuyển tiếp |
| Xác nhận cải thiện chờ/sai cấp bền vững | chưa có dữ liệu | chưa có dữ liệu | đường cơ sở, khoảng theo dõi, cơ cấu tập phiếu |

Theo giả định, A có thể chốt bằng chứng kết quả đầu tiên sớm hơn B 12 tuần. Điều đó không chứng minh A tạo nhiều giá trị hơn trong cả vòng đời. Cũng không chứng minh A sẽ đạt bao phủ toàn phạm vi sớm hơn nếu kiến trúc hoặc quy trình mở rộng có điểm nghẽn.

Nếu A chỉ thử một đơn vị còn B đưa vào sử dụng mười đơn vị, hai mốc không cùng quy mô và không nên gọi A tạo giá trị nhanh hơn chỉ từ ngày. Cần so cùng mốc chuẩn hoặc trình bày cả thời gian và mức bao phủ.

### 6.4. Phụ thuộc và bất định của lịch

Mỗi mốc cần có dữ kiện hỗ trợ:

| Phụ thuộc | Nếu chậm, có thể tác động |
|---|---|
| Xác nhận quy tắc và trạng thái chứng từ | logic và ca chuẩn chưa được chốt |
| Chất lượng dữ liệu/lịch sử | chuyển dữ liệu hoặc báo cáo chưa dùng được |
| Giao diện hệ thống nguồn | phát triển xong nhưng chưa thực hiện toàn luồng |
| Phân công người dùng/người xử lý | không có ai nhận việc hoặc xác minh |
| Điều kiện hợp đồng và môi trường | chưa thể triển khai hoặc dùng thành phần |
| Thu dữ liệu pilot | chưa đủ bằng chứng để chốt mốc giá trị |
| Khả năng hỗ trợ vận hành | pilot dùng được khi có người hỗ trợ đặc biệt, chưa mở rộng được |

Dùng khoảng sớm/cơ sở/muộn khi có căn cứ, ghi điều kiện làm lịch chuyển giữa các kịch bản. Không cộng mọi ngày việc vào một tổng nếu các việc có thể song song; cũng không bỏ các việc phụ thuộc nối tiếp. Nhờ người thực hiện xác nhận công việc, nguồn lực và quan hệ trước khi chốt kế hoạch.

Nếu cùng một đội dữ liệu phải làm cho A/B, xem đây là các phương án thay thế hay làm song song. Ước lượng hai phương án đều được hưởng toàn bộ cùng nguồn lực đồng thời có thể không thực hiện được.

### 6.5. Giá trị sớm và chi phí chậm trễ

Có thể phân tích phần giá trị chưa nhận được do một mốc bị chậm, nhưng cần mô hình lợi ích có căn cứ. Không tự lấy 12 tuần chênh lệch ở bảng rồi nhân một doanh thu toàn công ty để gọi là thiệt hại.

Nếu nhóm có giá trị lợi ích ròng theo kỳ đã xác nhận, gắn lợi ích với mức sử dụng thực tế, tiến độ bao phủ và chi phí đi cùng. Giữ riêng lợi ích giảm sai/giảm chờ chưa quy đổi được thành tiền. Không trừ cùng một khoản lợi ích vào chi phí vòng đời rồi tính lại ở giá trị ròng lần thứ hai.

Với dữ kiện hiện có, kết luận chỉ là lịch dự kiến cho cùng mốc A sớm hơn trong kịch bản. Phần lợi ích bằng tiền, hoàn vốn và mức cải thiện vận hành vẫn chưa xác định.

## 7. Đánh giá khả năng mở rộng theo nhiều chiều

### 7.1. Mở rộng cái gì?

| Chiều mở rộng | Dữ liệu cần biết | Giới hạn có thể phát sinh |
|---|---|---|
| Khối lượng | phiếu/giao dịch, bản tin, kích thước tệp | tốc độ xử lý, phí giao dịch và độ dài hàng đợi |
| Đồng thời/đỉnh tải | số người thao tác cùng lúc, yêu cầu trong giờ cao điểm | độ trễ, giới hạn kết nối, nghẽn hệ thống nguồn |
| Dữ liệu/lịch sử | số năm, dung lượng, truy vấn đối soát | lưu trữ, chỉ mục, thời gian xuất/khôi phục |
| Đơn vị/người dùng | tài khoản, vai trò, bộ phận, địa điểm | phí theo bậc, phân quyền, đào tạo và hỗ trợ |
| Độ phức tạp | loại phiếu, chính sách, ngoại lệ, nguồn mới | công sức cấu hình, phiên bản và hồi quy |
| Vận hành con người | xác minh, duyệt, hỗ trợ, đối soát | số người, chuyên môn và khả năng tiếp nhận tải |
| Quản trị | số người sửa quy tắc, số thay đổi, chủ sở hữu | phê duyệt, xung đột cấu hình và truy vết |
| Khả năng rời giải pháp | dữ liệu, hợp đồng, kỹ năng và phụ thuộc | chi phí chuyển đổi, thời gian gián đoạn |

Một giới hạn là 150 tài khoản không nói 150 người dùng đồng thời. 2000 phiếu/tháng không cho biết tải đỉnh vào cuối kỳ. Tải API xử lý nhanh cũng không đo tốc độ chuyên gia xác minh chứng từ.

Khả năng mở rộng không nhất thiết là không giới hạn. Một phương án có thể đáp ứng tốt một phạm vi được xác định nhưng phải thay cấu hình, gói phí, hạ tầng hoặc tổ chức khi vượt ngưỡng. Cần biết ngưỡng và đường nâng cấp, thay vì chỉ hỏi “có scale không?”.

### 7.2. Lập kịch bản nhu cầu chung

Các mức sau là giả định quy hoạch, chưa phải lưu lượng thật hoặc kết quả kiểm thử:

| Kịch bản | Tài khoản | Phiếu/tháng | Tải đỉnh yêu cầu kỹ thuật giả lập | Điều cần đo thêm |
|---|---:|---:|---:|---|
| Cơ sở | 50 | 2000 | 5 yêu cầu/giây | kích thước bản tin, tác vụ, đồng thời và thời lượng đỉnh |
| Tăng trưởng | 150 | 8000 | 20 yêu cầu/giây | hỗn hợp truy vấn/ghi, tệp, nguồn phụ thuộc |
| Bất thường | chưa chốt | vượt kịch bản tăng trưởng | chưa đủ dữ liệu | mức dồn hàng, thời gian khôi phục và cách ưu tiên |

Một phiếu có thể phát sinh nhiều yêu cầu kỹ thuật, nên không tự chia số phiếu tháng để ra yêu cầu/giây. Các số đỉnh trong bảng là đầu vào kịch bản riêng cần được xác minh từ hành vi hoặc mô hình tải.

Dùng cùng kịch bản cho A/B. Nếu B được thử dữ liệu nhỏ còn A phải chịu lịch sử ba năm và truy vấn báo cáo nặng, kết quả không cùng điều kiện. Cần ghi môi trường, nguồn mô phỏng, cấu hình và giới hạn của từng thử nghiệm.

### 7.3. Tiêu chí chất lượng đi cùng tải

Ví dụ tiêu chí thử tải **đề xuất cho bài học**, chưa phải yêu cầu thực tế:

- ở hỗn hợp tải đã xác định, phân vị 95 của thời gian đáp ứng kỹ thuật không quá 2 giây;
- tỷ lệ lỗi kỹ thuật không quá 0.5% trong cửa sổ đo đã chốt;
- không mất bản ghi, không xử lý lặp bản gửi lại và không chọn sai cấp do cơ chế thử;
- theo dõi được mức sử dụng tài nguyên, hàng đợi kỹ thuật và thời gian thoát tải dồn;
- khi nguồn phụ thuộc chậm hoặc lỗi, hệ thống không định tuyến mặc định một phiếu chưa đủ dữ liệu.

Hai chỉ tiêu số chỉ là minh họa cách đặc tả. Dự án thật phải xác nhận ngưỡng, cửa sổ đo, định nghĩa lỗi và mức chấp nhận. Không coi 2 giây là thời gian chờ của người duyệt; nó là độ trễ kỹ thuật trong phép thử đã mô tả.

Trước thử cần kế hoạch năng lực và tải thực tế, gồm mức bình thường, tăng trưởng và đỉnh. GOV.UK cũng khuyến nghị dùng quy hoạch năng lực, kiểm thử tải và ghi mức tải/cách hệ thống hỏng để đánh giá giới hạn. Xem [GOV.UK — Test your service’s performance](https://www.gov.uk/service-manual/technology/test-your-services-performance).

Tài liệu này là tham khảo kỹ thuật. Không suy rằng tất cả phương án phải dùng một kiến trúc cụ thể hoặc chạy thử phá tải trên môi trường sản xuất.

### 7.4. Giữ đúng quy tắc khi mở rộng

Bộ ca chức năng phải còn đúng trong môi trường/tải cần xét:

| Ca | Kết quả cần giữ |
|---|---|
| tiền `12500000.50`, chứng từ đủ | sai tiền, chưa chọn cấp; không làm tròn |
| tiền `-100`, chứng từ thiếu | xử lý sai tiền trước, chưa chọn cấp |
| tiền `12000000`, thiếu chứng từ | trả bổ sung trước, cấp rỗng |
| tiền `19999999`, đủ chứng từ | trưởng bộ phận |
| tiền `20000000`, đủ chứng từ | giám đốc |
| tiền `20000001`, đủ chứng từ | giám đốc |
| chứng từ chưa biết | cần xác minh theo đề xuất đã xác nhận, chưa chọn cấp |

Đừng gộp một lần sai nghiệp vụ bắt buộc vào tỷ lệ lỗi kỹ thuật rồi cho phép vì còn dưới 0.5%. Tiêu chí nghiệp vụ phải được xem riêng. Cache, thử lại hoặc nhiều máy xử lý không được làm rò rỉ cấp từ phiếu trước, dùng bản quy tắc khác hoặc tạo tác vụ duyệt lặp.

### 7.5. Điểm nghẽn con người và quy trình

Ví dụ giả lập riêng để hiểu năng lực: trong một khoảng đỉnh có 80 hồ sơ cần xác minh mỗi giờ. Bốn người có năng lực bền vững 15 hồ sơ/giờ/người trong cùng loại hồ sơ thì tổng là 60 hồ sơ/giờ. Nếu không có cách phân tải hoặc năng lực bổ sung, phần tồn tăng khoảng 20 hồ sơ mỗi giờ trong khoảng đó, chưa kể công việc khác.

Phép tính đơn giản này giả định cùng độ phức tạp, đủ thời gian làm liên tục và không có công việc sửa lại; không dự báo chính xác thời gian chờ. Nó cho thấy tăng số máy chưa đủ nếu điểm nghẽn là xác minh. Cần dữ liệu thực về hỗn hợp hồ sơ, năng lực, lịch làm và thời gian gián đoạn.

Không tăng tải xử lý bằng cách bỏ kiểm tra chứng từ hoặc đổi ngưỡng chính sách khi chưa có thẩm quyền. Có thể khảo sát hướng bổ sung năng lực, cải thiện dữ liệu, giảm làm lại hoặc hỗ trợ kiểm tra, nhưng phải giữ điều kiện đúng.

## 8. Gắn mở rộng với chi phí và lịch tạo giá trị

### 8.1. Chi phí thường không tăng tuyến tính

Cần hỏi mức phí theo tài khoản được cấp hay người hoạt động, theo giao dịch nhận hay giao dịch thành công, theo dữ liệu gốc hay cả bản sao. Có thể có bậc gói tối thiểu, phí vượt ngưỡng, tích hợp mới và chi phí đào tạo một đơn vị mới.

Đường mở rộng cũng có thể cần:

- nâng gói sử dụng hoặc thêm hạ tầng;
- đổi cơ chế lưu trữ/truy vấn;
- chuyển dữ liệu và vận hành song song lần nữa;
- tăng đội hỗ trợ, người xử lý và quản trị;
- sửa hợp đồng hệ thống nguồn;
- thêm ca hồi quy và theo dõi phiên bản.

Không suy phí tăng gấp bốn chỉ vì phiếu tăng gấp bốn. Cũng không suy phí bằng không vì công cụ quảng cáo số tài khoản “không giới hạn”. Có thể vẫn có giới hạn tài nguyên, băng thông, kỹ năng hoặc công sức nội bộ.

### 8.2. Kịch bản tăng trưởng về cuối kỳ

Xét kịch bản giả lập riêng trên bảng chi phí 36 tháng: từ đầu năm 2, nhu cầu đạt mức tăng trưởng. Giả định các khoản dưới đây là **chi phí tăng thêm ròng**, chưa nằm trong bảng cơ sở; việc triển khai chuyển đổi đã bao gồm công việc liên quan để tránh cộng hai lần.

| Khoản tăng thêm | A | B |
|---|---:|---:|
| Phí và vận hành tăng thêm năm 2 | 60 | 25 |
| Phí và vận hành tăng thêm năm 3 | 60 | 25 |
| Nâng cấp/chuyển đổi một lần trong năm 2 | 150 | 40 |
| Tổng tăng thêm | 270 | 90 |

```text
A tăng trưởng = 1416 + 60 + 60 + 150 = 1686 triệu
B tăng trưởng = 1277 + 25 + 25 + 40 = 1367 triệu
```

Theo giả định này, chênh lệch tổng là 319 triệu, B thấp hơn. Đây là mô hình chi phí kịch bản, không chứng minh B đã đạt tải 20 yêu cầu/giây hoặc A bắt buộc phải nâng cấp đúng giá đó. Các khoản cần báo giá/ước lượng và kiểm tra năng lực trước khi dùng thực tế.

Bảng vẫn dùng cùng t0, cùng 36 tháng và cùng kịch bản kết thúc. Nếu mở rộng làm thay chi phí thoát hoặc độ lớn dữ liệu, phải cập nhật cả khoản cuối kỳ; ví dụ đang giả định khoản thoát cơ sở đã đủ cho dữ liệu tăng. Đây là giả định cần xác minh, không phải điều luôn đúng.

### 8.3. Một khoản nâng cấp có thể làm lùi mốc giá trị

Nếu mở rộng yêu cầu thay cơ chế trong lúc đang đưa người dùng vào, lịch tạo giá trị có thể bị gián đoạn. Cần biết có thể nâng từng phần không, cần dừng bao lâu, xử lý phiếu đang chờ thế nào và ai hỗ trợ.

Không phải phương án chi phí thấp nhất ở quy mô cơ sở sẽ giữ lợi thế khi tăng trưởng; cũng không cần chọn gói lớn nhất ngay để đề phòng mọi thứ. So chi phí trì hoãn mua năng lực với chi phí thay đổi khi cần, mức chắc chắn của tăng trưởng và giá trị có thể tạo trong thời gian đó.

### 8.4. So sánh tổng hợp mà không gộp thành một nhãn thắng

| Góc nhìn | A theo dữ liệu giả lập | B theo dữ liệu giả lập | Giới hạn kết luận |
|---|---|---|---|
| Nhóm chi phí một lần | 324 | 528 | chưa nói về dòng chi theo từng tháng |
| Chi phí 36 tháng cơ sở | 1416 | 1277 | cùng phạm vi và giả định, chưa tính giá trị bằng tiền |
| Kết quả đầu tiên dự kiến | tuần 16 | tuần 28 | cùng đơn vị pilot, chưa phải cải thiện bền vững |
| Chi phí kịch bản tăng trưởng | 1686 | 1367 | khoản tăng thêm và khả năng thực hiện cần xác minh |
| Đáp ứng tải/kỹ năng mở rộng | chưa có kết quả thực | chưa có kết quả thực | không chấm là đã đạt chỉ từ chi phí thấp hơn |
| Toàn phạm vi tạo giá trị bền vững | chưa xác định | chưa xác định | cần kế hoạch và dữ liệu vận hành |

A có lợi thế về nguồn lực ban đầu và lịch kết quả đầu tiên trong kịch bản. B có tổng chi phí thấp hơn trong hai kịch bản đã tính. Chưa có dữ kiện để chốt một gói thắng chung; cần xem khả năng đáp ứng, mức chắc chắn và giá trị thực của chênh lệch thời gian theo mục tiêu tổ chức.

## 9. Đo giá trị sau sử dụng để kiểm tra các giả định

### 9.1. Giữ cùng định nghĩa thời gian chờ

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt chỉ bắt đầu khi phiếu đã hợp lệ và đủ chứng từ. Một phiếu đang chờ bổ sung chưa có cùng trạng thái hàng đợi với phiếu đã chuyển đến người duyệt. Nếu cần đo toàn thời gian từ gửi đến hoàn tất, định nghĩa một chỉ số khác và giữ các mốc thành phần.

Hai ca giả lập, cùng ngày và múi giờ:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Mốc báo cáo | Kết quả có thể tính |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | 11:00 | chờ đã kết thúc `30` phút |
| W2 | 08:10 | chưa bắt đầu, trạng thái mở đã xác nhận | 11:00 | tuổi mở `170` phút; chờ đã kết thúc chưa có |

Không đưa W2 bằng 0 vào trung bình chờ đã kết thúc. Cũng không đưa tuổi mở 170 vào cùng chỉ số đó như thể hồ sơ đã bắt đầu xử lý. Nếu thiếu timestamp nhưng trạng thái cũng không đáng tin, ghi chưa xác định, không tự coi là đang mở.

Khi so A/B hoặc trước/sau, giữ ý nghĩa timestamp. Thời điểm người dùng mở một màn hình, thời điểm bấm nhận việc và thời điểm phê duyệt xong có thể khác nhau. Đầu mối vận hành phải xác nhận mốc nào tương ứng “bắt đầu xử lý”.

### 9.2. Tỷ lệ sai cấp lần đầu

Định nghĩa đề xuất:

```text
Số phiếu hợp lệ, đủ chứng từ bị định tuyến sai ngay lần đầu
/ số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Tập đo vận hành giả lập riêng có bốn phiếu đủ điều kiện, một phiếu đúng `20000000` bị đưa đến trưởng bộ phận. Tỷ lệ sai cấp là `1 / 4 = 25%`. Sửa lại cấp sau đó không xóa dấu vết lần đầu.

Một phiếu `12000000` thiếu chứng từ vẫn bị chọn cấp là vi phạm tiếp nhận khác. Theo dõi riêng và xử lý nguyên nhân; không thêm vào mẫu số bốn phiếu đủ điều kiện để làm tỷ lệ thành `1/5`. Phiếu tiền lẻ cũng chưa đủ điều kiện để chọn cấp.

Nếu cấp thực tế lần đầu thiếu log, chưa được coi là đúng. Báo số phiếu chưa xác định và độ bao phủ. Nếu mẫu số bằng không, báo chưa có dữ liệu đo, không công bố `0%`.

### 9.3. Theo dõi ba góc nhìn cùng nhau

Sau mỗi mốc, có thể đối soát:

| Câu hỏi | Bằng chứng cần thu |
|---|---|
| Chi phí có bám giả định không? | khối lượng, đơn giá, hóa đơn/giờ công và phát sinh theo nhóm |
| Giá trị đầu tiên đã được xác nhận chưa? | người dùng, phạm vi sử dụng, ca bắt buộc, log và kết luận có thời điểm |
| Mức bao phủ tăng tới đâu? | số đơn vị/người/hồ sơ so với phạm vi mục tiêu |
| Chờ và sai cấp thay đổi thế nào? | cùng định nghĩa, đường cơ sở, hồ sơ mở/thiếu log và cơ cấu tập |
| Tăng trưởng có làm đổi chi phí/chất lượng không? | tải đỉnh, dung lượng, phí bậc, lỗi, hỗ trợ và tồn việc |
| Giả định nào không còn đúng? | chênh lệch, nguyên nhân có bằng chứng và phương án điều chỉnh |

Không lấy một mức thuê bao thấp để che công sức đối soát thủ công tăng cao. Không gọi việc đưa thêm tài khoản vào hệ thống là giá trị đã hiện thực hóa nếu họ chưa thực hiện được công việc cần thiết. Cũng không kết luận nguyên nhân cải thiện chỉ từ một chỉ số: lưu lượng, nhân lực, lịch làm và chất lượng đầu vào có thể đã đổi.

Bài chưa có đường cơ sở hoặc dữ liệu sau thay đổi, nên chưa tuyên bố giảm chờ, sai cấp hay chi phí thực tế theo phần trăm. Các số 25%, 30 phút và 170 phút là ví dụ định nghĩa trên tập dữ liệu riêng, không phải số liệu để cộng vào tổng chi phí hoặc điểm phương án.

## 10. Kiểm tra độ nhạy trước khi khuyến nghị

### 10.1. Chọn giả định có thể đảo kết luận

Ưu tiên xem:

- kỳ sử dụng thực tế và chi phí thoát tại kỳ đó;
- lượng tài khoản, phiếu, tệp và số lần gọi API;
- bậc phí, điều kiện tăng giá và phần chưa có báo giá;
- công sức vận hành nội bộ và số thay đổi quy tắc;
- thời điểm dữ liệu, người dùng và hệ thống phụ thuộc sẵn sàng;
- quy mô pilot và lộ trình bao phủ;
- giới hạn cần nâng cấp, chi phí và thời gian nâng;
- giá trị kinh tế của việc có kết quả sớm nếu đã có mô hình đáng tin.

Không cần tạo hàng chục kịch bản không có lý do. Nêu giả định nào có mức thiếu chắc chắn lớn hoặc ảnh hưởng quyết định mạnh, nguồn nào cần xác minh và phạm vi hợp lý của nó.

### 10.2. Một khoản chưa biết có thể xóa lợi thế chi phí

Theo bảng cơ sở, A = 1416, B = 1277 triệu. Xét một khoản công việc riêng của B chưa được tính, gọi là x, có phạm vi rõ và không trùng các khoản cũ:

```text
B mới = 1277 + x
Điểm bằng A: 1277 + x = 1416
⇒ x = 139 triệu
```

Nếu khoảng có căn cứ của x là 0–200 triệu, B có thể ở 1277–1477 triệu. Chưa thể khẳng định B chắc chắn rẻ hơn A trong khoảng đó. Cần làm rõ công việc và ước lượng, hoặc báo kết luận nhạy với x.

Đây là phân tích biên giả lập, không phải bằng chứng có một khoản thật bị bỏ sót. Nếu x là công việc cả hai đều phải làm, phải tính cho cả hai đúng phạm vi; nếu nó đã nằm trong 480 triệu của B thì cộng lại là đếm đôi. Kiểm tra nguồn gốc khoản trước khi đổi kết luận.

### 10.3. Tạo kịch bản kết hợp có quan hệ hợp lý

Ví dụ cơ sở giả định A có kết quả đầu tiên tuần 16, B tuần 28. Nếu một phụ thuộc chung bị chậm, cần xem cả hai bị ảnh hưởng thế nào; không chỉ làm chậm một bên để giữ lựa chọn mong muốn.

Có thể mô tả một kịch bản A chậm thêm 8 tuần, thành tuần 24, nếu xác minh dữ liệu của A bị kéo dài. Khi đó A vẫn sớm hơn B cơ sở 4 tuần. Nếu đồng thời B có cách rút 6 tuần đã được chứng minh, thành tuần 22, thứ tự thời gian có thể đổi. Hai thay đổi cần dữ kiện, nguồn lực và đánh giá chi phí đi cùng; không tự coi các mốc này là xác suất hoặc cam kết mới.

Một sự chậm có thể kéo dài vận hành song song, hỗ trợ và chi phí giải pháp cũ. Cập nhật cả dòng chi phí liên quan, không chỉ cột thời gian. Một cách rút lịch có thể cần tăng nhân lực và làm phát sinh chi phí; nêu đánh đổi đó.

### 10.4. Kết luận không ổn định là thông tin hữu ích

Nếu tổng chi phí đổi hạng trong khoảng hợp lý của một khoản chưa chắc, cần làm rõ khoản đó. Nếu kết luận thời gian chỉ tốt khi dữ liệu sẵn có đúng hạn, ưu tiên xác minh dữ liệu. Nếu mở rộng chỉ là lời tuyên bố, chọn thử năng lực và chi phí ở kịch bản nhu cầu trước khi chấm là đã đạt.

Có thể kết luận:

- A có lợi thế thời gian trong kịch bản cơ sở, nhưng phụ thuộc dữ liệu chưa chốt;
- B có lợi thế chi phí 36 tháng trong phạm vi đã tính, nhưng lợi thế có thể mất nếu khoản x vượt 139 triệu;
- chưa có bằng chứng để xếp khả năng mở rộng thực tế của A/B;
- cần thêm các bằng chứng cụ thể trước lựa chọn toàn phạm vi.

Không buộc phải ra một thứ hạng duy nhất nếu khác biệt nhỏ hơn độ thiếu chắc chắn. Nếu dùng mô hình đa tiêu chí để tổng hợp ba góc nhìn, cần điều kiện loại, thang giá trị, trọng số có căn cứ và độ nhạy riêng; không cộng trực tiếp triệu đồng, tuần và yêu cầu/giây.

## 11. Các tình huống độc lập làm lộ chi phí và giới hạn mở rộng

### 11.1. Fit-Gap hai phương án CRM

Bài Fit-Gap dùng hai CRM giả lập `CRM_A`, `CRM_B`, độc lập với gói A/B của phiếu. Khi so CRM:

- giữ cùng nhu cầu và tập yêu cầu, nguồn bằng chứng và phiên bản sản phẩm;
- ghi khả năng có sẵn, cấu hình, cần mở rộng hoặc chưa biết;
- đưa công sức lấp gap vào chi phí vòng đời và lịch tạo giá trị;
- xét người dùng, dữ liệu lịch sử, kênh tương tác và phạm vi đơn vị khi mở rộng;
- giữ chi phí chuyển dữ liệu và rời giải pháp, không chỉ phí người dùng.

Một phương án có phí đầu thấp nhưng phải mở rộng nhiều để lấp gap có thể tạo kết quả muộn hơn. Một phương án có nhiều khả năng sẵn có chưa chắc tạo giá trị nếu dữ liệu khách hàng chưa được làm sạch hoặc người dùng chưa nhận cách làm mới. `UNKNOWN` là cần bằng chứng, không tự là đã đáp ứng hoặc đã có gap.

Bài không cung cấp báo giá hoặc tính năng của CRM thực tế. Không dùng tổng 1416/1277 triệu hoặc lịch tuần 16/28 của gói phiếu để điền vào CRM_A/CRM_B.

### 11.2. Ba hồ sơ nhà cung cấp

Dùng ba hồ sơ khác với bài CRM: NCC_1, NCC_2, NCC_3. Giả định NCC_1 và NCC_3 đã chứng minh đủ điều kiện; NCC_2 chưa chứng minh đủ. Loại NCC_2 trước khi chấm chi phí, thời gian hoặc năng lực trong vòng hiện tại.

Không cho báo giá thấp hoặc demo nhanh bù điều kiện chưa chứng minh. Không gán điểm 0 rồi đưa hồ sơ chưa được chấm vào xếp hạng. Nếu được phép bổ sung, giữ trạng thái và bằng chứng còn thiếu, để người có quyền xác nhận điều kiện trước khi đưa vào chấm.

Với các hồ sơ đủ điều kiện, yêu cầu phân tích cùng phạm vi vòng đời, mốc giá trị và kịch bản tăng trưởng. Ghi những điều chỉ là cam kết, những điều đã thử và phần phụ thuộc vào khách hàng. Một giới hạn hợp đồng hoặc phí xuất dữ liệu có thể là tác động lớn dù không xuất hiện trên trang giá cơ bản.

### 11.3. Hoàn tiền: mở rộng không chỉ là xử lý nhanh

Dữ kiện giả lập riêng: đơn `900000` đồng có hai lần hoàn gốc R1 `300000`, R2 `200000`; R2 gửi lại cùng mã. Giả định hai lần gốc đã ghi nhận thành công, không có khoản khác trong phạm vi. Số dư sau hai lần là `400000`; bản gửi lại không tạo khoản hoàn thứ ba.

Một phép thử mở rộng cần kiểm tra cả tốc độ và đúng dữ liệu. Nếu nhiều luồng xử lý nhận bản R2 gần đồng thời, cơ chế phải bảo đảm kết quả phù hợp hợp đồng không xử lý lặp. Một biểu thức trả cờ “trùng” với lịch sử đã điền sẵn chưa chứng minh cách ghi nhận khóa và cập nhật trạng thái có tính nguyên tử ở hệ thống thực thi.

Chi phí vòng đời có thể gồm đối soát, xử lý lỗi, hỗ trợ, log, lưu lịch sử và phục hồi. Nguồn lịch sử chưa tải không phải danh sách rỗng đã xác nhận; dùng nó như rỗng có thể cho hoàn lặp. Kiểm tra số giao dịch, mã yêu cầu và trạng thái, không chỉ số dư cuối. Hai yêu cầu có số tiền bằng nhau cũng chưa tự là trùng.

Không lấy ngưỡng 20 triệu của phiếu làm điều kiện hoàn tiền vì dữ kiện không cung cấp chính sách đó. Không thực hiện hoàn thật để chứng minh một phép tính; ví dụ chỉ thiết kế tiêu chí thử trong phạm vi phù hợp.

### 11.4. API giao hàng: chi phí đối soát và khôi phục

Đối soát theo cặp mã vận đơn–mã sự kiện. Giả định minh họa: WB001 có nguồn kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ 1, 2, 3; hệ thống nhận E1, E3, bản E3 gửi lại rồi E2.

Khi đánh giá mở rộng:

- E3 gửi lại không tăng số sự kiện duy nhất hoặc tạo tác động lần hai;
- E2 chưa nhận sau E3 có thể đến muộn; giữ phần chưa đủ để đối soát;
- khi E2 đến, khép khoảng trống và dùng thứ tự nghiệp vụ theo hợp đồng, không chọn trạng thái chỉ từ dòng nhận cuối;
- muốn nghi thất lạc cần nguồn kỳ vọng, mốc chờ và cơ chế truy vấn/phát lại đã thống nhất;
- cùng mã nhưng nội dung khác cần xử lý xung đột, không mặc định là trùng an toàn.

Chi phí cần xem gồm lưu và truy vấn lịch sử, giữ bản chờ, phát lại, đối soát nguồn, quản lý bản lỗi và người vận hành. Tải trung bình có thể thấp nhưng một đợt phát lại hoặc nguồn ngừng rồi gửi dồn tạo đỉnh lớn. Thử với kịch bản đó trước khi khẳng định khả năng mở rộng, đồng thời giữ tiêu chí không mất/không lặp hành động.

Một sự kiện chưa đến hoàn toàn không phải bản ghi có `eventId = null`. Bản tin thiếu mã là lỗi hợp đồng dữ liệu khác. Phân biệt chúng giúp ước lượng đúng công việc khôi phục thay vì chỉ tăng máy chủ.

## 12. Hồ sơ so sánh để người có quyền quyết định

### 12.1. Những phần cần giữ cạnh bảng tổng

```text
Mục tiêu, phạm vi và điều kiện bắt buộc:
Phương án/phiên bản và phần cấu thành:
Mốc t0, kỳ phân tích, mức sử dụng và tiền tệ:
Bảng chi phí:
  khoản, khối lượng, đơn giá, lịch, loại chi, nguồn và khoảng.
Mốc tạo giá trị:
  cùng kết quả/cùng quy mô, tiêu chí bằng chứng, lịch và phụ thuộc.
Khả năng mở rộng:
  chiều tăng, tải cơ sở/đỉnh/tăng trưởng, tiêu chí và kết quả thử.
Chuyển tiếp, hồ sơ đang mở, lịch sử và chi phí kết thúc:
Kịch bản và độ nhạy:
Phần chưa có bằng chứng, người xác minh và cách kiểm tra:
Đánh đổi, kết luận có giới hạn và khuyến nghị:
Người rà soát, người quyết định và phạm vi quyền:
Kế hoạch đo sau thay đổi và điều kiện xem lại:
```

Giữ số liệu gốc và phép tính trung gian. Nếu thay kỳ phân tích hoặc mức tăng trưởng, tạo phiên bản kịch bản và cập nhật mọi khoản liên quan. Không đổi một cột trong tổng rồi để lịch tạo giá trị và chi phí chuyển tiếp ở giả định cũ.

### 12.2. Vai trò xác nhận

| Vai trò đề xuất | Phạm vi cần xác nhận |
|---|---|
| Chủ nhu cầu/quy trình | giá trị, phạm vi, điều kiện bắt buộc và mốc nghiệp vụ |
| BA | khung so cùng cơ sở, truy vết, giả định, chênh lệch và giới hạn |
| Đội triển khai/tích hợp | công việc, lịch, phụ thuộc và khả năng thực hiện |
| Chủ dữ liệu | chất lượng, chuyển đổi, lịch sử và cách đối soát |
| Vận hành/người xử lý | nguồn lực, hỗ trợ, hàng đợi và khả năng tiếp nhận tăng trưởng |
| Đầu mối chi phí/tài chính theo phân công | đơn giá, loại chi, quy ước kỳ và phương pháp quy đổi |
| Người kiểm tra năng lực | tải, chất lượng, môi trường, cấu hình và bằng chứng thử |
| Người có quyền lựa chọn/phê duyệt | đánh đổi chấp nhận được và điều kiện đi tiếp trong phạm vi được giao |

Cấp duyệt một phiếu không tự là người có quyền chọn phương án hoặc đổi ngưỡng. Chủ hệ thống không tự có quyền bỏ điều kiện chứng từ để giảm chi phí. Phân tích làm rõ lựa chọn, không tạo quyền mới.

### 12.3. Khuyến nghị theo điều kiện

Ví dụ cách viết dựa trên dữ liệu học tập:

> A có kế hoạch tạo kết quả đầu tiên sớm hơn 12 tuần và cần nguồn lực một lần thấp hơn trong kịch bản cơ sở. B có chi phí 36 tháng thấp hơn 139 triệu, hoặc 319 triệu trong kịch bản tăng trưởng đã nêu. Chưa có bằng chứng tải và mức bao phủ toàn phạm vi; cần xác minh các khoản chưa chắc, nguồn dữ liệu, lịch phụ thuộc và khả năng mở rộng trước lựa chọn cuối.

Câu này không chọn thay người có quyền và không hứa kết quả. Nó chỉ ra phần người quyết định cần cân nhắc. Nếu họ cần khuyến nghị một hướng, BA phải bổ sung tiêu chí ưu tiên, giá trị của chênh lệch lịch và bằng chứng còn thiếu, thay vì coi ba chỉ tiêu là tự quy đổi được.

## 13. Bài tập

### Bài 1 — Kiểm tra cùng phạm vi chi phí

Một người so A chỉ bằng 300 triệu thiết lập với B 480 triệu rồi kết luận A rẻ hơn. Bài khác lấy A có cả công sức nội bộ, nhưng B chỉ tính phí nền tảng.

1. chỉ ra phần thông tin còn thiếu hoặc cách so chưa công bằng;
2. liệt kê ít nhất sáu nhóm chi phí vòng đời;
3. giải thích chi tiền và công sức nội bộ quy đổi khác nhau thế nào;
4. nêu vì sao chi phí đã chi không tự là lý do tiếp tục một phương án tương lai.

### Bài 2 — Tính chi phí cơ sở và tăng trưởng

Dùng bảng số ở mục 5 và 8:

1. tính tổng 36 tháng của A/B;
2. tính chênh lệch nhóm khoản một lần, lũy kế cuối năm 2 và tổng cuối kỳ;
3. tính tổng trong kịch bản tăng trưởng;
4. nêu vì sao lũy kế 24 tháng chưa là tổng chi phí một phương án dừng ở tháng 24;
5. với khoản riêng B chưa tính là x, tìm giá trị x làm hai tổng cơ sở bằng nhau.

Không gọi điểm bằng tổng chi phí là thời điểm hoàn vốn.

### Bài 3 — Định nghĩa thời gian tạo giá trị

Theo lịch giả lập, A kỹ thuật sẵn sàng tuần 10, pilot tuần 12, dự kiến chốt kết quả đầu tiên tuần 16; B lần lượt tuần 20, 24, 28.

1. chọn mốc so phù hợp và tính chênh lệch;
2. giải thích bằng chứng cần có cho “kết quả đầu tiên”;
3. nêu ba phụ thuộc có thể làm chậm mốc dù phần mềm đã chạy;
4. có được khẳng định A hoàn vốn sớm hơn hoặc đã giảm chờ không;
5. nếu A chỉ pilot một đơn vị còn B bao phủ mười đơn vị, phải điều chỉnh so sánh thế nào?

### Bài 4 — Kiểm tra khả năng mở rộng

Dùng kịch bản tăng trưởng 150 tài khoản, 8000 phiếu/tháng, tải đỉnh 20 yêu cầu/giây.

1. nêu thông tin còn cần trước khi thử tải;
2. phân biệt số tài khoản, người đồng thời, phiếu/tháng và yêu cầu/giây;
3. lập bộ ca chức năng phải giữ ở tải tăng, có tiền lẻ, thiếu chứng từ và đúng 20 triệu;
4. nếu 80 hồ sơ/giờ cần xác minh, bốn người mỗi người 15 hồ sơ/giờ có đủ không;
5. giải thích vì sao tăng máy chủ chưa giải quyết toàn bộ vấn đề.

### Bài 5 — Đo và giữ các tình huống độc lập

1. Tính W1/W2 và tỷ lệ sai cấp của tập riêng bốn phiếu đủ điều kiện, một phiếu sai lần đầu. Theo dõi phiếu thiếu chứng từ bị chọn cấp như thế nào?
2. Đơn `900000`, hoàn R1 `300000`, R2 `200000`, R2 gửi lại: số dư đúng và hai tiêu chí mở rộng ngoài tốc độ là gì?
3. Với API nhận E1, E3, E3, E2 cho WB001, cần thử điều gì về trùng, đến muộn và nghi thất lạc?
4. Vì sao không lấy bảng chi phí A/B để điền hai CRM và không cho NCC_2 chưa chứng minh đủ điều kiện vào chấm vì rẻ?

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

300/480 chỉ là nhóm thiết lập, chưa là chi phí vòng đời. Cần cùng phạm vi và kỳ, xem dữ liệu, tích hợp, chuyển tiếp, vận hành, nội bộ, thay đổi và kết thúc. Không để một bên có toàn bộ công sức còn bên kia chỉ có license/phí nền tảng.

Chi tiền là dòng thanh toán theo lịch; công sức quy đổi phản ánh nguồn lực tổ chức sử dụng và có thể không thành khoản tiền chi thêm. Báo loại và tránh tính trùng cùng công việc. Chi phí đã phát sinh không thể đổi theo lựa chọn nên cần nhận diện riêng; quyết định tới trước phải xét chi phí/giá trị tương lai có thể thay đổi và các nghĩa vụ còn lại.

### Đáp án Bài 2

A cơ sở = `1416` triệu, B = `1277` triệu. Nhóm một lần A `324`, B `528`, A thấp hơn `204`. Cuối năm 2, A `950`, B `971`, A thấp hơn `21`. Hết tháng 36 có kịch bản kết thúc, B thấp hơn `139`.

Kịch bản tăng trưởng: A `1416 + 270 = 1686`; B `1277 + 90 = 1367`; B thấp hơn `319` triệu. Đây là kết quả theo giả định, chưa chứng minh khả năng đáp ứng tải.

Dừng ở tháng 24 có thể làm đổi nghĩa vụ, chi phí xuất/chuyển và kết thúc; phải tính kịch bản mới. Khoản x riêng của B làm hai tổng cơ sở bằng nhau ở `x = 139` triệu. Bằng nhau về tổng chi phí không phải hoàn vốn và chưa gồm lợi ích/thời điểm dòng tiền.

### Đáp án Bài 3

Nếu cùng tiêu chí, cùng một đơn vị pilot và cùng bốn tuần thu bằng chứng, so tuần 16 với 28: A sớm hơn 12 tuần theo kế hoạch. Kỹ thuật sẵn sàng tuần 10/20 chưa phải mốc giá trị đã xác nhận.

Bằng chứng gồm thực hiện được nhiệm vụ đúng điều kiện, người dùng sử dụng, trạng thái/cấp đúng, dữ liệu đo đủ nghĩa và xác nhận trong phạm vi. Dữ liệu, tích hợp nguồn, phân công/quyền, đào tạo hoặc hỗ trợ có thể chậm dù mã chạy.

Chưa có dòng lợi ích bằng tiền, đường cơ sở hoặc kết quả sau thay đổi nên chưa nói hoàn vốn sớm hay giảm chờ. Nếu quy mô khác nhau, so cùng một mốc chuẩn về phạm vi hoặc trình bày cả lịch và mức bao phủ; không lấy một đơn vị với mười đơn vị làm hai mốc tương đương.

### Đáp án Bài 4

Cần hỗn hợp thao tác, mức đồng thời, kích thước tệp/bản tin, dữ liệu lịch sử, thời lượng đỉnh, nguồn phụ thuộc, môi trường, cấu hình, mốc đo và tiêu chí chất lượng. Tài khoản là số người được cấp/được tính phí theo hợp đồng; đồng thời là số đang hoạt động cùng lúc. Một phiếu có thể tạo nhiều yêu cầu, nên không đổi trực tiếp phiếu tháng thành yêu cầu/giây.

Ở tải tăng vẫn phải chặn tiền lẻ/không dương trước, thiếu chứng từ trả bổ sung không chọn cấp, `19999999` đủ đến trưởng bộ phận, `20000000` và `20000001` đủ đến giám đốc. Không dùng tỷ lệ lỗi kỹ thuật cho phép để bù sai quy tắc bắt buộc.

Bốn người × 15 = 60 hồ sơ/giờ, thấp hơn 80; phần tồn có thể tăng khoảng 20 hồ sơ/giờ trong khoảng đó theo giả định đơn giản. Tăng hạ tầng chưa tạo thêm năng lực xác minh, phân công và hỗ trợ. Cần kiểm tra điểm nghẽn với dữ liệu thực và giữ quy tắc.

### Đáp án Bài 5

W1 chờ đã kết thúc `30` phút. W2 có tuổi hàng đợi mở `170` phút tại 11:00; chờ đã kết thúc chưa xác định. Tỷ lệ sai cấp của tập riêng là `1/4 = 25%`. Phiếu thiếu chứng từ bị chọn cấp là vi phạm tiếp nhận riêng, không đổi mẫu số thành 5.

Số dư hoàn sau hai lần gốc là `400000`, bản R2 gửi lại giữ nguyên. Cần kiểm tra không tạo giao dịch/tác động lặp và giữ lịch sử/khóa/trạng thái đúng khi nhiều luồng hoặc lỗi; không chỉ thông lượng.

API cần khóa theo cặp mã vận đơn–mã sự kiện, E3 lặp không xử lý lần hai, E2 đến muộn khép khoảng trống theo thứ tự nghiệp vụ. Nghi thất lạc cần nguồn kỳ vọng và mốc chờ đã thống nhất; không kết luận chỉ từ việc E3 tới trước E2. Thử phát lại và tải dồn nếu chúng quan trọng trong kịch bản.

Gói phiếu A/B, hai CRM và ba hồ sơ nhà cung cấp là các tập khác nhau, không chuyển số liệu/bằng chứng tùy ý. NCC_2 chưa chứng minh đủ bị loại trước khi chấm trong vòng hiện tại, giá thấp không bù điều kiện. Nếu được phép bổ sung, phải xác minh điều kiện và có người có quyền chấp nhận trước khi đưa vào đánh giá.

## 15. Những lỗi làm so sánh thiếu căn cứ

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ so giá mua/thuê bao | bỏ chi phí dùng, đổi và rời giải pháp | lập vòng đời cùng kỳ/phạm vi |
| Trộn chi tiền với nguồn lực quy đổi không giải thích | ngân sách và tổng nguồn lực bị hiểu sai | ghi loại, lịch và cách quy đổi |
| Cộng hai lần hỗ trợ/nội bộ/chuyển tiếp | tổng bị phóng đại | truy từng khoản tới công việc và nguồn |
| Lấy lũy kế làm chi phí dừng sớm | bỏ nghĩa vụ và chi phí thoát mới | lập kịch bản kết thúc tại mốc tương ứng |
| Gọi giao nhau chi phí là hoàn vốn | thiếu lợi ích và dòng tiền | dùng thuật ngữ đúng và mô hình phù hợp |
| Go-live bằng giá trị | chưa có bằng chứng người dùng/kết quả | định nghĩa mốc, quy mô và tiêu chí |
| So mốc giá trị khác phạm vi | phương án nhỏ trông nhanh hơn giả tạo | cùng mốc hoặc trình bày mức bao phủ |
| Số tài khoản bằng khả năng chịu tải | không biết đồng thời và tải đỉnh | đặc tả kịch bản tải và chất lượng |
| Chỉ tăng hạ tầng | nghẽn xác minh/quản trị vẫn còn | xét con người, dữ liệu và quy trình |
| Mở rộng bằng cách bỏ quy tắc | tăng thông lượng nhưng xử lý sai | giữ ca bắt buộc ở mọi kịch bản |
| Tổng đẹp che khoản chưa chắc | thứ hạng thiếu ổn định | báo khoảng, giả định và độ nhạy |
| Dùng bảng đánh giá như bằng chứng đã đạt | lựa chọn vượt quá dữ kiện | giữ kết luận có giới hạn và việc xác minh |

Một so sánh dùng được nối chi phí với phạm vi công việc, nối thời gian với kết quả có bằng chứng và nối mở rộng với nhu cầu cùng chất lượng phải giữ. Người quyết định cần thấy rõ đánh đổi và phần chưa biết, thay vì chỉ một phương án được gọi là rẻ, nhanh hoặc lớn hơn.