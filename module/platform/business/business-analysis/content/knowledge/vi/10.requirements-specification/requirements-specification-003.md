# Tách yêu cầu ghép, từ ngữ mơ hồ và giả định chưa được xác nhận

Một câu dài có thể chứa kiểm tra đầu vào, quy tắc chọn cấp, gửi thông báo và tính báo cáo. Một câu ngắn như “hệ thống xử lý đúng và nhanh” lại có thể thiếu gần như mọi điều kiện cần kiểm chứng. Viết rõ yêu cầu không chỉ là rút ngắn câu: BA cần tách những nghĩa khác nhau, giữ các quan hệ bắt buộc và đưa phần chưa có căn cứ ra thành câu hỏi.

Bài học thuộc chương **Viết và đặc tả yêu cầu** của module **BUSINESS_ANALYSIS**. Các kỹ năng này giúp lời khảo sát trở thành đặc tả nhất quán với BPMN, DMN, Fit–Gap và dữ liệu. Yêu cầu rõ cũng tạo căn cứ cho nghiệm thu, đối soát SQL, lựa chọn nhà cung cấp, phân định trách nhiệm hệ thống và đánh giá kết quả sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phát hiện một câu chứa nhiều hành vi, quyết định hoặc đối tượng khác nhau.
- Tách yêu cầu theo kết quả kiểm chứng mà vẫn giữ điều kiện và thứ tự.
- Thay từ ngữ mơ hồ bằng thông tin có căn cứ hoặc câu hỏi cần xác nhận.
- Nhận diện giả định đang được viết như sự thật.
- Đối chiếu bản trước–sau để không làm mất nghĩa, thêm chính sách hoặc mở rộng phạm vi.

## 2. Phân biệt ba loại lỗi

| Loại | Dấu hiệu | Ví dụ | Cách xử lý chính |
|---|---|---|---|
| Yêu cầu ghép | Nhiều hành vi có điều kiện, người sở hữu hoặc bằng chứng khác nhau trong một câu. | “Kiểm tra hồ sơ, chọn cấp, gửi email và báo cáo mọi sai lệch.” | Tách thành các yêu cầu liên kết, ghi rõ phụ thuộc. |
| Từ ngữ mơ hồ | Có nhiều cách hiểu hoặc chưa có tiêu chí đánh giá. | “hợp lệ”, “nhanh”, “đầy đủ”, “thông thường”, “đúng người”. | Làm rõ nghĩa, phạm vi, điều kiện và phép đo theo nguồn. |
| Giả định chưa xác nhận | Một điều chưa có căn cứ được dùng làm tiền đề chắc chắn. | “Mỗi lần tải tệp nghĩa là đủ chứng từ”, “dữ liệu đã có mọi thời điểm”. | Ghi giả định, tác động, cách kiểm tra và người xác nhận. |

Một câu có thể mắc cả ba lỗi. Không giải quyết được chúng chỉ bằng thay “nên” thành “phải” hoặc chia thành nhiều dòng. Câu được chia ngắn nhưng thiếu điều kiện vẫn có thể được triển khai sai.

### 2.1. Đừng coi mọi chữ “và” là dấu hiệu phải tách

“Số tiền hợp lệ **và** đủ chứng từ” là tổ hợp điều kiện quyết định một hành vi. Nếu tách thành “có tiền hợp lệ thì chọn cấp” và “có chứng từ thì chọn cấp”, nghĩa đã thay đổi.

Một yêu cầu có thể cần nói cả hành vi cùng điều không được phát sinh để kiểm chứng đầy đủ kết quả. Ví dụ trả lại phiếu thiếu chứng từ đi cùng việc chưa chọn cấp. Hai phần đó liên quan trực tiếp; có thể biểu diễn bằng một yêu cầu với tiêu chí con thay vì tạo những câu độc lập khó hiểu.

## 3. Tách theo kết quả và trách nhiệm, không theo số từ

Trước khi tách, đánh dấu:

