# Soạn RFI để khảo sát năng lực, giới hạn sản phẩm và khả năng tích hợp

## 1. RFI phải làm rõ điều gì?

**RFI (Request for Information)** là hồ sơ yêu cầu cung cấp thông tin, dùng để tìm hiểu nhà cung cấp có năng lực gì, sản phẩm đáp ứng đến đâu và muốn đáp ứng thì cần những điều kiện nào. Với BA, đầu ra quan trọng không phải là một tập brochure, mà là bản đồ **khả năng → giới hạn → phụ thuộc → bằng chứng → việc cần xác minh**.

Ví dụ, câu trả lời “CRM hỗ trợ phân quyền theo chi nhánh” vẫn chưa đủ. Cần biết phân quyền có áp dụng đồng thời cho tìm kiếm, xuất dữ liệu và API không; quản lý vùng nhìn thấy dữ liệu nào; cách cấu hình và giới hạn của phiên bản đang chào là gì.

Sau bài này, bạn có thể:

- Chuyển nhu cầu nghiệp vụ thành câu hỏi RFI có thể kiểm chứng.
- Khảo sát năng lực triển khai, giới hạn sản phẩm và khả năng tích hợp mà không áp đặt giải pháp quá sớm.
- Chuẩn hóa câu trả lời của nhiều nhà cung cấp trên cùng phạm vi.
- Tách lời cam kết khỏi bằng chứng và xác định nội dung phải trình diễn lại trước khi xếp hạng.

### Phân biệt ba loại hồ sơ

| Hồ sơ | Câu hỏi trọng tâm | Đầu ra thường dùng |
|---|---|---|
| RFI | Có thể làm gì, với điều kiện và giới hạn nào? | Thông tin năng lực, rủi ro, phụ thuộc, nội dung cần xác minh |
| RFP | Sẽ đáp ứng các yêu cầu cụ thể bằng phương án nào? | Đề xuất giải pháp theo mã yêu cầu, cách triển khai và bằng chứng |
| RFQ | Cùng một phạm vi thì chi phí là bao nhiêu? | Báo giá có cấu phần, khoản loại trừ và điều kiện thương mại |

Đây là phân biệt về mục đích; một đợt mua sắm có thể gộp hồ sơ nhưng vẫn phải tách rõ các loại thông tin. Không dùng một mức giá thấp để thay cho chứng minh năng lực đáp ứng điều kiện bắt buộc.

## 2. Khoanh phạm vi trước khi đặt câu hỏi

Một RFI tốt phải cho các bên cùng hiểu bài toán. Nếu mỗi bên tự giả định một số lượng tài khoản, bộ dữ liệu hoặc quyền truy cập khác nhau, câu trả lời sẽ không so sánh được.

### Tình huống dùng xuyên suốt bài

Doanh nghiệp tư nhân chuẩn bị mua CRM cho **hai chi nhánh Bắc và Nam**, quy mô **100 người dùng, 50.000 hồ sơ**. Đây là đợt lựa chọn có ba nhà cung cấp **A, B, C**, độc lập với hai phương án CRM trong bài Fit-Gap. Không chuyển kết luận hay chi phí của bài Fit-Gap sang hồ sơ này.

Phân công của tình huống:

- **BA:** chuẩn bị yêu cầu, câu hỏi, dữ liệu kiểm tra và bằng chứng.
- **Bộ phận mua hàng:** quản lý chào giá, kênh làm rõ và hợp đồng.
- **Hội đồng:** chốt lựa chọn trên tiêu chí đã công bố.

BA có thể đề xuất việc cần xác minh, nhưng không tự thay hội đồng chấp nhận một ngoại lệ hay tự cam kết điều khoản với nhà cung cấp.

Bộ dữ liệu nhỏ dùng để kiểm chứng gồm:

| Chi nhánh | Mã hồ sơ | Mã thành viên | Số tương tác | Đặc điểm cần lưu ý |
|---|---|---|---:|---|
| Bắc | B01 | TV20 | 3 | Dùng chung số liên hệ với N02 |
| Bắc | B03 | TV20 | 4 | Cùng mã thành viên với B01 |
| Nam | N02 | TV21 | 2 | Khác mã thành viên dù trùng liên hệ với B01 |

