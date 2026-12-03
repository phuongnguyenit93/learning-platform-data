# Risk scenario

## 1. Risk scenario là gì?

Trong quản trị rủi ro an toàn thông tin, **risk scenario (kịch bản rủi ro)** mô tả một tình huống có thể xảy ra trong tương lai, trong đó một hoặc nhiều nguyên nhân dẫn đến sự kiện làm ảnh hưởng đến mục tiêu của tổ chức. Kịch bản cho biết điều gì có thể xảy ra, xảy ra với tài sản hoặc hoạt động nào, theo con đường nào và gây ra hậu quả gì.

Một kịch bản tốt giúp người đánh giá chuyển từ nhận định chung như “hệ thống có nguy cơ bị tấn công” sang một tình huống đủ cụ thể để phân tích khả năng xảy ra, mức độ ảnh hưởng và cách xử lý. Nó cũng giúp người quản lý hiểu vì sao một rủi ro cần được ưu tiên và bằng chứng nào hỗ trợ cho quyết định đó.

Ví dụ, câu “dữ liệu khách hàng có rủi ro” chưa phải là kịch bản hoàn chỉnh. Có thể diễn đạt cụ thể hơn:

> Kẻ tấn công chiếm được tài khoản của nhân viên hỗ trợ thông qua email lừa đảo. Do tài khoản chưa bật xác thực đa yếu tố và có quyền truy cập rộng, kẻ tấn công đăng nhập vào hệ thống chăm sóc khách hàng, tải xuống hồ sơ khách hàng và làm lộ thông tin cá nhân. Sự việc có thể dẫn đến khiếu nại, chi phí xử lý, nghĩa vụ thông báo và suy giảm niềm tin.

Kịch bản trên chỉ ra nguồn gây rủi ro, con đường tấn công, điều kiện khiến cuộc tấn công có thể thành công, tài sản bị ảnh hưởng và hậu quả đối với mục tiêu kinh doanh.

Trong module **SECURITY_GOVERNANCE_RISK**, kịch bản rủi ro là cầu nối giữa nhận diện tài sản, đánh giá rủi ro, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Việc mô tả kịch bản rõ ràng giúp tổ chức xác định ai chịu trách nhiệm, cần kiểm soát điều gì và cần lưu bằng chứng nào để giải trình quyết định.

## 2. Các thành phần của một kịch bản rủi ro

Một kịch bản an toàn thông tin thường có thể phân tích qua chuỗi **nguyên nhân – sự kiện – hậu quả**. Tùy tình huống, mỗi phần có thể gồm nhiều yếu tố.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Mục tiêu và tài sản | Điều gì cần được bảo vệ? Hoạt động nào cần duy trì? | Hồ sơ khách hàng và dịch vụ chăm sóc khách hàng |
| Nguồn hoặc tác nhân | Ai hoặc điều gì có thể khởi phát tình huống? | Kẻ tấn công bên ngoài, nhân viên mắc lỗi, nhà cung cấp gặp sự cố |
| Hành động hoặc nguyên nhân | Tác nhân làm gì, hoặc điều kiện nào tạo ra tình huống? | Gửi email lừa đảo, cấu hình sai quyền truy cập, làm hỏng thiết bị |
| Điểm yếu hoặc điều kiện thuận lợi | Vì sao hành động có thể thành công hoặc sự cố có thể phát sinh? | Thiếu xác thực đa yếu tố, quyền quá rộng, bản vá chậm |
| Sự kiện rủi ro | Điều gì thực sự xảy ra với tài sản hoặc hoạt động? | Truy cập trái phép và tải dữ liệu ra ngoài |
| Hậu quả | Mục tiêu nào bị ảnh hưởng và ảnh hưởng ra sao? | Lộ dữ liệu, vi phạm cam kết, phát sinh chi phí và mất niềm tin |
| Kiểm soát hiện có | Biện pháp nào đang ngăn ngừa, phát hiện hoặc giảm thiểu tình huống? | MFA, giám sát đăng nhập, giới hạn tải dữ liệu, quy trình ứng phó |

Không phải kịch bản nào cũng cần một tác nhân độc hại. Rủi ro có thể bắt nguồn từ lỗi thao tác, hỏng hóc thiết bị, mất điện, lỗi phần mềm, nhà cung cấp ngừng dịch vụ hoặc thay đổi môi trường vận hành. Khi đó, “nguồn gây rủi ro” có thể là một điều kiện kỹ thuật hay sự kiện bên ngoài thay vì một cá nhân hoặc nhóm tấn công.

### 2.1. Nguyên nhân, sự kiện và hậu quả

Ba khái niệm này cần được phân biệt:

- **Nguyên nhân** giải thích điều gì tạo điều kiện cho tình huống. Ví dụ: tài khoản dùng mật khẩu bị lộ, không có MFA và quyền truy cập không được rà soát.
- **Sự kiện rủi ro** là điều xảy ra trực tiếp. Ví dụ: người không có thẩm quyền đăng nhập và xem dữ liệu khách hàng.
- **Hậu quả** là tác động sau sự kiện. Ví dụ: thông tin cá nhân bị tiết lộ, tổ chức phải điều tra, thông báo và khắc phục.

Một nguyên nhân có thể dẫn đến nhiều sự kiện; một sự kiện cũng có thể gây ra nhiều hậu quả. Nếu các hậu quả có mức độ hoặc cách xử lý rất khác nhau, nên ghi nhận thành các kịch bản riêng để việc đánh giá và phân công trách nhiệm được rõ ràng.

### 2.2. Tác nhân, mối đe dọa và điểm yếu

**Tác nhân** là chủ thể hoặc nguồn có khả năng khởi phát hành động, chẳng hạn kẻ tấn công, nhân viên, đối tác hoặc nhà cung cấp. **Mối đe dọa** là khả năng hoặc tình huống có thể gây tác động bất lợi, chẳng hạn lừa đảo, mã độc, phá hoại, sai sót vận hành hay gián đoạn nguồn điện. **Điểm yếu** là thiếu sót có thể bị khai thác hoặc làm hậu quả trở nên nghiêm trọng hơn, chẳng hạn phần mềm chưa vá, cấu hình sai, quy trình thiếu bước xác nhận hoặc quyền truy cập quá rộng.

Không nên coi sự tồn tại của một điểm yếu là toàn bộ kịch bản. Câu “máy chủ chưa vá” chỉ nêu một điều kiện. Cần làm rõ ai hoặc điều gì có thể khai thác điểm yếu đó, sự kiện nào có thể xảy ra và mục tiêu nào sẽ bị ảnh hưởng.

## 3. Cấu trúc câu mô tả kịch bản

Có thể dùng mẫu sau để bắt đầu:

> Do **[nguồn/tác nhân]** thực hiện hoặc gây ra **[hành động/nguyên nhân]**, lợi dụng **[điểm yếu/điều kiện]** trên **[tài sản/quy trình]**, **[sự kiện rủi ro]** có thể xảy ra, dẫn đến **[hậu quả]** đối với **[mục tiêu]** trong **[bối cảnh/thời hạn]**.

Đây là khung hỗ trợ tư duy, không phải câu mẫu bắt buộc. Nếu tác nhân không xác định được, có thể mô tả nguồn hoặc điều kiện đã biết. Nếu một chi tiết chưa có bằng chứng, hãy ghi rõ đó là giả định hoặc điều chưa chắc chắn thay vì trình bày như sự thật.

Một kịch bản có thể được thể hiện bằng sơ đồ:

```mermaid
flowchart LR
    A[Nguyên nhân hoặc tác nhân] --> B[Điểm yếu hoặc điều kiện thuận lợi]
    B --> C[Sự kiện rủi ro]
    C --> D[Ảnh hưởng đến tài sản hoặc hoạt động]
    D --> E[Hậu quả đối với mục tiêu]
    F[Kiểm soát hiện có] -. ngăn chặn, phát hiện hoặc giảm tác động .-> B
    F -.-> C
    F -.-> D
```

Kiểm soát có thể tác động ở nhiều điểm. Ví dụ, đào tạo nhận diện email lừa đảo làm giảm khả năng người dùng thực hiện hành động nguy hiểm; MFA làm giảm khả năng đăng nhập trái phép; giám sát và cảnh báo giúp phát hiện sớm; sao lưu và kế hoạch khôi phục giúp giảm thời gian gián đoạn.

## 4. Cách xây dựng kịch bản rủi ro

Nên xây dựng kịch bản dựa trên mục tiêu, tài sản và bối cảnh hoạt động thực tế. Quy trình dưới đây có thể áp dụng cho một hệ thống, một quy trình nghiệp vụ hoặc một dịch vụ thuê ngoài.

### Bước 1. Xác định mục tiêu và phạm vi

Trước tiên, xác định hoạt động nào cần được bảo vệ và kết quả nào tổ chức cần duy trì. Mục tiêu có thể liên quan đến bảo mật, tính toàn vẹn, tính sẵn sàng, quyền riêng tư, tuân thủ, doanh thu, an toàn hoặc khả năng cung cấp dịch vụ.

Phạm vi cần đủ rõ để biết kịch bản áp dụng cho hệ thống, đơn vị, địa điểm, quy trình và khoảng thời gian nào. Ví dụ, “dịch vụ đặt hàng trực tuyến trong mùa cao điểm” có phạm vi rõ hơn “hệ thống công nghệ thông tin”. Phạm vi quá rộng khiến kịch bản khó đánh giá; phạm vi quá hẹp có thể bỏ qua chuỗi phụ thuộc quan trọng.

### Bước 2. Chọn tài sản hoặc hoạt động chịu ảnh hưởng