- Đối tượng: phiếu, lượt, yêu cầu hoàn hay sự kiện nào?
- Điều kiện hoặc kích hoạt: khi nào hành vi áp dụng?
- Hành vi và kết quả: cần làm gì, thay trạng thái nào?
- Vai trò hoặc hệ thống: ai thực hiện, ai xác nhận?
- Ngoại lệ và điều chưa được làm: khi thiếu điều kiện thì sao?
- Bằng chứng: quan sát gì để biết yêu cầu đã được đáp ứng?

Nếu các phần có thể được quyết định, triển khai hoặc nghiệm thu khác nhau, thường nên tách chúng. Nếu chỉ là nhiều thông tin cùng cần để định nghĩa một điều kiện, cần giữ quan hệ logic rõ ràng.

### 3.1. Ví dụ tách một câu ghép

Câu ban đầu:

> Khi nhận phiếu, hệ thống kiểm tra tiền và hồ sơ, chọn người duyệt, gửi email và cập nhật báo cáo nhanh chóng.

Các nhóm nghĩa cần làm rõ:

| Nhóm | Phần có thể đặc tả | Điều chưa được tự điền |
|---|---|---|
| Tiếp nhận | Điều kiện số tiền, phản hồi khi không hợp lệ. | Cách diễn giải đầu vào số nếu chưa có quy ước. |
| Chứng từ | Điều kiện đủ/thiếu, trả lại và trách nhiệm xác nhận. | Danh mục và quyền nếu chưa được cung cấp. |
| Chọn cấp | Điều kiện cho phép chọn và quy tắc ngưỡng. | Chính sách ủy quyền hoặc bước chi khác chưa có. |
| Thông báo | Ai nhận, sự kiện nào, nội dung và kênh nào? | Email mọi trạng thái chưa phải điều đã chấp thuận. |
| Báo cáo | Ai sử dụng, quyết định gì, dữ liệu và định nghĩa nào? | Tên chỉ số, công thức hoặc tần suất nếu chưa rõ. |
| Chất lượng | Thời gian phản hồi, bối cảnh tải và cách đo. | Không tự thay “nhanh” bằng một con số tùy ý. |

Bản viết lại không cần giả vờ mọi nhóm đã đủ đầu vào. Có thể đặc tả phần quy tắc rõ và ghi những yêu cầu khác ở trạng thái dự thảo cùng câu hỏi mở.

### 3.2. Giữ yêu cầu tổng và liên kết phần con

Một yêu cầu tổng có thể nêu mục đích tiếp nhận–định tuyến theo quy tắc. Các yêu cầu con mô tả kiểm tra tiền, chứng từ và chọn cấp, cùng điều kiện áp dụng. Ghi quan hệ để người đọc thấy tổng thể và biết điều gì phụ thuộc điều gì.

Không lặp toàn bộ quy tắc ngưỡng trong mọi câu nếu có thể tham chiếu mã và phiên bản, nhưng cũng không viết câu con trống nghĩa như “xử lý theo R01” mà không biết đối tượng. Mức chi tiết cần phù hợp người sẽ xây dựng hoặc kiểm chứng.

## 4. Xử lý từ mơ hồ bằng câu hỏi và nguồn

### 4.1. Những nhóm từ thường cần làm rõ

| Từ/cụm | Các cách hiểu có thể khác nhau | Thông tin cần xác nhận |
|---|---|---|
| Hợp lệ | Số tiền đúng, hồ sơ đủ hoặc toàn bộ điều kiện duyệt đã đạt. | Đang nói điều kiện nào và tại bước nào? |
| Đúng người | Đúng cấp, một người cụ thể hay người được ủy quyền? | Quy tắc chọn, danh sách trách nhiệm và phạm vi quyền. |
| Đầy đủ | Có tệp, có mọi loại cần thiết hay nội dung đã được xác nhận? | Tiêu chí theo đối tượng, người xác nhận và bằng chứng. |
| Nhanh/kịp thời | Phản hồi giao diện, thời gian xử lý hay chờ trong vận hành? | Mốc đo, phạm vi, điều kiện và mục tiêu được thống nhất. |
| Tất cả/thường/một số | Tập nào, khoảng nào và ngoại lệ gì? | Tổng thể, kỳ và cách xác định đối tượng. |
| Trùng | Cùng thông điệp, cùng yêu cầu hay cùng giao dịch? | Mã định danh, phạm vi duy nhất và kết quả cần giữ. |
| Tự động | Sự kiện nào kích hoạt và có cần người xác nhận không? | Nguồn đầu vào, quyền, điều kiện và ngoại lệ. |
| Cập nhật | Ghi thêm sự kiện, thay trạng thái hay ghi đè lịch sử? | Đối tượng, thời điểm, giá trị và dấu vết. |