Tổng là **ba hồ sơ, chín tương tác**. Quản lý vùng được xem cả hai chi nhánh. Việc dùng chung số liên hệ không đủ để mặc định B01 và N02 là cùng một khách hàng.

Quy mô 50.000 hồ sơ là bối cảnh khai thác; bộ ba hồ sơ trên là mẫu kiểm tra logic. Chạy đúng trên ba hồ sơ **không chứng minh** được hiệu năng ở toàn bộ quy mô.

### Ba kịch bản phải nối từ RFI sang bước kiểm chứng

| Mã | Kịch bản chung | Kết quả cần chứng minh |
|---|---|---|
| M1 | Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước gộp | Nhân viên Bắc chỉ xem hai hồ sơ Bắc; quản lý vùng xem đủ ba |
| M2 | Đề xuất gộp B01 với B03, thử tự duyệt và thử gộp nhầm N02 | Người khác có thẩm quyền duyệt; còn hai khách và đủ chín tương tác; có nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra | Đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt |

RFI hỏi về cơ chế, giới hạn và điều kiện để thực hiện M1–M3. Bước demo sau đó phải kiểm tra lời trả lời bằng đúng dữ liệu và vai trò, không chỉ xem tính năng tương tự trên dữ liệu riêng của nhà cung cấp.

## 3. Thiết kế câu hỏi để tránh câu trả lời quảng cáo

Câu hỏi “Có hỗ trợ tích hợp không?” thường chỉ nhận lại “Có”. Hãy thay bằng một cấu trúc có đầu ra rõ ràng:

> Trong bối cảnh nào, với dữ liệu và vai trò nào, sản phẩm thực hiện được điều gì; bằng cơ chế nào; có giới hạn, phụ thuộc gì; và cung cấp bằng chứng nào?

Một câu hỏi RFI nên có sáu phần:

1. **Mã ổn định:** để truy vết sang yêu cầu, câu hỏi làm rõ và demo.
2. **Ngữ cảnh:** quy mô, dữ liệu, vai trò hoặc tình huống ngoại lệ.
3. **Thông tin cần trả lời:** không chỉ lựa chọn có/không.
4. **Cách đáp ứng:** sẵn có, cấu hình, tùy chỉnh hoặc chưa đáp ứng.
5. **Giới hạn và phụ thuộc:** phiên bản, gói dịch vụ, thành phần khác, điều kiện phía khách hàng.
6. **Bằng chứng hoặc cách xác minh:** tài liệu đúng phiên bản, mẫu đầu ra, buổi chạy thử.

### Ví dụ chuyển câu hỏi yếu thành câu hỏi sử dụng được

**Câu hỏi yếu:** “Sản phẩm có phát hiện khách trùng không?”

**Câu hỏi RFI-01:**

> Với 50.000 hồ sơ ở hai chi nhánh, sản phẩm phát hiện khách trùng bằng những trường nào? Hãy nêu khóa đối chiếu, giới hạn, cấu hình cần có và cách xử lý trường hợp khách dùng chung số liên hệ. Minh họa với B01, B03 và N02.

**Nội dung phải nhận lại:**

- Các trường dùng để tạo ứng viên trùng; điều kiện so khớp và phạm vi áp dụng.
- Phân biệt phát hiện ứng viên với quyết định gộp thật.
- Khả năng cấu hình, điều kiện bắt buộc và hạn chế đã biết.
- Cách tránh coi B01 và N02 là cùng khách chỉ vì chung liên hệ.
- Phiên bản sản phẩm, tài liệu hoặc hình thức kiểm chứng cho câu trả lời.

Không yêu cầu nhà cung cấp dùng đúng một thuật toán do BA tự chọn nếu nghiệp vụ chỉ cần kết quả. Tuy nhiên, phải biết đủ về quy tắc so khớp để đánh giá nguy cơ gộp sai và khả năng giải thích kết quả.

### Quy ước trạng thái đáp ứng

