# Security trong planning: đưa bảo mật vào kế hoạch dự án và sản phẩm

Trong vòng đời phát triển phần mềm an toàn (Secure Software Development Life Cycle – Secure SDLC), planning là giai đoạn tổ chức xác định sẽ xây dựng hoặc thay đổi điều gì, phục vụ mục tiêu nào, ai chịu trách nhiệm, cần nguồn lực gì và làm thế nào để kiểm soát rủi ro. **Security trong planning** nghĩa là đưa yêu cầu an toàn thông tin và quản trị rủi ro vào những quyết định này ngay từ đầu, để bảo mật trở thành một phần của phạm vi, lịch trình, ngân sách, kiến trúc và tiêu chí hoàn thành.

Nếu nhóm chỉ xem xét bảo mật trước ngày phát hành, nhiều quyết định quan trọng đã được cố định: dữ liệu nào được thu thập, dịch vụ nào được kết nối, nhà cung cấp nào được chọn, quyền truy cập được thiết kế ra sao và ngân sách còn lại bao nhiêu. Khi đó, việc sửa đổi có thể làm chậm dự án hoặc buộc tổ chức chấp nhận rủi ro mà chưa đánh giá đầy đủ.

Trong quản trị rủi ro an toàn thông tin, planning cần kết nối mục tiêu dự án với tài sản, dữ liệu, khẩu vị rủi ro, tác động có thể xảy ra, phương án xử lý và rủi ro còn lại. Kết quả là một kế hoạch có thể thực hiện, có người chịu trách nhiệm và có bằng chứng để lãnh đạo, nhóm phát triển, vận hành, kiểm toán cùng đánh giá.

## 1. Mục tiêu của security planning

Security planning không phải một cuộc rà soát kỹ thuật riêng lẻ. Đây là hoạt động quản trị nhằm bảo đảm dự án có thể đạt mục tiêu trong giới hạn rủi ro đã được tổ chức chấp nhận.

Một kế hoạch bảo mật tốt cần trả lời:

1. Dự án tạo mới hoặc thay đổi hệ thống, dữ liệu, quy trình và dịch vụ nào?
2. Tài sản nào quan trọng, ai sở hữu và tổ chức phụ thuộc vào chúng ra sao?
3. Những sự kiện nào có thể ảnh hưởng đến bí mật, toàn vẹn, sẵn sàng, quyền riêng tư hoặc nghĩa vụ của tổ chức?
4. Yêu cầu bảo mật nào phải được đáp ứng, ai chịu trách nhiệm và bằng chứng nào chứng minh kết quả?
5. Cần nguồn lực, kỹ năng, công cụ, thời gian và ngân sách nào để thực hiện kiểm soát?
6. Những rủi ro nào cần tránh, giảm, chia sẻ hoặc chấp nhận; ai có thẩm quyền quyết định?
7. Những điều kiện nào phải đạt trước khi chuyển sang thiết kế, kiểm thử, phát hành và vận hành?

Planning tạo ra sự thống nhất giữa nhóm nghiệp vụ, sản phẩm, kỹ thuật, an toàn thông tin, quyền riêng tư, pháp chế, mua sắm và vận hành. Nếu mỗi nhóm hiểu phạm vi hoặc mức chấp nhận rủi ro theo cách khác nhau, dự án có thể hoàn thành chức năng nhưng vẫn không đáp ứng yêu cầu an toàn hoặc kiểm toán.

## 2. Xác định bối cảnh, mục tiêu và phạm vi

Trước khi lập yêu cầu bảo mật, cần hiểu dự án định tạo ra giá trị gì và ranh giới của công việc nằm ở đâu. Phạm vi quá mơ hồ khiến nhóm bỏ sót hệ thống phụ thuộc; phạm vi quá rộng khiến kế hoạch khó ước lượng và khó phân công.

### 2.1. Làm rõ mục tiêu nghiệp vụ

Mục tiêu cần mô tả kết quả có thể quan sát, chẳng hạn rút ngắn thời gian xử lý yêu cầu khách hàng, hỗ trợ thanh toán trực tuyến, đồng bộ dữ liệu giữa các chi nhánh hoặc thay thế một hệ thống đã hết hỗ trợ. Mục tiêu này giúp xác định hậu quả nếu dịch vụ bị gián đoạn, dữ liệu bị sai hoặc thông tin bị tiết lộ.

Không nên chỉ ghi mục tiêu là “xây ứng dụng mới” hoặc “nâng cấp hạ tầng”. Hãy nêu người dùng, quy trình, dịch vụ và kết quả mà dự án cần bảo vệ.

### 2.2. Xác định ranh giới hệ thống

Phạm vi planning nên bao gồm các thành phần có liên quan trực tiếp hoặc có thể ảnh hưởng đến kết quả:

- Ứng dụng, API, dịch vụ nền, cơ sở dữ liệu và hạ tầng triển khai.
- Danh tính người dùng, tài khoản dịch vụ, tài khoản đặc quyền và cơ chế xác thực.
- Dữ liệu đầu vào, dữ liệu được tạo ra, dữ liệu suy luận, bản sao và nhật ký.
- Tích hợp nội bộ, kết nối với đối tác, nhà cung cấp và dịch vụ bên ngoài.
- Môi trường phát triển, kiểm thử, staging, production và quy trình triển khai.
- Quy trình nghiệp vụ, vận hành, hỗ trợ, sao lưu, khôi phục và ứng phó sự cố.
- Các hệ thống legacy hoặc dịch vụ hiện hữu mà dự án phụ thuộc.

Một sơ đồ bối cảnh đơn giản có thể giúp nhóm nhìn rõ ranh giới:

```mermaid
flowchart LR
    U[Người dùng] --> W[Ứng dụng / cổng dịch vụ]
    W --> A[API và dịch vụ nghiệp vụ]
    A --> D[(Cơ sở dữ liệu)]
    A --> I[Nhà cung cấp tích hợp]
    A --> ID[Nhà cung cấp danh tính]
    O[Nhóm vận hành] --> W
    O --> A
    O --> D
```

Sơ đồ trên chỉ là ví dụ. Dự án cần bổ sung các luồng dữ liệu, kênh quản trị, thành phần giám sát, kho bí mật, nền tảng sao lưu và các kết nối thực tế. Mỗi thành phần ngoài ranh giới nhưng có ảnh hưởng cần được ghi nhận như một phụ thuộc.

### 2.3. Nhận diện tài sản và chủ sở hữu

Tài sản không chỉ là máy chủ hoặc thiết bị. Tài sản có thể là dữ liệu khách hàng, khóa mã hóa, mã nguồn, mô hình nghiệp vụ, dịch vụ xác thực, quy trình thanh toán, tài khoản đặc quyền, kiến thức vận hành hoặc uy tín của tổ chức.