Mục tiêu không phải cấm tất cả những từ này. Có thể dùng thuật ngữ đã được định nghĩa và tham chiếu rõ. Vấn đề là để người đọc tự suy nghĩa trong khi nhiều cách hiểu đều có vẻ hợp lý.

### 4.2. Không tạo độ chính xác giả

Nếu người dùng nói “nhanh”, BA cần hiểu nhiệm vụ, thời điểm và ảnh hưởng trước khi đề xuất phép đo. Không tự đặt “trong hai giây” rồi coi yêu cầu đã rõ. Một ngưỡng chất lượng cần điều kiện tải, mốc bắt đầu/kết thúc, phạm vi trường hợp, nguồn đo và người chấp thuận.

Có thể ghi dự thảo: “Thời gian phản hồi kiểm tra đầu vào phải đáp ứng mục tiêu sẽ được chủ kết quả xác nhận; cần làm rõ mốc đo, điều kiện và mức trước khi nghiệm thu chất lượng.” Dòng này giữ việc đang thiếu, chưa phải yêu cầu đủ để cam kết xây dựng hoặc báo đạt.

Tương tự, thay “báo cáo đầy đủ” bằng danh sách trường tự nghĩ ra không làm nhu cầu đúng hơn. Cần biết người sử dụng ra quyết định gì, từ đó xác định thông tin và chất lượng cần có.

### 4.3. Dùng ca phân biệt

Nếu hai cách diễn đạt cho kết quả khác nhau, chọn đầu vào làm lộ khác biệt. “Trên” và “từ” khác ở đúng ngưỡng. “Có tệp” và “đủ chứng từ” khác khi một tệp được tải lên nhưng chưa đáp ứng tiêu chí. “Số tiền hợp lệ” và “đủ điều kiện chọn cấp” khác khi tiền đúng nhưng hồ sơ thiếu.

Một ví dụ không thay thế định nghĩa; nó kiểm tra cách hiểu của định nghĩa. Cần giữ cả quy tắc và các ca liên quan.

## 5. Phát hiện giả định đang ẩn trong đặc tả

Câu yêu cầu có thể mặc định dữ liệu tồn tại, người có quyền, quy trình luôn thuận hoặc hệ thống luôn nhận đúng thứ tự. Đánh dấu các tiền đề cần kiểm tra:

| Giả định ẩn | Hậu quả nếu sai | Việc cần làm |
|---|---|---|
| Có mã liên kết mọi lượt gửi lại. | Không truy được phiếu và phiên bổ sung. | Kiểm tra khóa, mẫu dữ liệu và quy tắc tạo lượt. |
| Tải tệp xong là đủ. | Phiếu chưa đủ điều kiện vào duyệt. | Xác nhận tiêu chí, vai trò và thời điểm đánh dấu đủ. |
| Người ký biên bản có quyền thay chính sách. | Yêu cầu được thực hiện ngoài quyền chấp thuận. | Xác minh đối tượng, phạm vi và căn cứ quyền. |
| Cấp hiện tại là cấp được chọn lần đầu. | Tỷ lệ sai cấp bị tính sai. | Kiểm tra lịch sử định tuyến theo phiếu/lượt. |
| Nhận thông điệp cuối là trạng thái nghiệp vụ mới nhất. | Sai khi sự kiện đến muộn hoặc sai thứ tự. | Làm rõ quy tắc trạng thái và các mốc thời gian. |