Xác định dữ liệu, ứng dụng, hạ tầng, thiết bị, nhân sự, nhà cung cấp hoặc quy trình có liên quan. Cần phân biệt tài sản trực tiếp gặp sự kiện với hoạt động kinh doanh cuối cùng chịu tác động.

Ví dụ, máy chủ cơ sở dữ liệu có thể là tài sản trực tiếp bị truy cập trái phép; dịch vụ chăm sóc khách hàng là hoạt động bị ảnh hưởng; khách hàng và tổ chức là các bên chịu hậu quả. Việc xác định đúng các mối liên hệ này giúp đánh giá tác động đầy đủ hơn.

### Bước 3. Xác định nguồn gây rủi ro và tình huống có thể xảy ra

Xem xét các nguồn phù hợp với bối cảnh: hành vi cố ý, sai sót con người, lỗi kỹ thuật, sự kiện môi trường, sự phụ thuộc vào bên thứ ba hoặc thay đổi trong hoạt động. Không cần liệt kê mọi mối đe dọa có thể tưởng tượng; hãy ưu tiên những tình huống có đường dẫn hợp lý đến tài sản và mục tiêu đang xét.

Nguồn thông tin có thể gồm lịch sử sự cố, cảnh báo bảo mật, kết quả kiểm thử, phát hiện kiểm toán, thay đổi kiến trúc, thông tin nhà cung cấp, phản ánh của người dùng và kinh nghiệm của nhóm vận hành. Ghi lại nguồn và thời điểm thu thập để người khác có thể kiểm tra.

### Bước 4. Mô tả điểm yếu và đường dẫn xảy ra

Giải thích các điều kiện cho phép tình huống tiến triển. Đường dẫn có thể gồm nhiều bước, ví dụ: email lừa đảo đến người dùng → người dùng nhập thông tin xác thực → kẻ tấn công đăng nhập → quyền truy cập cho phép xuất dữ liệu → dữ liệu rời khỏi môi trường kiểm soát.

Chỉ đưa vào các bước có ý nghĩa đối với đánh giá. Không cần viết thành hướng dẫn khai thác kỹ thuật chi tiết. Mục tiêu là làm rõ cơ chế rủi ro để tổ chức biết điểm nào có thể ngăn chặn, phát hiện hoặc giảm hậu quả.

### Bước 5. Xác định sự kiện và hậu quả

Viết rõ sự kiện chính, sau đó phân tích tác động lên các mục tiêu. Trong an toàn thông tin, cần xem xét ít nhất:

- **Bảo mật:** dữ liệu bị xem, sao chép hoặc tiết lộ trái phép.
- **Toàn vẹn:** dữ liệu hoặc cấu hình bị sửa đổi, xóa hay làm sai lệch.
- **Sẵn sàng:** hệ thống hoặc dữ liệu không thể sử dụng khi cần.
- **Quyền riêng tư và nghĩa vụ:** thông tin cá nhân bị xử lý sai, hoặc tổ chức không đáp ứng nghĩa vụ hợp đồng, pháp lý hay quy định nội bộ.
- **Hoạt động và tài chính:** quy trình bị gián đoạn, phát sinh chi phí, mất doanh thu hoặc cần nguồn lực khôi phục.
- **Uy tín và niềm tin:** khách hàng, đối tác hoặc cơ quan quản lý giảm mức độ tin cậy.

Không mặc định mọi kịch bản đều ảnh hưởng đến tất cả các chiều. Chỉ ghi nhận tác động có liên hệ hợp lý với sự kiện và mục tiêu.

### Bước 6. Ghi nhận kiểm soát hiện có và giả định

Liệt kê những biện pháp thực sự đang vận hành, phạm vi bao phủ và bằng chứng cho thấy chúng hoạt động. Một chính sách đã ban hành nhưng chưa triển khai không thể được xem như kiểm soát đang vận hành đầy đủ. Tương tự, việc mua một công cụ không chứng minh rằng cấu hình, giám sát và quy trình sử dụng công cụ đã hiệu quả.

Ghi rõ giả định như thời gian lưu log, số lượng người có quyền truy cập, mức độ phụ thuộc nhà cung cấp hoặc thời gian khôi phục dự kiến. Nếu giả định ảnh hưởng đáng kể đến kết quả, cần xác định cách kiểm chứng và người chịu trách nhiệm.

### Bước 7. Đánh giá, phân công và theo dõi

Sau khi mô tả kịch bản, đánh giá khả năng xảy ra và mức độ ảnh hưởng theo phương pháp mà tổ chức đã thống nhất. Gán người chịu trách nhiệm về rủi ro, xác định chủ sở hữu các biện pháp kiểm soát và ghi lại quyết định xử lý. Kịch bản cần được xem xét lại khi có thay đổi đáng kể về tài sản, mối đe dọa, điểm yếu, kiểm soát hoặc mục tiêu kinh doanh.

## 5. Đánh giá khả năng xảy ra và mức độ ảnh hưởng