Với mỗi tài sản quan trọng, cần ghi nhận:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Tài sản | Dự án tạo mới, sử dụng hoặc thay đổi tài sản nào? |
| Chủ sở hữu | Ai chịu trách nhiệm về mục đích, mức độ quan trọng và quyết định sử dụng? |
| Người quản lý | Nhóm nào cấu hình, vận hành và bảo trì tài sản? |
| Phân loại | Dữ liệu hoặc dịch vụ có mức nhạy cảm và yêu cầu bảo vệ nào? |
| Phụ thuộc | Tài sản cần hệ thống, nhà cung cấp hoặc quy trình nào để hoạt động? |
| Vòng đời | Tài sản được tạo, sử dụng, lưu giữ, chia sẻ và ngừng như thế nào? |

Danh mục ban đầu có thể chưa đầy đủ. Cần ghi rõ giả định và người phụ trách xác minh, thay vì coi thông tin chưa biết là không có rủi ro.

## 3. Nhận diện rủi ro từ giai đoạn planning

Planning cần tạo ra danh sách kịch bản rủi ro đủ rõ để có thể phân tích và giao trách nhiệm. Một câu như “có nguy cơ bị tấn công” không cho biết sự kiện nào có thể xảy ra hoặc mục tiêu nào bị ảnh hưởng.

Có thể dùng cấu trúc:

> Do **[nguyên nhân hoặc điều kiện]**, **[sự kiện]** có thể xảy ra đối với **[tài sản, dữ liệu hoặc quy trình]**, dẫn đến **[hậu quả đối với mục tiêu hoặc bên liên quan]** trong **[kỳ đánh giá]**.

Ví dụ:

> Do API tiếp nhận yêu cầu chưa có giới hạn tốc độ và kiểm tra quyền theo từng đối tượng, người dùng có thể truy cập quá mức vào hồ sơ của người khác, dẫn đến lộ dữ liệu khách hàng và phát sinh nghĩa vụ xử lý sự cố.

Các nguồn rủi ro thường cần xem xét:

- Thiết kế xác thực, phân quyền hoặc quản lý phiên không phù hợp.
- Dữ liệu được thu thập quá mức, sử dụng sai mục đích hoặc chia sẻ thiếu kiểm soát.
- Lỗ hổng trong mã nguồn, thư viện, cấu hình hoặc thành phần bên thứ ba.
- Tài khoản đặc quyền, khóa bí mật hoặc chứng thư bị lộ.
- Dịch vụ phụ thuộc không sẵn sàng hoặc nhà cung cấp gặp sự cố.
- Thay đổi làm mất tính toàn vẹn hoặc gây gián đoạn dữ liệu.
- Sao lưu, khôi phục và ứng phó sự cố chưa đáp ứng nhu cầu nghiệp vụ.
- Quy trình phát hành, phê duyệt hoặc quản lý thay đổi thiếu kiểm soát.
- Thiếu kỹ năng, tài liệu hoặc người chịu trách nhiệm vận hành.

Nhóm có thể sử dụng workshop, rà soát kiến trúc sơ bộ, phân tích luồng dữ liệu, bài học từ sự cố trước đây và câu hỏi “điều gì sẽ xảy ra nếu...?”. Trong planning, mục tiêu là nhận diện các kịch bản trọng yếu và khoảng trống cần làm rõ; việc phân tích kỹ thuật sâu có thể tiếp tục ở giai đoạn thiết kế.

## 4. Đánh giá rủi ro và liên hệ với khẩu vị rủi ro

Không phải mọi rủi ro đều cần cùng mức đầu tư. Nhóm cần ước lượng khả năng xảy ra, tác động và hiệu lực của kiểm soát dự kiến để xác định ưu tiên.

### 4.1. Đánh giá likelihood và impact

Likelihood mô tả khả năng kịch bản xảy ra trong một kỳ xác định. Impact mô tả hậu quả nếu sự kiện xảy ra. Impact nên xem xét:

| Chiều tác động | Ví dụ câu hỏi |
|---|---|
| Bí mật | Dữ liệu nào có thể bị truy cập hoặc tiết lộ trái phép? |
| Toàn vẹn | Giao dịch, cấu hình hoặc hồ sơ nào có thể bị thay đổi? |
| Sẵn sàng | Dịch vụ nào bị gián đoạn và trong bao lâu? |
| Tài chính | Có thể phát sinh chi phí khôi phục, bồi thường hoặc mất doanh thu nào? |
| Quyền riêng tư | Cá nhân có thể chịu tổn hại, mất quyền kiểm soát dữ liệu hoặc bị phân biệt đối xử không? |
| Pháp lý và hợp đồng | Có nghĩa vụ thông báo, lưu trữ, bảo vệ hoặc kiểm toán nào bị ảnh hưởng? |
| Uy tín và khách hàng | Niềm tin, khả năng tiếp tục sử dụng dịch vụ hoặc quan hệ đối tác có thể suy giảm ra sao? |

Tổ chức có thể dùng thang định tính 1–5 hoặc phương pháp định lượng nếu có dữ liệu phù hợp. Nếu dùng ma trận điểm, cần giữ lại điểm thành phần, kịch bản, giả định và căn cứ. Không nên để một điểm tổng che khuất kịch bản có tác động rất cao.

### 4.2. So sánh với risk appetite và tolerance

Risk appetite là mức và loại rủi ro tổ chức sẵn sàng chấp nhận để đạt mục tiêu. Risk tolerance cụ thể hóa giới hạn chấp nhận cho một phạm vi hoặc chỉ tiêu. Planning cần hiểu các giới hạn này để biết yêu cầu nào là bắt buộc, rủi ro nào cần giảm và trường hợp nào cần đưa lên cấp phê duyệt.

Ví dụ, tổ chức có thể chấp nhận một mức gián đoạn ngắn của công cụ nội bộ nhưng không chấp nhận việc dữ liệu khách hàng bị truy cập trái phép vượt ngưỡng đã phê duyệt. Vì vậy, dự án cần đặt yêu cầu bảo mật và tiêu chí phát hành phù hợp với loại tác động, không chỉ với điểm số tổng.

### 4.3. Phân biệt inherent, current và target risk

- **Inherent risk:** mức rủi ro nền trước khi tính đến kiểm soát.
- **Current risk:** mức rủi ro hiện tại sau khi xem xét kiểm soát đang vận hành và đã được kiểm chứng.
- **Target residual risk:** mức rủi ro còn lại dự kiến sau khi hoàn thành các biện pháp xử lý.

Ở giai đoạn planning, nhiều kiểm soát mới chỉ là đề xuất. Khi đó, nhóm có thể ước lượng target residual risk để đánh giá tính khả thi của kế hoạch, nhưng không được ghi nhận nó như current risk. Cần xác định cách kiểm chứng từng biện pháp trước khi cập nhật trạng thái rủi ro.