Ghi một giả định nên có nội dung, nguồn hoặc lý do tạm dùng, yêu cầu bị ảnh hưởng, người xử lý, cách xác minh và mốc trước quyết định liên quan. “Đã hỏi” chưa phải đã kiểm chứng. Cần câu trả lời có nguồn, đúng phạm vi và cập nhật vào các phần đang sử dụng giả định.

### 5.1. Giữ phần có căn cứ và phần chưa rõ riêng nhau

Có thể tiếp tục soạn ca ngưỡng trong lúc kiểm tra nguồn dữ liệu. Chưa được coi báo cáo đã đủ đầu vào nếu chưa có sự kiện cần đo. Khi bàn giao, nêu phần đang chờ để nhóm thực hiện không biến giả định tạm thời thành hành vi chính thức.

Nếu câu trả lời bác bỏ giả định, cần đánh giá tác động đến quy trình, quy tắc, dữ liệu, ca nghiệm thu và kế hoạch. Không chỉ sửa một ô ghi chú trong khi yêu cầu vẫn giữ cách cũ.

## 6. Ví dụ chuẩn hóa: tiếp nhận và chọn cấp duyệt phiếu chi

### 6.1. Dữ kiện bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có dữ kiện về danh mục chứng từ, ủy quyền, điều kiện ngân sách hoặc toàn bộ luồng chi. Chúng là câu hỏi cần làm rõ nếu liên quan, không được tự thêm để đặc tả trông hoàn chỉnh.

### 6.2. Các yêu cầu hành vi dự thảo

| Mã | Nội dung rõ từ dữ kiện | Điều kiện và quan hệ phải giữ |
|---|---|---|
| R-AMT-01 | Khi tiếp nhận phiếu, kiểm tra số tiền là số nguyên dương theo đơn vị đồng. | Thực hiện trước kiểm tra chứng từ và chọn cấp. |
| R-AMT-02 | Với số tiền không đáp ứng điều kiện, phản hồi không hợp lệ và chưa chọn cấp duyệt. | Không tự làm tròn hoặc đổi dữ liệu để vượt qua điều kiện. Nội dung phản hồi cụ thể cần phù hợp kênh. |
| R-DOC-01 | Chỉ với số tiền hợp lệ mới xét chứng từ; nếu thiếu thì trả lại bổ sung và chưa chọn cấp. | Tiêu chí và quyền xác nhận đủ/thiếu còn phải làm rõ. |
| R-ROUTE-01 | Với số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng, chọn trưởng bộ phận. | Giữ cả hai điều kiện đầu vào, không dùng số tiền một mình. |
| R-ROUTE-02 | Với số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng, chọn giám đốc. | Bao gồm đúng mốc 20 triệu. |

Việc phản hồi đầu vào không hợp lệ là cách đặc tả xử lý phù hợp mục đích; hình thức, trường và thông báo phải được xác nhận theo phạm vi kênh. Không tự suy thêm hệ thống phải có một công nghệ hoặc màn hình duy nhất.

Một yêu cầu tổng có thể liên kết năm mục với luồng: tiếp nhận → tiền → chứng từ → cấp. Nếu tạo ca kiểm thử cho từng mục mà bỏ quan hệ đó, nhóm vẫn có thể cài kiểm tra chứng từ sau khi chọn cấp; cần kiểm chứng cả thứ tự và điều chưa được phát sinh.

### 6.3. Phần chưa đủ căn cứ

| Nội dung | Cách ghi phù hợp |
|---|---|
| Danh mục chứng từ | Câu hỏi theo từng loại phiếu, chủ sở hữu và nguồn xác nhận. |
| Tệp đã tải | Một sự kiện nhận dữ liệu; chưa tự là kết quả hồ sơ đầy đủ. |
| Trạng thái chứng từ chưa biết | Cần quyết định rõ cách xử lý; không mặc định đủ hoặc tự đồng nhất mọi trạng thái với thiếu khi chưa xác nhận. |
| Kênh email | Phương án hoặc nhu cầu cần làm rõ người nhận, sự kiện và nội dung. |
| Mục tiêu tốc độ | Chưa có số chấp thuận; cần bối cảnh và cách đo. |