| Trạng thái | Cách hiểu trong hồ sơ | Cần hỏi thêm |
|---|---|---|
| Sẵn có | Chức năng có trong phiên bản/gói đang được đề xuất | Đường dẫn tài liệu, giới hạn và cách chạy |
| Cấu hình | Đáp ứng bằng tham số hoặc thiết lập được sản phẩm hỗ trợ | Ai cấu hình, quyền cần có, công sức và ảnh hưởng nâng cấp |
| Tùy chỉnh | Cần viết mới hoặc thay đổi ngoài cấu hình thông thường | Phạm vi, bên sở hữu, bảo trì, kiểm thử và rủi ro nâng cấp |
| Chưa đáp ứng | Hiện chưa cung cấp được kết quả yêu cầu | Khoảng thiếu, phương án xử lý nếu có và điều kiện xác minh lại |

“Chưa rõ” là trạng thái xử lý của BA khi thông tin còn thiếu, không phải một cách đáp ứng sản phẩm. Cũng không gộp “đang có trong lộ trình” vào “sẵn có”.

## 4. Một bộ RFI gọn nhưng đủ dùng

RFI nên có phần hướng dẫn chung và bảng câu hỏi có cấu trúc. Không cần tài liệu dài nếu câu hỏi đã rõ và phản hồi được chuẩn hóa.

### Phần hướng dẫn chung

Ghi rõ:

- Mục tiêu khảo sát, phạm vi hai chi nhánh, 100 người dùng và 50.000 hồ sơ.
- Vai trò của BA, mua hàng và hội đồng.
- Dữ liệu giả lập, M1–M3 và cách hiểu kết quả đạt.
- Phiên bản hồ sơ, hạn trả lời, đầu mối và cách đặt câu hỏi làm rõ.
- Mẫu phản hồi; câu nào không đáp ứng phải nêu rõ, không để trống.
- Yêu cầu dẫn bằng chứng theo phiên bản sản phẩm đang đề xuất.
- Nội dung nào mới là giả định hoặc cần xác nhận với doanh nghiệp.

Trong tình huống học tập, chỉ dùng dữ liệu giả lập. Không cần chuyển dữ liệu khách hàng thật để hỏi về một tính năng.

### Nhóm câu hỏi đề xuất

| Mã | Câu hỏi cần gửi trong mẫu RFI | Nội dung phải nhận lại / mục đích xác minh |
|---|---|---|
| RFI-01 | Sản phẩm nhận diện khách trùng trong 50.000 hồ sơ bằng trường nào? Xử lý B01, B03, N02 ra sao? | Khóa đối chiếu, giới hạn, cấu hình; phân biệt ứng viên trùng với gộp thật |
| RFI-02 | Quyền theo chi nhánh và quyền quản lý vùng áp dụng thế nào cho tìm kiếm, xuất dữ liệu và API nếu dùng API? | Mô hình quyền, ngoại lệ, cấu hình; cơ chế chứng minh M1 |
| RFI-03 | Có tách người đề nghị gộp và người duyệt không? Ngăn tự duyệt và gộp nhầm bằng cách nào? | Vai trò, kiểm soát, trường hợp từ chối; điều kiện chạy M2 |
| RFI-04 | Khi gộp hoặc từ chối gộp, lưu những thông tin gì? Ai được xem nhật ký? | Mã hồ sơ nguồn/đích, người thao tác, người duyệt, kết quả; giới hạn lưu giữ |
| RFI-05 | Khi kết thúc hợp đồng, xuất và nhập lại khóa cũ, tương tác, lịch sử gộp và phê duyệt thế nào? | Định dạng, cấu trúc liên kết, giới hạn, quyền, phụ thuộc và cách kiểm tra M3 |
| RFI-06 | Có giới hạn nào ở quy mô 100 người dùng, 50.000 hồ sơ? | Giới hạn theo gói/phiên bản, dung lượng, xử lý hàng loạt; điều kiện đo hiệu năng |
| RFI-07 | Những cách tích hợp nào hiện được hỗ trợ? | API, nhập/xuất tệp hoặc cách khác; tài liệu, xác thực, phiên bản, giới hạn truy cập |
| RFI-08 | Khi chuyển dữ liệu, giữ khóa cũ và đối chiếu kết quả bằng cách nào? | Ánh xạ khóa, kiểm tra lỗi, báo cáo số bản ghi, liên kết và phương án xử lý sai |
| RFI-09 | Nếu kết nối bị gián đoạn hoặc yêu cầu được gửi lại, hệ thống xử lý ra sao? | Phân biệt lỗi, cơ chế thử lại, chống tạo trùng, nhật ký và trách nhiệm phục hồi |
| RFI-10 | Những phần việc nào phụ thuộc doanh nghiệp, đối tác hoặc bên thứ ba? | Thành phần cần có, bên cung cấp, quyền truy cập, thời gian và trách nhiệm |
| RFI-11 | Ai triển khai, hỗ trợ và bảo trì phần cấu hình/tùy chỉnh? | Vai trò đội ngũ, kinh nghiệm liên quan, quy trình bàn giao và phụ thuộc nhân sự |
| RFI-12 | Nâng cấp sản phẩm ảnh hưởng thế nào đến cấu hình, API và tùy chỉnh? | Chính sách tương thích, thông báo thay đổi, môi trường kiểm tra và bên kiểm thử |