## 5. Chuyển rủi ro thành yêu cầu bảo mật

Một kế hoạch chỉ có thể thực hiện khi rủi ro được chuyển thành yêu cầu rõ ràng. Yêu cầu nên mô tả kết quả cần đạt, phạm vi áp dụng, người chịu trách nhiệm và cách kiểm thử.

| Nhóm yêu cầu | Nội dung cần xem xét | Ví dụ yêu cầu có thể kiểm thử |
|---|---|---|
| Danh tính và xác thực | Định danh người dùng, xác thực mạnh, quản lý phiên và tài khoản dịch vụ. | Tài khoản đặc quyền phải dùng xác thực đa yếu tố và được rà soát theo chu kỳ đã phê duyệt. |
| Phân quyền | Quyền tối thiểu, phân tách nhiệm vụ và kiểm soát truy cập theo đối tượng. | Người dùng chỉ đọc được hồ sơ thuộc phạm vi được cấp; API phải kiểm tra quyền trên từng yêu cầu. |
| Bảo vệ dữ liệu | Phân loại, mã hóa, quản lý khóa, che dữ liệu và giảm thiểu dữ liệu. | Dữ liệu nhạy cảm phải được mã hóa khi truyền và lưu theo tiêu chuẩn nội bộ được phê duyệt. |
| Bảo mật ứng dụng | Kiểm tra đầu vào, xử lý lỗi, bảo vệ API, quản lý thư viện và rà soát mã nguồn. | Các luồng xử lý dữ liệu quan trọng phải có kiểm tra đầu vào và kiểm thử quyền truy cập. |
| Ghi nhật ký và giám sát | Sự kiện cần ghi, thời gian lưu, bảo vệ log và cảnh báo. | Thay đổi quyền đặc quyền phải được ghi nhận và tạo cảnh báo đến nhóm chịu trách nhiệm. |
| Khả năng phục hồi | Sao lưu, khôi phục, dự phòng và tính liên tục. | Dịch vụ phải đạt RTO/RPO đã được chủ nghiệp vụ phê duyệt trong diễn tập. |
| Quản lý cấu hình và thay đổi | Baseline, phê duyệt, kiểm soát triển khai và khả năng quay lui. | Thay đổi production phải liên kết với yêu cầu, người phê duyệt và kết quả kiểm thử. |
| Quyền riêng tư | Mục đích, cơ sở xử lý, tối thiểu hóa, lưu giữ và quyền của cá nhân. | Mỗi trường dữ liệu cá nhân phải có mục đích và thời hạn lưu giữ được xác định. |
| Chuỗi cung ứng | Đánh giá nhà cung cấp, thành phần bên thứ ba và điều khoản bảo mật. | Dịch vụ bên ngoài phải được rà soát rủi ro và phê duyệt trước khi tích hợp dữ liệu thật. |

Yêu cầu cần tránh các cụm từ khó kiểm chứng như “bảo mật tốt”, “mã hóa đầy đủ” hoặc “đáp ứng tiêu chuẩn”. Hãy mô tả cụ thể đối tượng, điều kiện, phạm vi và bằng chứng cần có.

### 5.1. Phân loại yêu cầu

Trong backlog hoặc tài liệu yêu cầu, có thể phân loại:

- **Yêu cầu bắt buộc:** xuất phát từ nghĩa vụ pháp lý, hợp đồng, chính sách hoặc ngưỡng rủi ro đã phê duyệt.
- **Yêu cầu giảm thiểu rủi ro:** kiểm soát được chọn để giảm likelihood hoặc impact của kịch bản.
- **Yêu cầu vận hành:** giám sát, sao lưu, ứng phó, rà soát quyền và hỗ trợ.
- **Yêu cầu bằng chứng:** log, báo cáo kiểm thử, phê duyệt và hồ sơ cần lưu để chứng minh.

Phân loại giúp nhóm hiểu mức ưu tiên và cách xử lý khi nguồn lực hoặc tiến độ thay đổi. Việc trì hoãn một yêu cầu bảo mật trọng yếu phải đi kèm đánh giá tác động và quyết định của đúng cấp có thẩm quyền.

## 6. Lập kế hoạch kiểm soát theo mức rủi ro

Khi chọn biện pháp, nhóm cần xác định kiểm soát tác động đến thành phần nào của rủi ro và có thể chứng minh hiệu quả ra sao.

### 6.1. Các lựa chọn ứng phó

- **Tránh (avoid):** thay đổi hoặc dừng hoạt động tạo ra rủi ro. Ví dụ, không thu thập một loại dữ liệu không cần thiết.
- **Giảm (reduce/mitigate):** bổ sung kiểm soát để giảm khả năng hoặc hậu quả. Ví dụ, xác thực đa yếu tố, phân đoạn mạng, mã hóa hoặc sao lưu.
- **Chia sẻ/chuyển giao (share/transfer):** phân bổ một phần hậu quả thông qua hợp đồng hoặc bảo hiểm phù hợp. Trách nhiệm giám sát và quản trị của tổ chức vẫn còn.
- **Chấp nhận (accept):** giữ lại rủi ro sau khi đánh giá và được người có thẩm quyền phê duyệt.

Mỗi lựa chọn cần gắn với người chịu trách nhiệm, thời hạn, chi phí, điều kiện hoàn thành và bằng chứng. Chấp nhận rủi ro không nên là lựa chọn mặc định khi chưa có thời gian lập kế hoạch.

### 6.2. Lập kế hoạch kiểm soát

Một kế hoạch kiểm soát nên có:

| Trường | Nội dung |
|---|---|
| Kịch bản rủi ro | Mã và mô tả kịch bản được xử lý. |
| Biện pháp | Kiểm soát hoặc thay đổi cụ thể cần triển khai. |
| Mục tiêu kiểm soát | Giảm likelihood, impact hay cả hai. |
| Chủ sở hữu | Người chịu trách nhiệm hoàn thành và phối hợp. |
| Nguồn lực | Nhân sự, công cụ, dịch vụ, ngân sách và kỹ năng. |
| Mốc thời gian | Thời điểm bắt đầu, phụ thuộc và hạn hoàn thành. |
| Tiêu chí chấp nhận | Điều kiện đo được để xác nhận kiểm soát đã đạt. |
| Bằng chứng | Kết quả kiểm thử, cấu hình, log, phê duyệt hoặc báo cáo. |
| Rủi ro còn lại | Mức rủi ro dự kiến sau khi triển khai. |
| Người phê duyệt | Cấp có thẩm quyền đối với rủi ro còn lại hoặc ngoại lệ. |