Bảng giúp người đọc thấy phần đang mở. Nếu điều chưa biết ảnh hưởng hành vi sắp xây, cần xử lý trước bước đó; không dùng câu “theo quy định” để giấu việc chưa có quy định được xác định.

## 7. Đặc tả phép đo mà không gộp thời gian khác nghĩa

Có thể đề xuất định nghĩa để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

“Tính thời gian từ gửi đến xong nhanh chóng” chứa ít nhất hai vấn đề: khoảng đo không rõ và mục tiêu không rõ. Gửi lần đầu–quyết định cuối có thể gồm bổ sung, chờ và xử lý, khác công thức trên. Có thể dùng chỉ số toàn trình với tên và mục đích phù hợp khi đủ dữ liệu, không âm thầm đổi nghĩa chờ duyệt.

Yêu cầu báo cáo cần được tách khỏi yêu cầu ghi nhận dữ liệu, nhưng giữ phụ thuộc. Cần mã phiếu/lượt, nguồn và nghĩa sự kiện, cấp lần đầu, tình trạng đủ tại thời điểm chọn và khả năng xử lý dữ liệu thiếu. Chủ chỉ số xác nhận nghĩa; kỹ thuật/dữ liệu kiểm tra nguồn và cách tính.

Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại và phiếu còn chờ. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Mẫu số bằng 0 thì báo không có tập để tính, không tự là sai cấp 0%.

Nếu thiếu thời điểm bắt đầu xử lý, chưa tính được chờ theo định nghĩa đề xuất. Không thêm công thức chính xác trên giấy rồi mặc định hệ thống đã có nguồn. Chưa có đường cơ sở thì mức giảm cụ thể vẫn là mục tiêu cần căn cứ và quyết định.

## 8. Ví dụ khác: tách yêu cầu hoàn tiền có bản gửi lại

Tình huống độc lập: đơn hàng **900.000 đồng** có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng.

Câu nháp: “Hệ thống tự hoàn đúng, nhanh, không trùng và cập nhật mọi nơi.”

| Phần cần tách/làm rõ | Nội dung có thể xác định hoặc câu hỏi |
|---|---|
| Đối tượng | Phân biệt đơn hàng, yêu cầu hoàn, lần nhận thông điệp và giao dịch hoàn. |
| Quy tắc với bản gửi lại | Nhận lại cùng yêu cầu thứ hai không được tạo thêm một lần hoàn nghiệp vụ. Cách định danh cần xác nhận. |
| Kết quả tiền | Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. |
| Trạng thái và dữ liệu | Cần biết nguồn nào ghi đã hoàn, đang xử lý hoặc thất bại; chưa tự coi đã nhận là đã hoàn. |
| Chất lượng thời gian | “Nhanh” cần mốc, điều kiện và ngưỡng được xác nhận. |
| “Mọi nơi” | Hệ thống, báo cáo hoặc bên nào cần nhận thông tin, với quyền và trách nhiệm nào? |

Không đếm ba lần nhận thành ba giao dịch. Cũng không loại một thông điệp giống số tiền chỉ vì trông trùng; cần quy tắc định danh yêu cầu. Số tiền còn lại chưa phải lợi nhuận vì chưa có chi phí hoặc căn cứ ghi nhận.

## 9. Bài thực hành: sửa một đặc tả chứa nhiều lớp vấn đề

### 9.1. Bản nháp giả lập

Dùng quy tắc mục 6. Toàn bộ đoạn sau được tạo để luyện phát hiện lỗi, không phải yêu cầu đã chấp thuận:

> Khi phiếu hợp lệ, hệ thống kiểm tra nhanh số tiền và hồ sơ đầy đủ rồi tự động chuyển đúng người, gửi email, cập nhật trạng thái và báo cáo cho tất cả mọi người. Phiếu dưới khoảng 20 triệu đến trưởng bộ phận, trên 20 triệu đến giám đốc. Có tệp nghĩa là đủ chứng từ; nếu chưa có thì cứ chọn cấp trước và bổ sung sau. Báo cáo thời gian chờ lấy lúc đóng trừ lúc tạo vì các thời điểm chắc đã có. Mỗi lần sửa phiếu tạo một mã mới để dễ quản lý. BA ký xác nhận toàn bộ vì BA là người viết.