Bảng này là mẫu khảo sát cho tình huống, không phải kết luận rằng doanh nghiệp đã có mọi hệ thống hay giao diện nêu trong câu hỏi. Chẳng hạn, hệ thống cần kết nối, tần suất đồng bộ và nơi quản lý dữ liệu gốc phải được xác nhận; không tự điền tên ERP hoặc phần mềm kế toán chưa có trong đề bài.

### Mẫu phản hồi dùng chung cho cả ba bên

| Trường | Nội dung cần điền |
|---|---|
| Mã câu hỏi | RFI-01, RFI-02… |
| Trả lời trực tiếp | Nêu rõ khả năng hiện tại, không chỉ đính kèm brochure |
| Cách đáp ứng | Sẵn có / cấu hình / tùy chỉnh / chưa đáp ứng |
| Phiên bản và phạm vi | Tên phiên bản, gói, thành phần được tính trong câu trả lời |
| Giới hạn và ngoại lệ | Điều kiện không đáp ứng, mức giới hạn, thao tác thủ công còn lại |
| Phụ thuộc | Phần mềm, giấy phép, dữ liệu, quyền hoặc phần việc phía khách hàng |
| Bằng chứng | Mã tài liệu, phiên bản, liên kết hoặc đề xuất buổi chạy thử |
| Giả định và câu hỏi | Những gì nhà cung cấp chưa biết hoặc đang giả định |
| Nội dung cần làm rõ | Vấn đề còn mở và người phụ trách trả lời |

BA nên giữ nguyên lời trả lời gốc, rồi ghi nhận xét ở cột riêng. Không “dịch” một câu trả lời thiếu bằng chứng thành “đạt”.

## 5. Khảo sát tích hợp mà không nhảy ngay vào thiết kế

Khả năng tích hợp không chỉ là có API. BA cần nhìn cả luồng dữ liệu, quyền sở hữu thông tin và cách vận hành khi có lỗi.

### Năm lớp thông tin cần lấy

**1. Hệ thống và trách nhiệm dữ liệu**

- Bên nào tạo và quản lý mã khách hàng?
- CRM có giữ được mã cũ để đối chiếu không?
- Sau gộp, các hệ thống liên quan nhận biết mã cũ và mã còn hiệu lực bằng cách nào?
- Ai giải quyết khi hai nguồn cung cấp dữ liệu khác nhau?

RFI lấy khả năng và phụ thuộc của nhà cung cấp; quyết định hệ thống nào là nguồn chính vẫn cần doanh nghiệp xác nhận.

**2. Giao diện và quyền**

Hỏi cách kết nối, cơ chế xác thực, phạm vi quyền, môi trường kiểm tra và tài liệu. Đối với M1, cần biết tài khoản tích hợp có vô tình xuất được dữ liệu Nam khi đại diện cho nhân viên Bắc hay không. Không giả định quyền trên giao diện tự động giống quyền trên API.