### 6.3. Ưu tiên theo mức rủi ro và phụ thuộc

Không nên sắp xếp mọi yêu cầu chỉ theo độ dễ thực hiện. Một kiểm soát nền tảng như quản lý danh tính có thể ảnh hưởng nhiều tính năng và cần được triển khai trước. Một yêu cầu nhỏ nhưng bảo vệ dữ liệu nhạy cảm hoặc ngăn rủi ro vượt appetite cũng có thể được ưu tiên cao.

Khi ưu tiên, xem xét:

- Mức độ nghiêm trọng và khả năng xảy ra của kịch bản.
- Nghĩa vụ pháp lý, hợp đồng và chính sách nội bộ.
- Mức độ quan trọng của tài sản và số lượng cá nhân hoặc khách hàng bị ảnh hưởng.
- Phạm vi kiểm soát tác động đến nhiều thành phần.
- Phụ thuộc kỹ thuật, thời gian mua sắm và khả năng cung cấp nhân lực.
- Chi phí trì hoãn và thời gian tổ chức còn phải chịu rủi ro.

## 7. Tích hợp security vào kế hoạch, ngân sách và lịch trình

Nếu bảo mật không xuất hiện trong kế hoạch dự án, hoạt động này dễ bị coi là công việc phụ và bị cắt khi tiến độ chậm. Planning cần dành nguồn lực rõ ràng cho thiết kế an toàn, rà soát kiến trúc, kiểm thử, khắc phục và vận hành.

### 7.1. Ước lượng nguồn lực

Các nguồn lực có thể cần gồm:

- Nhân sự an toàn thông tin, kiến trúc, phát triển, kiểm thử, vận hành và quyền riêng tư.
- Công cụ quản lý bí mật, quét mã nguồn, phân tích thành phần, kiểm thử bảo mật và giám sát.
- Dịch vụ đánh giá độc lập, kiểm thử xâm nhập hoặc tư vấn chuyên môn khi phù hợp.
- Môi trường kiểm thử, dữ liệu giả lập và hạ tầng phục vụ kiểm thử bảo mật.
- Thời gian khắc phục phát hiện và kiểm thử lại.
- Đào tạo cho nhà phát triển, người vận hành và người dùng.
- Nguồn lực ứng phó sự cố, sao lưu, khôi phục và hỗ trợ sau phát hành.

Không nên chỉ dự trù chi phí công cụ. Công cụ tạo kết quả nhưng vẫn cần người hiểu phát hiện, xác minh, ưu tiên và khắc phục.

### 7.2. Đưa bảo mật vào lịch trình

Một lịch trình tham khảo:

| Mốc | Hoạt động bảo mật | Đầu ra cần có |
|---|---|---|
| Khởi động | Xác định phạm vi, tài sản, dữ liệu, bên liên quan và risk owner. | Phạm vi bảo mật và danh sách rủi ro ban đầu. |
| Planning | Xác định yêu cầu, khẩu vị rủi ro, nguồn lực và tiêu chí chấp nhận. | Kế hoạch bảo mật, backlog và kế hoạch xử lý rủi ro. |
| Thiết kế | Rà soát kiến trúc, luồng dữ liệu, mô hình đe dọa và kiểm soát. | Quyết định kiến trúc, yêu cầu kiểm soát và vấn đề cần xử lý. |
| Phát triển | Thực hiện thực hành lập trình an toàn, rà soát mã và quản lý thành phần. | Kết quả kiểm tra và hồ sơ khắc phục. |
| Kiểm thử | Kiểm thử chức năng bảo mật, tích hợp, cấu hình và xâm nhập theo phạm vi. | Báo cáo kiểm thử, phát hiện và xác nhận khắc phục. |
| Trước phát hành | Rà soát điều kiện go-live, quyền, log, sao lưu, ứng phó và rủi ro còn lại. | Hồ sơ phê duyệt phát hành và chấp nhận rủi ro nếu có. |
| Vận hành | Giám sát, rà soát quyền, vá lỗi, diễn tập và theo dõi KRI. | Báo cáo vận hành và cập nhật risk register. |

Thời điểm và mức độ hoạt động phải phù hợp quy mô, loại hệ thống và mức rủi ro. Một thay đổi nhỏ trong công cụ nội bộ không cần quy trình giống hệ thống thanh toán hoặc dịch vụ xử lý dữ liệu nhạy cảm; tuy nhiên, mọi dự án vẫn cần xác định mức bảo mật tối thiểu phù hợp.

### 7.3. Dự trù thời gian khắc phục

Kiểm thử có thể phát hiện lỗi sát ngày phát hành. Nếu lịch trình không có thời gian sửa và kiểm tra lại, nhóm có thể bị đặt vào lựa chọn phát hành với rủi ro chưa xử lý hoặc trì hoãn đột ngột. Planning nên dành thời gian cho:

- Phân loại phát hiện theo mức độ và phạm vi ảnh hưởng.
- Xác minh khả năng khai thác và tác động.
- Khắc phục, rà soát mã và cập nhật cấu hình.
- Kiểm thử hồi quy để tránh lỗi mới.
- Kiểm thử lại và xác nhận bằng chứng.
- Đánh giá rủi ro còn lại và xin phê duyệt khi cần.

## 8. Vai trò và cơ chế quản trị

Security planning cần có người chịu trách nhiệm ở cả phía nghiệp vụ và kỹ thuật. Nhóm an toàn thông tin tư vấn và kiểm tra; chủ sở hữu sản phẩm chịu trách nhiệm về mục tiêu và ưu tiên; lãnh đạo hoặc cấp được ủy quyền quyết định rủi ro vượt ngưỡng.

| Vai trò | Trách nhiệm trong planning |
|---|---|
| Nhà tài trợ dự án | Xác nhận mục tiêu, phạm vi, nguồn lực và xử lý xung đột ưu tiên. |
| Product owner/chủ nghiệp vụ | Xác định nhu cầu, dữ liệu, tác động và tiêu chí chấp nhận nghiệp vụ. |
| Project manager | Tích hợp công việc bảo mật vào phạm vi, lịch trình, ngân sách, phụ thuộc và báo cáo. |
| Security lead | Hướng dẫn đánh giá rủi ro, xác định yêu cầu, rà soát thiết kế và theo dõi phát hiện. |
| Kiến trúc sư | Đưa kiểm soát vào kiến trúc, luồng dữ liệu, danh tính và tích hợp. |
| Nhóm phát triển | Ước lượng và thực hiện yêu cầu bảo mật, lập trình an toàn và khắc phục lỗi. |
| QA/test lead | Lập kế hoạch kiểm thử bảo mật và tiêu chí xác nhận. |
| DevOps/SRE/vận hành | Xác định yêu cầu triển khai, giám sát, sao lưu, khôi phục và ứng phó. |
| Privacy/legal/compliance | Rà soát mục đích xử lý, quyền riêng tư, nghĩa vụ và hợp đồng. |
| Risk owner | Theo dõi kịch bản, đề xuất ứng phó và báo cáo rủi ro còn lại. |
| Người có thẩm quyền | Phê duyệt ngoại lệ hoặc chấp nhận rủi ro theo giới hạn được giao. |