Chưa có nguồn chấp thuận kênh email, người nhận báo cáo, cách tạo mã khi sửa, quyền của BA hoặc định nghĩa thời gian. Chưa có danh mục chứng từ và mục tiêu chất lượng cụ thể.

Các ca đầu vào:

| Ca | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | -500.000 | Đủ |
| C03 | 1.000.000,5 | Đủ |
| C04 | 25.000.000 | Thiếu |
| C05 | 19.999.999 | Đủ |
| C06 | 20.000.000 | Đủ |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị thập phân. C03 không nguyên. Các ca chưa có cấp thực tế hoặc dấu thời gian, chỉ phục vụ kiểm tra hành vi mong đợi.

### 9.2. Yêu cầu thực hành

1. Tách đoạn nháp thành các nhóm hành vi, chất lượng, dữ liệu và quyền.
2. Liệt kê ít nhất sáu từ/cụm mơ hồ cùng câu hỏi làm rõ.
3. Chỉ ra ít nhất bốn giả định hoặc đề nghị chưa được chấp thuận.
4. Viết lại phần tiền–chứng từ–cấp bằng các yêu cầu có mã và điều kiện; giữ thứ tự bắt buộc.
5. Lập sổ câu hỏi cho thông báo, báo cáo, định danh và quyền phê duyệt; ghi tác động, người cần tham gia và mốc.
6. Xác định kết quả C01–C06; nêu điều cần quan sát ngoài thông báo giao diện.
7. Ghi điều kiện để bản đặc tả có thể chuyển sang bước tiếp theo mà không giấu phần chưa rõ.

## 10. Tự đối chiếu

### 10.1. Các lỗi chính

| Nội dung nháp | Vấn đề | Cách xử lý |
|---|---|---|
| “Khi phiếu hợp lệ” rồi mới kiểm tra | Vòng nghĩa chưa rõ: đã hợp lệ theo điều gì? | Dùng kích hoạt tiếp nhận, kiểm tra tiền trước và chỉ định điều kiện từng bước. |
| Kiểm tra, chuyển, email, trạng thái, báo cáo chung câu | Yêu cầu ghép, có nguồn và bằng chứng khác nhau. | Tách nhóm yêu cầu nhưng nối sự kiện và phụ thuộc. |
| “Nhanh”, “đầy đủ”, “đúng người”, “tất cả mọi người” | Chưa có phạm vi hoặc cách đánh giá. | Làm rõ cụ thể theo bảng mục 4; không tự thêm số hoặc người nhận. |
| “Dưới khoảng”, “trên 20 triệu” | “Khoảng” làm ngưỡng mơ hồ; “trên” bỏ đúng 20 triệu. | Dưới 20 triệu và từ 20 triệu sau đủ điều kiện. |
| “Có tệp nghĩa là đủ” | Giả định không có căn cứ. | Làm rõ tiêu chí và quyền xác nhận; tách tải tệp khỏi kết quả kiểm tra. |
| “Chọn cấp trước, bổ sung sau” | Trái quy tắc đã được giao. | Thiếu chứng từ phải trả lại trước chọn cấp. |
| Tạo–đóng gọi là chờ | Khác nghĩa phép đo; còn giả định nguồn đã đủ. | Định nghĩa chỉ số và kiểm tra nguồn theo mục 7. |
| Mỗi lần sửa tạo mã mới | Một lựa chọn dữ liệu chưa được chấp thuận, có thể mất liên kết. | Làm rõ phiếu/lượt/phiên bản, mục đích và nguồn trước chọn cách quản lý. |
| BA ký vì là người viết | Suy thẩm quyền từ trách nhiệm soạn thảo. | Xác minh người được quyền xác nhận nội dung và phê duyệt theo phạm vi. |