**3. Khối lượng và giới hạn**

Hỏi giới hạn kích thước tệp, số bản ghi mỗi lần nhập/xuất, phân trang, hạn mức gọi và các giới hạn theo gói nếu có. Với đồng bộ, cần xác nhận tần suất và độ trễ nghiệp vụ chấp nhận được trước khi biến chúng thành yêu cầu.

**4. Chất lượng và khả năng phục hồi**

Cần biết lỗi được trả ở cấp toàn bộ lô hay từng bản ghi, cách nhận biết bản ghi đã xử lý và cách tiếp tục sau gián đoạn. Nếu cơ chế thử lại có thể tạo trùng, yêu cầu nhà cung cấp giải thích cách kiểm soát. Không chỉ hỏi trường hợp thành công.

**5. Theo dõi và bàn giao**

Hỏi nơi ghi nhật ký, khả năng đối chiếu mã, người được truy cập và ranh giới hỗ trợ. Một sơ đồ “CRM kết nối hệ thống khác” chưa cho biết ai phát hiện, ai sửa và ai xác nhận dữ liệu sau lỗi.

### Ví dụ giới hạn cần truy tiếp

Một nhà cung cấp trả lời giả lập: “Có xuất dữ liệu qua CSV.”

Thông tin này chưa đủ cho M3. BA cần hỏi tiếp:

- Xuất được những loại dữ liệu nào, có khóa cũ và các quan hệ không?
- Tương tác, lịch sử gộp và phê duyệt nằm ở tệp nào, nối bằng khóa gì?
- Có giới hạn số bản ghi hoặc điều kiện phải mua thêm thành phần không?
- Có thể nhập vào môi trường kiểm tra và đối chiếu tính đầy đủ không?
- Ai xác nhận yêu cầu xuất, ai bàn giao và ai xác nhận nhập thử?

Một **ví dụ cam kết giả lập** có thể đưa sang bước thương thảo là: trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất. Muốn đo được phải có thời điểm xác nhận, thời điểm bàn giao và biên bản nhập thử của chủ dữ liệu. Đây không phải cam kết đã được bên nào chấp thuận chỉ vì BA ghi trong RFI.

## 6. Xử lý phản hồi: thiếu thông tin khác với đã chứng minh

RFI thường phát hiện điều chưa rõ. Hãy tách ít nhất ba trạng thái bằng chứng:

| Trạng thái bằng chứng | Ví dụ | Cách xử lý |
|---|---|---|
| Đã có mô tả | Trả lời bằng tài liệu đúng phiên bản | Ghi nhận cơ chế; đánh dấu nội dung vẫn cần thử |
| Chưa chứng minh | Slide hoặc cam kết “sẽ đáp ứng M2” | Yêu cầu chạy đúng M2; chưa kết luận đạt |
| Đã kiểm chứng trong phạm vi | Chạy M2 với dữ liệu, vai trò và nhật ký theo yêu cầu | Lưu biên bản, kết quả và phạm vi kiểm chứng |

Tài liệu có thể chứng minh một giới hạn được công bố, nhưng không tự thay cho kết quả demo M1–M3 mà đợt mua sắm yêu cầu.

### Cách đọc một phản hồi thiếu

Giả sử bên B chỉ đưa slide mô tả M2:

- **Đã nhận:** mô tả hướng tiếp cận và lời cam kết của B.
- **Chưa chứng minh:** từ chối tự duyệt, gộp đúng B01 với B03, ngăn gộp nhầm N02, bảo toàn tương tác và nhật ký từ chối.
- **Việc tiếp theo:** yêu cầu chạy lại cùng dữ liệu và vai trò; ghi phiên bản, người thao tác, kết quả thực và bằng chứng.
- **Kết luận hiện tại:** M2 chưa được chứng minh, không ghi “đạt”.