### 8.1. Ví dụ phân công RACI

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người được tham vấn (Consulted) và người được thông báo (Informed). Mỗi hoạt động nên có một vai trò Accountable rõ ràng.

| Hoạt động | Product owner | Project manager | Security lead | Dev/QA/Ops | Risk owner/ủy quyền |
|---|---|---|---|---|---|
| Xác định mục tiêu và phạm vi | A | R | C | C | I |
| Nhận diện và phân tích rủi ro | C | R | R | C | A |
| Xác định yêu cầu bảo mật | A | R | R | C | I |
| Ước lượng nguồn lực và lịch | C | A/R | C | R | I |
| Triển khai kiểm soát | I | C | C | A/R | I |
| Xác nhận kiểm thử | C | I | C | A/R | I |
| Chấp nhận rủi ro còn lại | C | R | C | I | A |

Đây là ví dụ để điều chỉnh theo cơ cấu thực tế. Cần tránh tình trạng mọi người đều được ghi là Accountable hoặc không ai chịu trách nhiệm cuối cùng. Nếu vai trò pháp lý hoặc quản trị nội bộ yêu cầu một người khác phê duyệt, ma trận phải phản ánh đúng thẩm quyền.

## 9. Quản trị nhà cung cấp và thành phần bên thứ ba

Nhiều dự án sử dụng dịch vụ đám mây, nền tảng xác thực, thư viện mã nguồn mở, API đối tác hoặc đơn vị gia công. Việc sử dụng dịch vụ bên ngoài không loại bỏ trách nhiệm của tổ chức đối với dữ liệu và kết quả nghiệp vụ.

Trong planning, cần xác định:

- Nhà cung cấp xử lý dữ liệu nào và vì mục đích gì?
- Dịch vụ có quyền truy cập vào môi trường hoặc tài khoản nào?
- Có nhà thầu phụ hoặc vùng lưu trữ khác không?
- Cơ chế xác thực, mã hóa, ghi log và thông báo sự cố ra sao?
- Cam kết sẵn sàng, sao lưu, khôi phục và hỗ trợ là gì?
- Dữ liệu được trả lại hoặc xóa như thế nào khi kết thúc hợp đồng?
- Có quyền kiểm tra, nhận bằng chứng hoặc đánh giá độc lập phù hợp không?
- Phụ thuộc nhà cung cấp có phương án thay thế hoặc thoát dịch vụ không?

Rà soát nhà cung cấp cần diễn ra trước khi chốt thiết kế hoặc ký kết cam kết không thể đảo ngược. Hợp đồng và thỏa thuận xử lý dữ liệu cần xác định trách nhiệm, thông báo sự cố, quyền kiểm toán, lưu giữ, xóa và hỗ trợ khi có yêu cầu của cá nhân nếu áp dụng.

Với thành phần phần mềm bên thứ ba, dự án nên lập danh mục phụ thuộc, theo dõi phiên bản và nguồn, kiểm tra lỗ hổng, giấy phép và kế hoạch cập nhật. Các thành phần quan trọng cần có người sở hữu và quy trình xử lý khi nhà cung cấp ngừng hỗ trợ.

## 10. Bảo mật và quyền riêng tư trong yêu cầu dữ liệu

Planning cần xác định loại dữ liệu được thu thập, nguồn, mục đích, bên nhận, thời hạn lưu và cách cá nhân có thể thực hiện quyền. Những quyết định này ảnh hưởng đến kiến trúc, chi phí và rủi ro.

Các câu hỏi cần đặt ra:

- Dữ liệu nào thực sự cần thiết để cung cấp chức năng?
- Có thể dùng dữ liệu giả lập, tổng hợp hoặc đã loại bỏ định danh trong kiểm thử không?
- Mục đích xử lý và cơ sở phù hợp đã được xác định chưa?
- Thông báo quyền riêng tư có phản ánh đúng hoạt động không?
- Dữ liệu có được chia sẻ với nhà cung cấp hoặc chuyển qua biên giới không?
- Thời hạn lưu giữ, xóa, ẩn danh và xử lý bản sao đã được xác định chưa?
- Có cần đánh giá tác động quyền riêng tư trước khi triển khai không?
- Quy trình tiếp nhận yêu cầu truy cập, sửa hoặc xóa dữ liệu đã có chủ sở hữu chưa?

Tối thiểu hóa dữ liệu làm giảm phạm vi cần bảo vệ. Ví dụ, nếu hệ thống chỉ cần xác nhận khách hàng đủ điều kiện nhận ưu đãi, có thể chỉ cần lưu kết quả kiểm tra hoặc thuộc tính tối thiểu thay vì sao chép toàn bộ hồ sơ sang hệ thống mới, nếu điều đó phù hợp mục đích và nghĩa vụ áp dụng.

## 11. Thiết lập cổng quyết định và tiêu chí go/no-go

Các cổng quyết định (security gates) là điểm kiểm tra trước khi dự án chuyển sang giai đoạn tiếp theo. Chúng giúp bảo đảm các vấn đề bảo mật quan trọng được xem xét đúng thời điểm.

| Cổng | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Planning exit | Phạm vi, tài sản, rủi ro, yêu cầu, vai trò và nguồn lực đã rõ chưa? | Kế hoạch bảo mật, risk register, backlog và RACI. |
| Design approval | Kiến trúc và luồng dữ liệu đã xử lý các rủi ro trọng yếu chưa? | Sơ đồ kiến trúc, threat model, quyết định thiết kế và đánh giá tác động. |
| Build completion | Kiểm soát đã được triển khai theo yêu cầu chưa? | Kết quả rà soát mã, cấu hình, kiểm tra thành phần và log build. |
| Test exit | Các kiểm thử bảo mật cần thiết đã đạt chưa? Phát hiện còn mở được xử lý ra sao? | Báo cáo kiểm thử, ticket khắc phục và kết quả retest. |
| Release approval | Quyền, cấu hình, giám sát, sao lưu, ứng phó và rủi ro còn lại đã được phê duyệt chưa? | Checklist phát hành, kết quả kiểm thử, kế hoạch vận hành và quyết định chấp nhận rủi ro. |
| Operational handover | Nhóm vận hành có tài liệu, quyền, cảnh báo, runbook và người liên hệ chưa? | Biên bản bàn giao, runbook, cấu hình giám sát và kết quả diễn tập. |