Chữ “hệ thống” cũng cần được làm rõ khi có nhiều bên thực hiện. Trong bài đơn giản có thể ghi phạm vi giải pháp chung, nhưng trước phân định trách nhiệm tích hợp phải biết bên nào nhận, kiểm tra, ghi và thông báo.

### 10.2. Bản viết lại phần có đủ căn cứ

Có thể dùng năm yêu cầu R-AMT-01, R-AMT-02, R-DOC-01, R-ROUTE-01 và R-ROUTE-02 ở mục 6.2, cùng tham chiếu nguồn quy tắc. Nếu chọn cách gộp hai nhánh cấp vào một yêu cầu với bảng quyết định cũng phù hợp, miễn vẫn có điều kiện đủ, không chồng lấn và không bỏ ngưỡng.

Yêu cầu thông báo email, mục tiêu thời gian, báo cáo và cơ chế mã phải giữ trạng thái dự thảo hoặc câu hỏi. Có thể xác định nhu cầu phía sau rồi so phương án. Không xóa chúng khỏi kết quả khảo sát chỉ vì chưa rõ, cũng không coi người dùng đã chọn tất cả chi tiết.

### 10.3. Sổ câu hỏi mẫu

| Mã | Câu hỏi và tác động | Người tham gia, mốc và bằng chứng cần có |
|---|---|---|
| Q-DOC | Theo loại phiếu, thế nào là đủ và ai xác nhận? Ảnh hưởng bước kiểm tra, quyền và trạng thái. | Người kiểm tra cùng chủ quy tắc; trước xây phần tự kiểm tra/đánh dấu đủ. Có tiêu chí, ví dụ và phân công được xác nhận. |
| Q-NOTI | Ai cần biết sự kiện nào, để làm gì; email có phải kênh đã quyết định không? | Người dùng, chủ quy trình, hỗ trợ và kỹ thuật; trước chốt hành vi thông báo. Có phạm vi, nội dung, sự kiện và quyền quyết định. |
| Q-METRIC | Đo chờ hay toàn trình, cần dữ liệu gì và đã có nguồn nào? | Chủ chỉ số, dữ liệu, kỹ thuật, vận hành; trước chốt báo cáo. Có nghĩa, công thức, nguồn và giới hạn. |
| Q-ID | Sửa, gửi lại và vào hàng chờ có mã phiếu/lượt/phiên bản ra sao? | Chủ dữ liệu, người dùng và kỹ thuật; trước chốt định danh. Có quan hệ cùng ví dụ truy vết qua các lần. |
| Q-APPROVAL | Ai được xác nhận quy tắc, duyệt yêu cầu và nghiệm thu, với phạm vi nào? | Đầu mối quản trị và chủ nội dung; trước quyết định tương ứng. Có căn cứ quyền, người/vai trò và cách lưu kết quả. |
| Q-TIME | “Nhanh” đang nói về phản hồi nào, bối cảnh và mục tiêu gì? | Người chịu kết quả, người dùng và kỹ thuật; trước cam kết chất lượng. Có mốc, điều kiện và mức được chấp thuận. |

Một người có thể cung cấp thông tin nhưng chưa có quyền chốt câu trả lời. Cần ghi rõ người theo dõi và người quyết định nếu khác nhau. Thời gian đã trôi qua hoặc không có bình luận chưa tự là chấp thuận.

### 10.4. Kết quả các ca

| Ca | Kết quả đúng | Bằng chứng cần kiểm tra |
|---|---|---|
| C01 | Không hợp lệ vì bằng 0; chưa chọn cấp. | Kết quả kiểm tra tiền và chưa có sự kiện định tuyến. |
| C02 | Không hợp lệ vì âm; chưa chọn cấp. | Không chuyển sang định tuyến hoặc tự đổi dấu. |
| C03 | Không hợp lệ vì có phần lẻ; chưa chọn cấp. | Không làm tròn để cho đi tiếp. |
| C04 | Trả lại bổ sung; chưa chọn cấp. | Chưa ghi cấp giám đốc hoặc tạo lượt chờ duyệt dù tiền từ 20 triệu. |
| C05 | Chuyển trưởng bộ phận. | Đúng điều kiện và phía dưới ngưỡng. |
| C06 | Chuyển giám đốc. | Bao gồm đúng mốc 20 triệu, với đủ điều kiện. |