Kịch bản là cơ sở để đánh giá rủi ro. Hai yếu tố thường được xem xét là **khả năng xảy ra (likelihood)** và **mức độ ảnh hưởng (impact)**.

Khả năng xảy ra phản ánh mức độ hợp lý hoặc tần suất dự kiến của kịch bản trong một khoảng thời gian và phạm vi xác định. Khi đánh giá, có thể xem xét mức độ phơi lộ, năng lực và cơ hội của tác nhân, mức độ phổ biến của kỹ thuật tấn công, lịch sử sự cố, điều kiện vận hành và hiệu quả của kiểm soát. Với rủi ro không do tấn công, có thể xem xét tần suất lỗi, độ tin cậy thiết bị, điều kiện môi trường và mức độ phụ thuộc.

Mức độ ảnh hưởng phản ánh hậu quả nếu kịch bản xảy ra. Cần xem xét quy mô dữ liệu hoặc dịch vụ bị ảnh hưởng, thời gian gián đoạn, khả năng khôi phục, nghĩa vụ phải thực hiện, chi phí, tác động đến khách hàng và uy tín. Một sự kiện ít xảy ra vẫn có thể cần ưu tiên nếu hậu quả rất nghiêm trọng.

Tổ chức có thể sử dụng thang định tính như Thấp – Trung bình – Cao – Rất cao, hoặc thang điểm định lượng nếu dữ liệu đủ tin cậy. Cần định nghĩa tiêu chí cho từng mức và thống nhất khoảng thời gian đánh giá. Không nên gán điểm chỉ dựa trên cảm giác hoặc tạo ra độ chính xác giả bằng các con số không có dữ liệu hỗ trợ.

Ma trận khả năng xảy ra và ảnh hưởng có thể hỗ trợ phân nhóm ưu tiên. Tuy nhiên, ma trận không thay thế việc giải thích kịch bản, xem xét nghĩa vụ bắt buộc hoặc ghi nhận các trường hợp có hậu quả đặc biệt. Hai kịch bản cùng điểm tổng hợp vẫn có thể cần cách xử lý khác nhau vì loại tài sản, nghĩa vụ và khả năng khôi phục khác nhau.

### 5.1. Rủi ro trước kiểm soát và rủi ro còn lại

Khi đánh giá, cần nói rõ đang xem xét trạng thái nào:

- **Rủi ro vốn có (inherent risk):** mức rủi ro khi chưa tính đến tác dụng của các kiểm soát liên quan.
- **Rủi ro hiện tại:** mức rủi ro trong điều kiện các kiểm soát hiện có đang được triển khai và vận hành.
- **Rủi ro còn lại (residual risk):** mức rủi ro vẫn tồn tại sau khi biện pháp xử lý đã được thực hiện hoặc sau khi tổ chức quyết định chấp nhận phần rủi ro đó.

Các thuật ngữ và cách tính có thể khác nhau giữa các phương pháp. Điều quan trọng là tổ chức phải định nghĩa nhất quán và nêu rõ cơ sở đánh giá. Không nên tự động trừ một số điểm cố định cho mỗi kiểm soát; cần xem kiểm soát thực sự làm giảm khả năng xảy ra, giảm hậu quả hay cải thiện khả năng phát hiện và khôi phục đến mức nào.

## 6. Ví dụ thực tế

### 6.1. Lộ dữ liệu khách hàng qua tài khoản bị chiếm quyền

**Bối cảnh:** Bộ phận hỗ trợ khách hàng sử dụng một ứng dụng có thể tra cứu và xuất hồ sơ khách hàng. Một số nhân viên làm việc từ xa và thường xuyên nhận email từ khách hàng, đối tác.

**Kịch bản:** Kẻ tấn công gửi email giả mạo thông báo công việc, dụ nhân viên nhập thông tin đăng nhập vào trang giả. Tài khoản bị chiếm quyền. Do tài khoản chưa bật MFA và được cấp quyền xuất dữ liệu rộng hơn nhu cầu công việc, kẻ tấn công đăng nhập từ thiết bị lạ và tải xuống hồ sơ khách hàng. Dữ liệu cá nhân có thể bị tiết lộ, dẫn đến điều tra, xử lý khiếu nại, chi phí khắc phục, nghĩa vụ thông báo và suy giảm niềm tin.

| Nội dung đánh giá | Nhận định minh họa |
|---|---|
| Tài sản và hoạt động | Hồ sơ khách hàng, ứng dụng hỗ trợ và quy trình chăm sóc khách hàng |
| Nguồn gây rủi ro | Kẻ tấn công bên ngoài |
| Điểm yếu | Thiếu MFA, quyền xuất dữ liệu rộng, giám sát đăng nhập chưa đầy đủ |
| Sự kiện | Tài khoản nhân viên bị chiếm quyền và dữ liệu bị tải xuống trái phép |
| Hậu quả | Mất bảo mật dữ liệu, chi phí xử lý, nghĩa vụ thông báo, ảnh hưởng uy tín |
| Kiểm soát có thể xem xét | MFA, nguyên tắc quyền tối thiểu, cảnh báo đăng nhập bất thường, giới hạn xuất dữ liệu, đào tạo chống lừa đảo |
| Bằng chứng cần thu thập | Cấu hình MFA, danh sách quyền, log đăng nhập, log xuất dữ liệu, kết quả kiểm thử và hồ sơ đào tạo |