### Tiêu chí go/no-go

Tiêu chí phát hành cần được thống nhất trước khi kiểm thử, tránh thay đổi ngưỡng chỉ vì dự án sắp đến hạn. Một bộ tiêu chí có thể bao gồm:

- Không còn phát hiện bảo mật trọng yếu chưa có phương án xử lý được phê duyệt.
- Các yêu cầu bắt buộc về xác thực, phân quyền, bảo vệ dữ liệu và ghi log đã được kiểm chứng.
- Lỗ hổng và ngoại lệ có chủ sở hữu, thời hạn và quyết định phù hợp.
- Sao lưu, khôi phục và phương án ứng phó đáp ứng yêu cầu nghiệp vụ.
- Quyền truy cập production được cấp theo nguyên tắc tối thiểu.
- Người vận hành nhận đủ tài liệu và đã diễn tập các tình huống cần thiết.
- Rủi ro còn lại nằm trong giới hạn chấp nhận hoặc được cấp có thẩm quyền phê duyệt.

Go/no-go phải dựa trên bằng chứng. Một cuộc họp đã diễn ra hoặc một hạng mục được đánh dấu hoàn thành không tự chứng minh yêu cầu đã đạt.

## 12. Hồ sơ và bằng chứng cần tạo trong planning

Hồ sơ planning giúp nhóm phối hợp và giúp tổ chức chứng minh quyết định được đưa ra có căn cứ. Tùy quy mô dự án, một số tài liệu có thể gộp chung, nhưng nội dung cốt lõi cần truy vết được.

| Hồ sơ | Nội dung | Mục đích |
|---|---|---|
| Security scope | Ranh giới, thành phần, môi trường và phụ thuộc. | Tránh bỏ sót tài sản hoặc kết nối. |
| Asset/data inventory | Tài sản, dữ liệu, chủ sở hữu, phân loại và luồng dữ liệu. | Xác định đối tượng cần bảo vệ. |
| Initial risk register | Kịch bản, likelihood, impact, kiểm soát và người phụ trách. | Ưu tiên và theo dõi rủi ro. |
| Security requirements | Yêu cầu bảo mật và tiêu chí kiểm thử. | Chuyển rủi ro thành công việc cụ thể. |
| Security plan | Hoạt động, nguồn lực, lịch trình, phụ thuộc và đầu ra. | Tích hợp bảo mật vào kế hoạch tổng thể. |
| RACI | Vai trò thực hiện, chịu trách nhiệm, tham vấn và nhận thông tin. | Làm rõ quyền hạn và trách nhiệm. |
| Supplier assessment | Dữ liệu, dịch vụ, kiểm soát, hợp đồng và rủi ro bên thứ ba. | Quản lý phụ thuộc ngoài tổ chức. |
| Privacy assessment | Mục đích, loại dữ liệu, tác động và quyền của cá nhân. | Xem xét quyền riêng tư từ thiết kế. |
| Gate criteria | Điều kiện chuyển giai đoạn và phát hành. | Bảo đảm quyết định dựa trên bằng chứng. |
| Risk acceptance record | Rủi ro còn lại, lý do, người phê duyệt và thời hạn. | Chứng minh quyết định chấp nhận rủi ro. |

### 12.1. Khả năng truy vết

Nên liên kết yêu cầu với rủi ro, kiểm soát, công việc triển khai, ca kiểm thử và bằng chứng. Ví dụ:

| Mã rủi ro | Yêu cầu | Công việc | Kiểm thử | Bằng chứng |
|---|---|---|---|---|
| R-01: truy cập trái phép hồ sơ | REQ-AUTH-04: kiểm tra quyền theo từng hồ sơ | TASK-218: bổ sung kiểm tra quyền ở API | TEST-AUTH-31: thử truy cập hồ sơ ngoài phạm vi | Báo cáo test và liên kết commit |
| R-02: lộ bí mật triển khai | REQ-SEC-09: lưu bí mật trong kho quản lý tập trung | TASK-231: chuyển khóa khỏi cấu hình ứng dụng | TEST-SEC-18: kiểm tra pipeline và gói phát hành | Kết quả quét và cấu hình pipeline |
| R-03: không khôi phục kịp thời | REQ-BCP-02: đáp ứng RTO/RPO được phê duyệt | TASK-245: thiết lập và diễn tập khôi phục | TEST-DR-07: diễn tập phục hồi | Biên bản diễn tập và thời gian thực tế |

Mã định danh trong bảng chỉ là ví dụ. Dự án cần dùng mã nhất quán trong hệ thống quản lý công việc và kho bằng chứng của mình. Khi một yêu cầu thay đổi, liên kết phải được cập nhật để người rà soát biết rủi ro và kiểm thử nào bị ảnh hưởng.

## 13. Ví dụ thực hành: lập kế hoạch bảo mật cho cổng dịch vụ khách hàng

Một doanh nghiệp chuẩn bị xây cổng trực tuyến để khách hàng gửi yêu cầu hỗ trợ, tải tài liệu và theo dõi trạng thái xử lý. Dự án có tích hợp với hệ thống quản lý khách hàng, dịch vụ email và nhà cung cấp đám mây.

### Bước 1: Xác định mục tiêu và phạm vi

Mục tiêu là cho phép khách hàng gửi và theo dõi yêu cầu, giảm thời gian xử lý và cung cấp lịch sử trao đổi. Phạm vi gồm giao diện web, API, cơ sở dữ liệu, kho tệp, xác thực, email và tích hợp CRM.

Tài sản quan trọng gồm hồ sơ khách hàng, tệp đính kèm, lịch sử trao đổi, tài khoản nhân viên hỗ trợ, khóa truy cập API và tính sẵn sàng của cổng dịch vụ.

### Bước 2: Nhận diện kịch bản rủi ro

| Mã | Kịch bản | Hậu quả |
|---|---|---|
| R-01 | Do API không kiểm tra quyền trên từng hồ sơ, khách hàng có thể xem yêu cầu của người khác bằng cách thay đổi mã tham chiếu. | Lộ thông tin cá nhân và nội dung trao đổi. |
| R-02 | Do nhân viên hỗ trợ có quyền truy cập rộng và tài khoản không được bảo vệ đầy đủ, tài khoản bị chiếm đoạt có thể bị dùng để tải dữ liệu khách hàng. | Lộ dữ liệu, chi phí ứng phó và ảnh hưởng niềm tin. |
| R-03 | Do kho tệp cho phép truy cập vượt phạm vi cần thiết, tệp đính kèm có thể bị truy cập trái phép. | Tiết lộ tài liệu khách hàng và thông tin nội bộ. |
| R-04 | Do cổng dịch vụ phụ thuộc vào nhà cung cấp email, sự cố kéo dài có thể làm thông báo không được gửi đúng hạn. | Khách hàng không nhận cập nhật và quy trình hỗ trợ bị chậm. |
| R-05 | Do dữ liệu kiểm thử lấy từ production chưa được giảm thiểu, thông tin khách hàng có thể xuất hiện trong môi trường phát triển. | Mở rộng phạm vi dữ liệu nhạy cảm và tăng nguy cơ lộ lọt. |