Trong giai đoạn làm rõ, vẫn có thể tiếp tục hỏi để hoàn thiện hồ sơ. Nhưng **trước vòng chấm điểm xếp hạng, chỉ các bên đã chứng minh đạt cả M1–M3 mới hợp lệ**. Theo dữ kiện bài thực hành, A và C đạt cả ba; B mới cam kết M2 nên bị loại ở vòng hiện tại. Không dùng điểm kỹ thuật được đề xuất hoặc giá thấp để bù điều kiện bắt buộc chưa đạt.

Bài này tập trung vào RFI, chưa tính điểm lựa chọn. Đầu ra của RFI phải giúp bước sau biết rõ điều gì đã có bằng chứng và điều gì còn cần kiểm tra.

## 7. Quản lý làm rõ công bằng và truy vết được

Không để một nhà cung cấp nhận phạm vi mới trong trao đổi riêng còn các bên khác vẫn trả lời theo bản cũ. Bộ phận mua hàng phát **cùng một phiên bản giải đáp thắc mắc cho cả A, B, C**.

Nhật ký làm rõ tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Mã làm rõ | Mã duy nhất của câu hỏi hoặc điểm cần xác minh |
| Mã câu hỏi / kịch bản | Liên kết RFI-01… hoặc M1–M3 |
| Phiên bản hồ sơ | Cho biết câu hỏi dựa trên phạm vi nào |
| Nội dung và câu trả lời | Tách câu hỏi, giải đáp chung và phản hồi riêng của từng bên |
| Ảnh hưởng | Có đổi phạm vi, giả định hoặc yêu cầu kiểm chứng không? |
| Ngày phát hành, người phụ trách | Theo dõi cùng phiên bản và việc còn mở |
| Trạng thái đóng | Đã đủ thông tin hay vẫn phải demo/làm rõ tiếp? |

Giải đáp chung cần bảo đảm cùng thông tin về yêu cầu và phạm vi, không phát tán bí mật giải pháp hoặc tài liệu mật của bên khác.

Ví dụ chuỗi truy vết:

> RFI-03 hỏi tách người đề nghị và duyệt → RFP yêu cầu trả lời theo M2 → ca thử từ chối tự duyệt → nhật ký thực tế → biên bản demo → biên bản nghiệm thu.

Trong mỗi phiếu demo, ghi mã yêu cầu, phiên bản, người thao tác, dữ liệu đầu, kết quả mong đợi, kết quả thực, liên kết bằng chứng, người xác nhận và nội dung phải kiểm tra lại. Nhờ đó, “có hỗ trợ” trong RFI không bị biến thành một kết luận nghiệm thu không có căn cứ.

## 8. Thực hành: soạn phần RFI cho đợt mua CRM

### Đề bài

Dùng đúng bối cảnh hai chi nhánh, 100 người dùng, 50.000 hồ sơ và bộ dữ liệu B01, B03, N02 ở mục 2. Đây là đợt mua sắm ba bên A, B, C độc lập với bài Fit-Gap.

Hãy nộp:

1. Phần mở đầu RFI: mục tiêu, phạm vi, vai trò, quy ước trả lời và bằng chứng.
2. Từ tám đến mười hai câu hỏi có mã, bao phủ năng lực triển khai, giới hạn sản phẩm, tích hợp và khả năng rời hệ thống.
3. Một mẫu phản hồi chung, có cách đáp ứng, giới hạn, phụ thuộc và bằng chứng.
4. Hai mục nhật ký làm rõ:
   - Một bên chỉ trả lời “có phân quyền theo chi nhánh”.
   - Bên B chỉ gửi slide M2, chưa chạy trên dữ liệu chung.
5. Bảng tổng hợp phần đã biết, phần chưa chứng minh và việc cần làm tiếp.

Không phải liên hệ nhà cung cấp thật. Không tính điểm tổng hay thay tiêu chí lựa chọn trong bài này.

**Dữ kiện để xử lý mục thứ năm:** A và C đã chứng minh đạt cả M1–M3; B mới có cam kết M2. Ghi rõ bên nào được chuyển vào tập hợp hợp lệ cho bước xếp hạng hiện tại.

### Tự đối chiếu

Chỉ đọc phần này sau khi hoàn thành bản nháp.

**Một câu trả lời tốt phải có các đặc điểm sau:**