Tổ chức cần xác minh liệu MFA có áp dụng cho mọi tài khoản, cảnh báo có được xử lý, quyền xuất dữ liệu có được rà soát và log có được lưu đủ lâu hay không. Chỉ khi có bằng chứng về phạm vi và hiệu lực của kiểm soát, người đánh giá mới có cơ sở điều chỉnh nhận định về rủi ro hiện tại.

### 6.2. Gián đoạn dịch vụ do mã độc mã hóa dữ liệu

**Bối cảnh:** Hệ thống xử lý đơn hàng phụ thuộc vào máy chủ ứng dụng, cơ sở dữ liệu và dịch vụ định danh. Một số máy chủ chưa được cập nhật đúng hạn; bản sao lưu được kết nối thường xuyên với môi trường vận hành.

**Kịch bản:** Mã độc xâm nhập qua một thiết bị đầu cuối bị nhiễm, sau đó lan đến máy chủ do phân đoạn mạng và kiểm soát quyền quản trị chưa đầy đủ. Mã độc mã hóa dữ liệu hoặc làm gián đoạn máy chủ xử lý đơn hàng. Do bản sao lưu cũng có thể bị truy cập từ môi trường bị xâm nhập và chưa có bằng chứng kiểm thử khôi phục gần đây, tổ chức có thể không khôi phục dịch vụ trong thời gian mục tiêu. Đơn hàng bị đình trệ, doanh thu bị ảnh hưởng và nhân viên phải xử lý thủ công.

Kịch bản này tập trung vào **tính sẵn sàng và khả năng khôi phục**. Những kiểm soát đáng xem xét gồm cập nhật bản vá, phân đoạn mạng, quản trị đặc quyền, bảo vệ thiết bị đầu cuối, sao lưu tách biệt, kiểm thử khôi phục và kế hoạch duy trì hoạt động. Việc có bản sao lưu chỉ là một phần của giải pháp; tổ chức cần chứng minh bản sao lưu có thể khôi phục đúng dữ liệu trong thời gian chấp nhận được.

### 6.3. Sai sót của nhà cung cấp làm lộ dữ liệu

**Bối cảnh:** Tổ chức thuê một nhà cung cấp lưu trữ và xử lý dữ liệu phục vụ một quy trình nghiệp vụ. Hợp đồng quy định trách nhiệm bảo vệ dữ liệu, nhưng tổ chức chưa nhận được báo cáo kiểm soát gần đây và chưa kiểm tra đầy đủ cấu hình chia sẻ dữ liệu.

**Kịch bản:** Nhân viên nhà cung cấp thay đổi cấu hình lưu trữ trong quá trình bảo trì và vô tình cho phép truy cập công khai. Công cụ quét trên Internet phát hiện tài nguyên có thể truy cập, khiến dữ liệu của tổ chức bị xem hoặc sao chép bởi người không có thẩm quyền. Tổ chức có thể phải điều tra phạm vi lộ lọt, yêu cầu nhà cung cấp khắc phục, thông báo cho bên liên quan và chịu ảnh hưởng đến uy tín.

Kịch bản này cho thấy rủi ro có thể phát sinh ngoài ranh giới kỹ thuật do tổ chức trực tiếp vận hành. Cần xem xét quyền và trách nhiệm trong hợp đồng, quy trình thông báo sự cố, bằng chứng cấu hình, cơ chế giám sát, quyền kiểm tra và phương án chuyển đổi hoặc chấm dứt dịch vụ.

## 7. Chọn mức độ chi tiết phù hợp

Một kịch bản quá chung chung không hỗ trợ quyết định; một kịch bản quá chi tiết lại khó quản lý và dễ biến thành tài liệu kỹ thuật dài. Có thể áp dụng các nguyên tắc sau:

1. **Gắn với mục tiêu cụ thể:** người đọc phải hiểu điều gì của tổ chức có thể bị ảnh hưởng.
2. **Có đường dẫn hợp lý:** giải thích được nguyên nhân dẫn đến sự kiện, không chỉ liệt kê tên mối đe dọa hoặc điểm yếu.
3. **Nêu hậu quả có ý nghĩa:** chỉ ra tác động lên dữ liệu, dịch vụ, nghĩa vụ hoặc hoạt động.
4. **Đủ chi tiết để chọn kiểm soát:** người phụ trách có thể xác định điểm cần ngăn ngừa, phát hiện, ứng phó hoặc khôi phục.
5. **Không gộp các tình huống khác bản chất:** nếu hai tình huống có đường dẫn, tác động, chủ sở hữu hoặc phương án xử lý khác nhau, nên tách chúng.
6. **Có thể cập nhật:** mô tả bằng ngôn ngữ dễ hiểu, có phạm vi và giả định rõ ràng để rà soát khi bối cảnh thay đổi.