### Bước 3: Chuyển thành yêu cầu và công việc

| Rủi ro | Yêu cầu bảo mật | Công việc planning |
|---|---|---|
| R-01 | Kiểm tra quyền sở hữu và phạm vi truy cập ở mọi API đọc hoặc sửa hồ sơ. | Bổ sung kiểm thử truy cập chéo hồ sơ vào tiêu chí hoàn thành. |
| R-02 | MFA cho tài khoản nhân viên; quyền theo vai trò; rà soát tài khoản đặc quyền. | Ước lượng tích hợp danh tính, log truy cập và quy trình thu hồi quyền. |
| R-03 | Kho tệp riêng tư, quyền truy cập có thời hạn và kiểm tra quyền khi tải xuống. | Thiết kế cơ chế cấp liên kết an toàn và kiểm thử hết hạn. |
| R-04 | Giám sát gửi email, hàng đợi thử lại và kênh hỗ trợ thay thế. | Xác định SLA, cảnh báo và trách nhiệm phối hợp với nhà cung cấp. |
| R-05 | Dùng dữ liệu giả lập hoặc đã loại bỏ định danh trong môi trường kiểm thử. | Thêm yêu cầu dữ liệu kiểm thử và kiểm tra pipeline nạp dữ liệu. |

### Bước 4: Ước lượng nguồn lực và lịch

Project manager phối hợp security lead và các nhóm kỹ thuật để đưa rà soát kiến trúc, threat modeling, kiểm thử quyền, rà soát cấu hình kho tệp, kiểm thử nhà cung cấp và diễn tập ứng phó vào lịch. Ngân sách cần tính đến thời gian khắc phục phát hiện, công cụ kiểm tra và hỗ trợ vận hành sau phát hành.

### Bước 5: Xác định điều kiện phát hành

Trước go-live, nhóm yêu cầu kiểm thử truy cập chéo hồ sơ đạt, tài khoản nhân viên đã được bảo vệ, kho tệp không công khai, log và cảnh báo hoạt động, quy trình sao lưu được xác nhận, người vận hành nhận runbook và mọi rủi ro còn lại được xử lý hoặc phê duyệt.

### Bước 6: Ghi nhận rủi ro còn lại

Giả sử nhà cung cấp email chưa có kênh dự phòng hoàn chỉnh tại thời điểm phát hành. Risk owner cần ghi tác động, tần suất sự cố đã biết, biện pháp hiện có, thời hạn hoàn thiện dự phòng và ngưỡng cảnh báo. Người có thẩm quyền quyết định có thể phát hành trong điều kiện đó hay cần trì hoãn. Quyết định phải được lưu cùng bằng chứng và ngày xem xét lại.

Ví dụ cho thấy security planning tạo ra mối liên hệ giữa rủi ro, yêu cầu, công việc, kiểm thử và quyết định phát hành. Nhóm có thể theo dõi tiến độ bảo mật ngay trong công cụ quản lý dự án thay vì chờ một báo cáo tổng hợp vào cuối vòng đời.

## 14. Theo dõi tiến độ và hiệu quả security planning

Chỉ số giúp project manager và lãnh đạo biết kế hoạch bảo mật có đang đi đúng hướng hay không. Nên phân biệt chỉ số tiến độ (KPI) với chỉ số rủi ro (KRI).

| Chỉ số | Loại | Ý nghĩa |
|---|---|---|
| Tỷ lệ yêu cầu bảo mật có chủ sở hữu và tiêu chí kiểm thử | KPI | Đo mức độ sẵn sàng của yêu cầu. |
| Tỷ lệ rủi ro trọng yếu có kế hoạch xử lý và hạn hoàn thành | KPI | Đo mức độ hoàn thiện kế hoạch xử lý. |
| Số phát hiện nghiêm trọng quá hạn | KRI | Báo hiệu rủi ro chưa được xử lý có thể kéo dài. |
| Tỷ lệ kiểm thử bảo mật đạt ở lần đầu | KPI | Hỗ trợ theo dõi chất lượng triển khai, cần đọc cùng độ bao phủ kiểm thử. |
| Số ngoại lệ bảo mật sắp hết hạn | KRI | Cho biết quyết định chấp nhận rủi ro cần được xem xét lại. |
| Tỷ lệ phụ thuộc nhà cung cấp đã được đánh giá | KPI | Đo độ bao phủ rà soát chuỗi cung ứng. |
| Số thay đổi phạm vi làm phát sinh rủi ro mới | KRI | Báo hiệu giả định planning có thể không còn phù hợp. |
| Tỷ lệ diễn tập khôi phục đạt mục tiêu | KPI/KRI | Đo khả năng đáp ứng yêu cầu phục hồi và phát hiện khoảng trống. |

Mỗi chỉ số cần định nghĩa tử số, mẫu số, nguồn dữ liệu, tần suất báo cáo, người sở hữu và ngưỡng hành động. Ví dụ, “tỷ lệ yêu cầu bảo mật hoàn thành” cần làm rõ yêu cầu nào được tính, trạng thái nào được xem là hoàn thành và bằng chứng nào xác nhận.

Không nên chỉ dùng số lượng lỗi để đánh giá chất lượng bảo mật. Số phát hiện tăng có thể do kiểm thử tốt hơn; số phát hiện giảm có thể do phạm vi kiểm tra bị thu hẹp. Cần đọc chỉ số cùng độ bao phủ, mức độ rủi ro và xu hướng qua các kỳ.

## 15. Quản lý thay đổi trong khi dự án đang thực hiện

Planning dựa trên giả định về phạm vi, kiến trúc, dữ liệu, nhà cung cấp và cách vận hành. Những giả định này có thể thay đổi trong quá trình phát triển. Mỗi thay đổi đáng kể cần được xem xét về ảnh hưởng bảo mật.

Các thay đổi cần kích hoạt rà soát gồm:

- Thêm loại dữ liệu hoặc mục đích xử lý mới.
- Mở API hoặc dịch vụ ra mạng bên ngoài.
- Thay đổi nhà cung cấp, thư viện hoặc nền tảng hạ tầng.
- Thêm vai trò người dùng hoặc quyền truy cập đặc quyền.
- Thay đổi kiến trúc xác thực, mã hóa hoặc quản lý khóa.
- Thay đổi luồng dữ liệu, vùng lưu trữ hoặc bên nhận.
- Rút ngắn thời gian kiểm thử hoặc bỏ một cổng quyết định.
- Thay đổi RTO/RPO hoặc mức độ quan trọng của dịch vụ.