- RFI-01 hỏi được khóa đối chiếu, giới hạn, cấu hình và trường hợp dùng chung liên hệ; không coi N02 đương nhiên là khách trùng.
- Câu hỏi về M1 bao phủ tìm kiếm và xuất dữ liệu, nêu hai vai trò và kiểm tra trước gộp.
- Câu hỏi về M2 không dừng ở “có gộp khách”: phải làm rõ tách người duyệt, trường hợp từ chối và tính đầy đủ của dữ liệu.
- Câu hỏi về M3 yêu cầu dữ liệu cùng khóa và quan hệ, không chỉ báo cáo tổng hợp hoặc danh sách khách.
- Phần tích hợp phân biệt khả năng của sản phẩm với những hệ thống, tần suất và trách nhiệm còn cần doanh nghiệp xác nhận.
- Phiên bản, gói, giới hạn và phụ thuộc được ghi riêng, không ẩn trong một ô “Có”.
- Phản hồi chỉ có slide được ghi là chưa chứng minh, không tự chuyển thành kết quả đạt.

Ví dụ mục làm rõ thứ nhất:

> “Vui lòng nêu cơ chế giới hạn dữ liệu trên tìm kiếm và xuất; xác định quyền của nhân viên Bắc và quản lý vùng trong phiên bản đang đề xuất. Đề nghị trình diễn M1: trước gộp, nhân viên Bắc thấy hai hồ sơ Bắc, quản lý vùng thấy cả ba.”

Ví dụ mục làm rõ thứ hai:

> “Đã nhận slide mô tả M2, chưa có bằng chứng chạy thử. Cần kiểm tra đề nghị và duyệt bằng người khác có thẩm quyền, từ chối tự duyệt, thử gộp nhầm N02, đối chiếu còn hai khách với đủ chín tương tác và nhật ký các lần từ chối.”

Bảng kết luận phù hợp với dữ kiện:

| Bên | Tình trạng điều kiện bắt buộc | Xử lý cho bước sau |
|---|---|---|
| A | Đạt M1–M3 | Đưa vào tập hợp hợp lệ để xếp hạng |
| B | M2 mới có cam kết | Loại khỏi xếp hạng hiện tại; ghi việc cần chứng minh lại |
| C | Đạt M1–M3 | Đưa vào tập hợp hợp lệ để xếp hạng |

Trong kết quả M2, khách sau gộp B01–B03 phải giữ **bảy tương tác**, N02 giữ **hai tương tác**. Tổng vẫn là chín. Chỉ nhìn tổng chín chưa đủ nếu tương tác đã bị gắn nhầm khách.

## 9. Checklist trước khi bàn giao RFI

- [ ] Mục tiêu và phạm vi đủ rõ để ba bên trả lời cùng một bài toán.
- [ ] Mã câu hỏi ổn định, nối được với M1–M3 và bước demo.
- [ ] Đã hỏi giới hạn, điều kiện và phụ thuộc, không chỉ tính năng.
- [ ] Có câu hỏi về quyền trên các kênh truy cập và xử lý trường hợp lỗi.
- [ ] Có khả năng xuất dữ liệu, giữ khóa, lịch sử và kiểm tra nhập lại.
- [ ] Phân biệt sẵn có, cấu hình, tùy chỉnh, chưa đáp ứng.
- [ ] Tách câu trả lời, bằng chứng, nhận xét BA và việc còn mở.
- [ ] Cùng phiên bản giải đáp được phát cho cả ba bên.
- [ ] Không dùng cam kết chưa kiểm chứng thay điều kiện bắt buộc.
- [ ] Kết luận RFI nêu rõ việc phải xác minh tiếp, không tự đóng vai quyết định lựa chọn.

**Điểm cốt lõi:** RFI có giá trị khi biến những lời giới thiệu khó so sánh thành thông tin có cấu trúc và kiểm chứng được. BA không cần biết mọi chi tiết triển khai ngay, nhưng phải chỉ ra được giới hạn nào ảnh hưởng nghiệp vụ, phụ thuộc nào chưa rõ và bằng chứng nào còn thiếu trước quyết định mua.