Một thông báo “cần bổ sung” hiển thị đúng chưa đủ nếu bên dưới vẫn tạo hàng chờ giám đốc cho C04. Cần đối chiếu trạng thái, cấp, sự kiện hoặc dữ liệu theo kiến trúc thật. Tương tự, sáu ca mong đợi chưa có cấp thực tế và thời gian nên chưa cho phép tính sai cấp hoặc chờ vận hành.

### 10.5. Điều kiện chuyển bước

Phần sẽ được dùng để xây hoặc kiểm thử phải có hành vi, điều kiện, nguồn và cách kiểm chứng rõ; mâu thuẫn ảnh hưởng trực tiếp phải được xử lý. Những phần còn mở cần được chỉ ra cùng tác động, người xử lý và mốc, để không bị hiểu là đã chấp thuận toàn bộ.

Một bản có thể được xác nhận từng phần nếu cơ chế và người có quyền cho phép, nhưng phải nói phần nào được dùng cho bước nào. Không dùng nhãn chung “đã duyệt” che việc tiêu chí chứng từ hoặc quyền đang chưa rõ. Quy tắc đã có trong bài vẫn phải giữ nguyên khi tiếp tục phần độc lập.

## 11. Áp dụng sang Fit–Gap, nhà cung cấp và API

Trong **Fit–Gap hai CRM**, câu “phương án đáp ứng đầy đủ, dễ dùng và tích hợp tốt” phải tách theo tình huống nghiệp vụ, kiểu đáp ứng, điều kiện cấu hình/tích hợp, trải nghiệm và bằng chứng. “Có thể tùy biến” khác “đã có sẵn”; phần chưa trình diễn cần được ghi là chưa kiểm chứng, không tự coi chắc chắn đạt hoặc thiếu.

Bài **lựa chọn nhà cung cấp** dùng ba hồ sơ độc lập với Fit–Gap. Câu “chấm mọi bên rồi xem ai đủ điều kiện” sai thứ tự: loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Cần tách điều kiện bắt buộc và bằng chứng với tiêu chí điểm; điểm cao không bù phần bắt buộc thiếu. Không tự ghép hai CRM thành những hồ sơ của bài khác.

Với **API giao hàng**, câu “nhận sự kiện rồi cập nhật trạng thái mới nhất đúng một lần” chứa nhiều điều cần rõ. “Mới nhất” dựa vào thời điểm nào; “một lần” nói đến nhận, xử lý hay tác động nghiệp vụ; mã vận đơn và mã sự kiện được dùng thế nào? Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc nên cần các ca bất thường, nguồn kỳ vọng, điều kiện chờ và trách nhiệm khôi phục. Không lấy thông điệp nhận cuối làm đáp án khi chưa có quy tắc, không kết luận thiếu chỉ vì chưa thấy bản ghi tại một thời điểm.

## 12. Giữ nghĩa khi biên tập và bàn giao

Sau khi viết lại, đối chiếu các ý gốc với từng yêu cầu hoặc câu hỏi: có ý nào biến mất, bị suy rộng, bị đổi điều kiện hoặc được thêm mà chưa có nguồn không? Kiểm tra riêng phủ định, ngưỡng, thứ tự, đơn vị, trạng thái và quyền. Việc tách câu chỉ thành công khi làm kết quả dễ kiểm chứng hơn mà vẫn giữ đúng điều cần đáp ứng.

Trong hồ sơ năng lực BA, có thể lưu một đoạn nháp, bản phân loại vấn đề, bộ yêu cầu sau làm rõ và các ca ranh giới bằng dữ liệu giả lập. Sản phẩm này nên cho thấy bạn đã quyết định giữ, tách, hỏi và xác nhận điều gì, cùng tác động đến quy trình, quy tắc và dữ liệu. Số câu ngắn hơn chưa phải bằng chứng yêu cầu đã tốt hơn.