Quy trình quản lý thay đổi nên yêu cầu người đề xuất mô tả lý do, phạm vi, tác động, rủi ro mới, kiểm soát cần cập nhật và người phê duyệt. Nếu thay đổi làm tăng rủi ro vượt appetite, cần đưa lên cấp có thẩm quyền trước khi triển khai.

## 16. Những sai lầm thường gặp

**Đưa bảo mật vào quá muộn.** Khi thiết kế và hợp đồng đã chốt, thay đổi có thể tốn kém. Cần xác định rủi ro và yêu cầu từ lúc khởi động.

**Chỉ giao bảo mật cho nhóm security.** Nhóm security không thể tự quyết định mục tiêu nghiệp vụ, quyền truy cập, thời hạn lưu dữ liệu hoặc chấp nhận rủi ro. Cần có chủ sở hữu sản phẩm, kỹ thuật và risk owner.

**Viết yêu cầu không thể kiểm thử.** Cụm từ như “bảo mật tốt” không cho biết điều kiện đạt. Yêu cầu phải nêu phạm vi, hành vi mong muốn và bằng chứng.

**Không dành thời gian khắc phục.** Kiểm thử phát hiện vấn đề nhưng lịch trình không có thời gian sửa, dẫn đến quyết định phát hành thiếu cơ sở. Cần dự trù khắc phục và retest.

**Coi công cụ là kiểm soát hoàn chỉnh.** Có công cụ quét không đồng nghĩa đã quản lý lỗ hổng. Cần người xác minh, ưu tiên, xử lý và theo dõi kết quả.

**Bỏ qua nhà cung cấp và dữ liệu.** Rủi ro có thể nằm ở dịch vụ bên ngoài, bản sao dữ liệu hoặc quy trình xử lý của đối tác. Cần đưa các phụ thuộc vào phạm vi.

**Chấp nhận rủi ro không đúng thẩm quyền.** Nhóm dự án không nên tự chấp nhận rủi ro vượt ngưỡng. Quyết định cần có người phê duyệt, lý do và thời hạn.

**Không cập nhật kế hoạch khi phạm vi đổi.** Risk register và yêu cầu cũ có thể không còn phản ánh hệ thống mới. Cần rà soát lại khi thay đổi đáng kể.

**Thiếu bằng chứng.** Nếu không có phê duyệt, kết quả kiểm thử và hồ sơ vận hành, tổ chức khó chứng minh yêu cầu đã được đáp ứng. Cần xác định nơi lưu bằng chứng ngay từ planning.

## 17. Checklist security trong planning

### Phạm vi và bối cảnh

- [ ] Mục tiêu nghiệp vụ, người dùng và kết quả cần bảo vệ đã rõ.
- [ ] Ranh giới hệ thống, môi trường và tích hợp đã được xác định.
- [ ] Tài sản, dữ liệu, chủ sở hữu và phụ thuộc quan trọng đã được lập danh mục.
- [ ] Nhà cung cấp và thành phần bên thứ ba đã được nhận diện.
- [ ] Giả định và thông tin chưa xác minh đã có người phụ trách.

### Rủi ro và yêu cầu

- [ ] Các kịch bản rủi ro trọng yếu được mô tả theo nguyên nhân, sự kiện và hậu quả.
- [ ] Likelihood, impact và kỳ đánh giá có căn cứ.
- [ ] Khẩu vị rủi ro và tolerance liên quan đã được xác định.
- [ ] Yêu cầu bảo mật và quyền riêng tư được chuyển thành tiêu chí kiểm thử.
- [ ] Kiểm soát dự kiến được liên kết với kịch bản và mục tiêu giảm rủi ro.

### Nguồn lực và trách nhiệm

- [ ] Security lead, risk owner, chủ nghiệp vụ và người phê duyệt đã được xác định.
- [ ] RACI hoặc cơ chế phân công tương đương đã được thống nhất.
- [ ] Nhân lực, kỹ năng, công cụ, ngân sách và thời gian khắc phục đã được dự trù.
- [ ] Hoạt động bảo mật đã được đưa vào lịch trình và backlog.
- [ ] Phụ thuộc nhà cung cấp và điều khoản cần thiết đã được rà soát.

### Cổng quyết định và bằng chứng

- [ ] Cổng planning, design, test, release và handover có tiêu chí rõ.
- [ ] Điều kiện go/no-go được thống nhất trước khi kiểm thử.
- [ ] Yêu cầu liên kết được với rủi ro, công việc, kiểm thử và bằng chứng.
- [ ] Quy trình chấp nhận rủi ro còn lại và ngoại lệ đã rõ thẩm quyền.
- [ ] Nơi lưu hồ sơ, log, phê duyệt và kết quả kiểm thử đã được xác định.

### Theo dõi và thay đổi

- [ ] KPI/KRI có định nghĩa, nguồn, chủ sở hữu và ngưỡng hành động.
- [ ] Có lịch rà soát rủi ro và yêu cầu bảo mật định kỳ.
- [ ] Thay đổi về dữ liệu, kiến trúc, nhà cung cấp hoặc phạm vi kích hoạt rà soát.
- [ ] Kế hoạch bàn giao vận hành, giám sát, sao lưu và ứng phó đã được chuẩn bị.

## 18. Kết nối planning với các giai đoạn tiếp theo của Secure SDLC

Planning tạo nền tảng cho các giai đoạn sau. Yêu cầu bảo mật được xác định ở planning sẽ được cụ thể hóa trong thiết kế, triển khai trong phát triển, xác nhận trong kiểm thử, kiểm tra trước phát hành và duy trì trong vận hành.

Khi chuyển sang design, nhóm cần mang theo danh mục tài sản, kịch bản rủi ro, yêu cầu, giả định và quyết định đã phê duyệt. Khi chuyển sang build và test, từng yêu cầu cần có cách kiểm chứng. Khi chuẩn bị release, nhóm cần có bằng chứng kiểm thử, tình trạng phát hiện, kế hoạch vận hành và quyết định về rủi ro còn lại. Sau khi vận hành, kết quả giám sát và sự cố cần quay lại cập nhật risk register và kế hoạch sản phẩm.

Security trong planning có hiệu quả khi nhóm biết mình đang bảo vệ điều gì, vì sao cần kiểm soát, ai chịu trách nhiệm, cần nguồn lực nào và điều kiện nào cho phép tiếp tục. Cách làm này giúp dự án cân bằng mục tiêu kinh doanh với rủi ro an toàn thông tin, đồng thời tạo được hồ sơ minh bạch cho quyết định quản trị và kiểm toán.