Ví dụ, “mất dữ liệu” có thể bao gồm xóa nhầm, mã độc mã hóa, hỏng thiết bị và truy cập trái phép. Các tình huống này có nguyên nhân, khả năng xảy ra và biện pháp xử lý khác nhau, nên thường cần các kịch bản riêng. Ngược lại, không cần tạo một bản ghi mới cho mỗi email lừa đảo nếu chúng cùng dẫn đến một sự kiện, hậu quả và nhóm kiểm soát tương tự; có thể nhóm thành một kịch bản với các biến thể được ghi chú.

## 8. Đưa kịch bản vào hồ sơ rủi ro

Một hồ sơ kịch bản có thể sử dụng các trường sau. Tổ chức có thể điều chỉnh tên trường theo quy trình nội bộ, miễn là thông tin cần thiết vẫn được lưu và truy xuất.

```yaml
scenario_id: RSK-EXAMPLE-01
title: Chiếm quyền tài khoản hỗ trợ và làm lộ dữ liệu khách hàng
objective: Bảo vệ dữ liệu khách hàng và duy trì dịch vụ hỗ trợ
scope: Ứng dụng hỗ trợ khách hàng và tài khoản nhân viên
asset_or_process:
  - Hồ sơ khách hàng
  - Quy trình chăm sóc khách hàng
source: Kẻ tấn công bên ngoài
cause: Email lừa đảo dẫn đến lộ thông tin đăng nhập
weaknesses:
  - Tài khoản chưa bật MFA
  - Quyền xuất dữ liệu rộng hơn nhu cầu công việc
event: Tài khoản bị chiếm quyền và dữ liệu bị tải xuống trái phép
consequences:
  - Lộ thông tin cá nhân
  - Chi phí điều tra và khắc phục
  - Ảnh hưởng nghĩa vụ và uy tín
existing_controls:
  - Bộ lọc email
  - Nhật ký đăng nhập
likelihood: Trung bình
impact: Cao
risk_owner: Chủ sở hữu dịch vụ hỗ trợ khách hàng
control_owners:
  - Nhóm quản trị danh tính
  - Nhóm vận hành ứng dụng
assumptions:
  - Log đăng nhập được lưu và có thể truy xuất
evidence:
  - Cấu hình MFA
  - Báo cáo rà soát quyền
  - Nhật ký đăng nhập và xuất dữ liệu
treatment_decision: Cần giảm thiểu
review_date: 2026-12-03
```

Đây là dữ liệu minh họa để giải thích cấu trúc, không phải một bản ghi đã được đánh giá hoặc phê duyệt. Mức khả năng xảy ra, ảnh hưởng, chủ sở hữu, kiểm soát và ngày rà soát phải được xác nhận theo thực tế của tổ chức.

### 8.1. Ai tham gia xây dựng và phê duyệt?

Việc xây dựng kịch bản cần sự tham gia của những người hiểu tài sản, hoạt động và kiểm soát liên quan:

- **Chủ sở hữu tài sản hoặc quy trình** cung cấp thông tin về giá trị, cách sử dụng, phụ thuộc và hậu quả nghiệp vụ.
- **Chủ sở hữu rủi ro (risk owner)** chịu trách nhiệm điều phối đánh giá, xem xét mức rủi ro, đề xuất hoặc chấp thuận phương án xử lý trong phạm vi thẩm quyền.
- **Nhóm an toàn thông tin** hỗ trợ nhận diện mối đe dọa, điểm yếu, đường dẫn tấn công và kiểm soát kỹ thuật.
- **Chủ sở hữu kiểm soát (control owner)** xác nhận cách kiểm soát được triển khai, phạm vi vận hành và bằng chứng hiệu lực.
- **Lãnh đạo hoặc cấp có thẩm quyền** quyết định đối với rủi ro vượt ngưỡng chấp nhận, cần nguồn lực đáng kể hoặc ảnh hưởng đến mục tiêu quan trọng.

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm cần được ghi rõ. Người xây dựng kịch bản không nên tự coi các giả định của mình là bằng chứng đã được xác nhận.

### 8.2. Bằng chứng cần lưu

Hồ sơ rủi ro cần cho phép người khác hiểu vì sao kịch bản được đưa vào danh mục và vì sao tổ chức chọn mức đánh giá hoặc phương án xử lý. Tùy trường hợp, bằng chứng có thể gồm:

- Sơ đồ hệ thống, luồng dữ liệu, danh mục tài sản và phụ thuộc nhà cung cấp.
- Báo cáo sự cố, cảnh báo, kết quả quét lỗ hổng, kiểm thử bảo mật hoặc kiểm thử khôi phục.
- Cấu hình kiểm soát, danh sách quyền, nhật ký, báo cáo giám sát và hồ sơ rà soát định kỳ.
- Hợp đồng, thỏa thuận mức dịch vụ, yêu cầu pháp lý hoặc cam kết với khách hàng.
- Cơ sở đánh giá khả năng xảy ra và ảnh hưởng, giả định, ý kiến của các bên liên quan.
- Quyết định xử lý, phê duyệt chấp nhận rủi ro, người phê duyệt và ngày xem xét lại.

Với mỗi bằng chứng, nên ghi nguồn, thời điểm, phạm vi và người xác nhận. Bằng chứng cần được bảo vệ phù hợp vì log, báo cáo kiểm thử và hồ sơ khách hàng có thể chứa thông tin nhạy cảm.

## 9. Từ kịch bản đến phương án ứng phó

Kịch bản cần hỗ trợ quyết định xử lý. Tùy mức rủi ro, tổ chức có thể:

- **Giảm thiểu:** bổ sung hoặc cải thiện kiểm soát để giảm khả năng xảy ra hoặc giảm hậu quả. Ví dụ: bật MFA, giới hạn quyền, phân đoạn mạng, giám sát và kiểm thử khôi phục.
- **Tránh né:** thay đổi hoặc dừng hoạt động tạo ra rủi ro khi không thể chấp nhận mức phơi lộ. Ví dụ: ngừng sử dụng một tích hợp không còn được hỗ trợ.
- **Chia sẻ hoặc chuyển giao:** phân bổ một phần tác động thông qua hợp đồng, bảo hiểm hoặc thỏa thuận với bên khác. Việc chuyển giao không loại bỏ hoàn toàn trách nhiệm của tổ chức đối với dữ liệu và dịch vụ của mình.
- **Chấp nhận:** giữ lại rủi ro sau khi người có thẩm quyền hiểu và đồng ý với mức rủi ro, căn cứ và điều kiện chấp nhận.

Sau khi triển khai phương án, cần đánh giá lại cùng kịch bản để xác định rủi ro còn lại. Nếu biện pháp mới chỉ được lên kế hoạch hoặc chưa có bằng chứng vận hành, không nên ghi nhận toàn bộ mức giảm rủi ro như thể biện pháp đã hoạt động. Quyết định chấp nhận cần nêu người phê duyệt, thời hạn, điều kiện, biện pháp giám sát và thời điểm xem xét lại.

## 10. Những lỗi thường gặp khi viết kịch bản

| Lỗi | Vì sao gây khó khăn | Cách cải thiện |
|---|---|---|
| Chỉ ghi tên điểm yếu | Không cho biết sự kiện và hậu quả | Mô tả đường dẫn từ điểm yếu đến sự kiện và tác động |
| Chỉ ghi “bị hacker tấn công” | Không xác định tài sản, phương thức hoặc mục tiêu | Nêu nguồn, hành động, điều kiện và hậu quả cụ thể |
| Dùng hậu quả không có căn cứ | Làm sai lệch mức độ ảnh hưởng | Liên hệ hậu quả với dữ liệu, dịch vụ, nghĩa vụ và bằng chứng |
| Gộp nhiều tình huống khác nhau | Khó chấm điểm, phân công và chọn kiểm soát | Tách kịch bản khi đường dẫn hoặc cách xử lý khác bản chất |
| Coi kiểm soát trên giấy là kiểm soát hiệu quả | Đánh giá thấp rủi ro hiện tại | Kiểm tra triển khai, phạm vi, vận hành và bằng chứng |
| Không ghi giả định | Người đọc không biết kết luận phụ thuộc điều gì | Ghi giả định, mức độ chắc chắn và cách xác minh |
| Không có người chịu trách nhiệm | Kịch bản không được cập nhật hoặc xử lý | Gán risk owner và control owner rõ ràng |
| Không xác định thời điểm rà soát | Hồ sơ nhanh chóng lỗi thời | Đặt lịch rà soát và điều kiện kích hoạt rà soát đột xuất |

## 11. Rà soát và cập nhật kịch bản

Kịch bản không phải tài liệu chỉ lập một lần. Cần xem xét lại khi có một trong các thay đổi sau:

- Tổ chức đưa vào hệ thống, dữ liệu, dịch vụ hoặc nhà cung cấp mới.
- Kiến trúc, luồng dữ liệu, quyền truy cập hoặc cách vận hành thay đổi.
- Xuất hiện lỗ hổng, kỹ thuật tấn công, cảnh báo hoặc sự cố mới có liên quan.
- Kiểm soát bị thay đổi, ngừng hoạt động hoặc cho thấy hiệu lực thấp hơn dự kiến.
- Mục tiêu kinh doanh, nghĩa vụ hợp đồng, pháp lý hoặc mức chấp nhận rủi ro thay đổi.
- Kịch bản đã xảy ra hoặc có bằng chứng mới làm thay đổi đánh giá.

Khi cập nhật, cần lưu phiên bản hoặc lịch sử thay đổi, lý do điều chỉnh, người xác nhận và ảnh hưởng đến mức rủi ro cũng như quyết định xử lý. Nếu kịch bản không còn phù hợp, hãy ghi nhận lý do đóng hoặc thay thế để tránh xóa mất dấu vết của quyết định trước đó.

## 12. Bài tập thực hành

Một doanh nghiệp sử dụng dịch vụ lưu trữ đám mây để chia sẻ báo cáo với đối tác. Nhóm dự án thường tạo liên kết chia sẻ để gửi tài liệu nhanh. Một số liên kết được đặt ở chế độ “bất kỳ ai có liên kết đều có thể xem”; tổ chức chưa có quy trình rà soát liên kết định kỳ. Báo cáo có thể chứa thông tin giá, kế hoạch kinh doanh và dữ liệu liên hệ của đối tác.

Hãy viết một kịch bản rủi ro có thể xảy ra. Sau đó xác định:

1. Mục tiêu, tài sản và hoạt động chịu ảnh hưởng.
2. Nguồn gây rủi ro, nguyên nhân và điểm yếu.
3. Sự kiện rủi ro và các hậu quả có thể phát sinh.
4. Hai kiểm soát có thể giảm khả năng xảy ra hoặc giảm hậu quả.
5. Bằng chứng cần kiểm tra để xác định các kiểm soát đang hoạt động.
6. Người phù hợp để làm risk owner và người sở hữu các kiểm soát.

**Gợi ý đáp án:** Người không có thẩm quyền có thể nhận được liên kết chia sẻ bị phát tán hoặc đoán được, sau đó truy cập và tải báo cáo. Nguyên nhân gồm thiết lập chia sẻ quá rộng và thiếu rà soát; hậu quả có thể là tiết lộ thông tin kinh doanh, ảnh hưởng đàm phán, vi phạm cam kết bảo mật và mất niềm tin của đối tác. Kiểm soát có thể gồm giới hạn chia sẻ theo danh tính được xác thực, đặt thời hạn hết hiệu lực cho liên kết, cảnh báo chia sẻ công khai và rà soát quyền định kỳ. Bằng chứng cần kiểm tra gồm cấu hình mặc định, danh sách liên kết đang hoạt động, log truy cập, kết quả rà soát và hồ sơ xử lý ngoại lệ. Chủ sở hữu quy trình chia sẻ hoặc đơn vị sử dụng dịch vụ có thể làm risk owner; nhóm quản trị nền tảng và nhóm quản lý danh tính có thể là control owner tùy cơ cấu tổ chức.

## 13. Tự kiểm tra chất lượng kịch bản

Trước khi đưa kịch bản vào hồ sơ rủi ro, hãy kiểm tra các câu hỏi sau:

- [ ] Kịch bản gắn với một mục tiêu và phạm vi xác định.
- [ ] Tài sản hoặc hoạt động chịu ảnh hưởng đã được nêu rõ.
- [ ] Nguồn gây rủi ro, nguyên nhân và điều kiện thuận lợi được mô tả hợp lý.
- [ ] Sự kiện rủi ro được phân biệt với nguyên nhân và hậu quả.
- [ ] Hậu quả liên hệ được với mục tiêu, nghĩa vụ hoặc hoạt động của tổ chức.
- [ ] Kiểm soát hiện có được mô tả theo trạng thái thực tế và có thể kiểm chứng.
- [ ] Giả định và điểm chưa chắc chắn được ghi lại.
- [ ] Có người chịu trách nhiệm về rủi ro và người phụ trách kiểm soát.
- [ ] Kịch bản đủ cụ thể để đánh giá, chọn phương án ứng phó và theo dõi rủi ro còn lại.
- [ ] Có nguồn bằng chứng và thời điểm rà soát phù hợp.

Nếu chưa trả lời được một câu hỏi quan trọng, hãy bổ sung thông tin hoặc ghi rõ nội dung cần xác minh. Không nên che lấp khoảng trống bằng một mức điểm có vẻ chính xác.

## 14. Kết luận

Risk scenario mô tả cách một tình huống có thể phát sinh và ảnh hưởng đến mục tiêu của tổ chức. Kịch bản có giá trị khi làm rõ được nguyên nhân, điều kiện, sự kiện, hậu quả, kiểm soát và trách nhiệm liên quan. Khi được xây dựng nhất quán và gắn với bằng chứng, kịch bản giúp tổ chức đánh giá rủi ro có cơ sở, chọn biện pháp ứng phó phù hợp, xác định rủi ro còn lại và giải trình quyết định trong hoạt động quản trị cũng như kiểm toán.
