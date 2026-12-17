# Phân tích nguyên nhân rời bỏ từ hành vi và phỏng vấn

> **Trọng tâm bài học:** Kết hợp dấu vết hành vi với phỏng vấn để xác định nơi giá trị sử dụng bị đứt, thay vì chỉ liệt kê lý do người dùng không quay lại. **Nguyên tắc cốt lõi:** Tách quan sát khỏi diễn giải, kiểm tra lời giải thích cạnh tranh và chỉ chọn can thiệp có cách kiểm chứng kết quả giữ chân.

## Mục tiêu học tập

- Định nghĩa rời bỏ phù hợp với chu kỳ nhận giá trị của sản phẩm.
- Phân biệt sự kiện quan sát được, lời giải thích của người dùng và giả thuyết của đội sản phẩm.
- Chọn phân khúc, mốc thời gian và nhóm đối chiếu để đọc dữ liệu hành vi.
- Thiết kế phỏng vấn người đã rời bỏ mà không dẫn dắt họ xác nhận sẵn một giải pháp.
- Tổng hợp bằng chứng thành quyết định ưu tiên và phép kiểm chứng có thước đo rõ ràng.

Một biểu đồ giữ chân cho biết người dùng có quay lại hay không. Nó chưa cho biết vì sao họ không quay lại, liệu họ còn nhu cầu hay không, hoặc sản phẩm nên thay đổi điều gì. Nếu đồng nhất mọi lượt không trở lại với “trải nghiệm kém”, đội sản phẩm có thể xây thêm tính năng mà vẫn không giải quyết được lý do rời bỏ.

Trong quản lý sản phẩm, phân tích rời bỏ là công việc chuyển từ **tín hiệu mất người dùng** sang **giả thuyết có thể kiểm chứng về giá trị bị mất**, sau đó quyết định nên sửa sản phẩm, thay đổi cách tiếp cận khách hàng, điều chỉnh định vị hay chấp nhận một dạng kết thúc sử dụng tự nhiên. Dữ liệu hành vi giúp tìm nơi và thời điểm cần điều tra; phỏng vấn giúp hiểu bối cảnh, mục tiêu, lựa chọn thay thế và lý do đằng sau hành vi. Hai nguồn phải bổ sung và kiểm tra lẫn nhau.

## 1. Bối cảnh và đầu ra của việc điều tra

Đầu ra không nên là một danh sách chung chung như “giá cao, khó dùng, thiếu tính năng”. Một đầu ra có ích cần nêu được: **ai rời bỏ, rời bỏ lúc nào, không hoàn thành việc gì, trong hoàn cảnh nào, bằng chứng nào ủng hộ cách giải thích đó, còn điều gì chưa biết và nên kiểm tra bằng hành động nào**.

Ví dụ, “cần cải thiện onboarding” chưa đủ để lập lộ trình. Cụ thể hơn: “Ở nhóm quản lý cửa hàng mới, nhiều người hoàn thành cài đặt nhưng không tạo được báo cáo tồn kho đầu tiên. Dữ liệu cho thấy họ dừng sau bước nhập hàng; phỏng vấn cho thấy file xuất từ hệ thống cũ không khớp mẫu nhập. Cần kiểm chứng liệu hỗ trợ ánh xạ cột có giúp họ nhận giá trị ban đầu và tiếp tục sử dụng hay không”.

## 2. Định nghĩa rời bỏ trước khi tìm nguyên nhân

### 2.1. Không quay lại chưa chắc đã rời bỏ

Một ứng dụng dùng để khai thuế hằng năm không thể có cùng ngưỡng không hoạt động với công cụ lập lịch làm việc hằng tuần. Người dùng cũng có thể hoàn thành công việc một lần rồi không còn nhu cầu. Đó có thể là kết quả thành công, dù tỷ lệ quay lại thấp.

Một định nghĩa làm việc nên có năm thành phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đơn vị phân tích | Tài khoản cá nhân, tổ chức, thuê bao hay cửa hàng? |
| Hành vi giá trị | Hành động nào phản ánh việc người dùng thực sự nhận giá trị, không chỉ mở ứng dụng? |
| Điều kiện vào tập đo | Ai đã có cơ hội sử dụng và có nhu cầu liên quan? |
| Khoảng không hoạt động | Bao lâu không thực hiện hành vi giá trị thì được xem là có nguy cơ hoặc đã rời bỏ? |
| Cửa sổ quan sát | Dữ liệu đã đủ thời gian để kết luận cho từng đối tượng chưa? |

Trong sản phẩm cho doanh nghiệp, một nhân viên ngừng đăng nhập không đồng nghĩa tổ chức rời bỏ. Công việc của họ có thể được bàn giao cho đồng nghiệp. Cũng cần phân biệt **rời bỏ sử dụng**, **hủy gia hạn**, **mất doanh thu** và **giảm quy mô gói**. Những biến cố này liên quan nhưng không thay thế cho nhau.

### 2.2. Phân loại để tránh chẩn đoán sai

- **Không đạt giá trị ban đầu:** Người dùng đăng ký nhưng chưa bao giờ hoàn thành công việc cốt lõi. Vấn đề có thể nằm ở chất lượng thu hút, kỳ vọng, thiết lập hoặc khả năng sử dụng.
- **Ngừng dùng sau khi từng nhận giá trị:** Người dùng đã có kết quả, sau đó nhu cầu đổi, thói quen bị đứt, sản phẩm gặp lỗi hoặc lựa chọn khác phù hợp hơn.
- **Rời bỏ chủ động:** Người dùng quyết định không dùng hoặc không trả tiền nữa.
- **Rời bỏ không chủ động:** Thanh toán lỗi, mất quyền truy cập hoặc tài khoản tổ chức bị đóng dù người sử dụng vẫn muốn tiếp tục.
- **Tạm dừng hoặc hoàn thành tự nhiên:** Nghỉ mùa vụ, kết thúc dự án, đã giải quyết xong nhu cầu. Không nên mặc định cần kéo họ quay lại ngay.

Ngưỡng không hoạt động là một quy ước đo lường, không phải sự thật tuyệt đối về ý định. Đội sản phẩm nên giữ riêng nhãn “nguy cơ”, “không hoạt động theo định nghĩa” và “đã xác nhận ngừng dùng”. Khi có người quay lại, ghi nhận tái kích hoạt thay vì âm thầm sửa định nghĩa để làm đẹp kết quả.

## 3. Chuẩn bị dữ liệu hành vi đủ tin cậy

Trước khi phân tích sâu, kiểm tra xem tín hiệu rời bỏ có phải do cách thu thập dữ liệu hay không:

- Sự kiện giá trị có được ghi ở mọi nền tảng và phiên bản không?
- Tài khoản dùng nhiều thiết bị đã được nối đúng danh tính chưa? Có trộn tài khoản thử nghiệm, nhân viên hay bot không?
- Mốc thời gian đang dùng thời gian thực hiện hay thời gian dữ liệu đến hệ thống? Có hoạt động ngoại tuyến gửi muộn không?
- Một lần triển khai có đổi tên sự kiện, làm rơi dữ liệu hoặc ghi trùng không?
- Một tài khoản bị xóa hoặc ngừng theo dõi có đang bị coi nhầm là không hoạt động không?

Nếu đo doanh nghiệp ở cấp tổ chức, cần ánh xạ sự kiện của thành viên về đúng tổ chức. Nếu đo thuê bao, dữ liệu thanh toán phải phân biệt hủy theo yêu cầu, hết hạn thử, thanh toán thất bại và ngừng sử dụng. Chỉ nối dữ liệu thật sự cần thiết cho câu hỏi nghiên cứu, giới hạn người được truy cập và thời gian lưu giữ.

### 3.1. Xem đủ cửa sổ quan sát

Giả sử định nghĩa nhóm mới rời bỏ là “không có hành vi giá trị trong ngày 15–28 sau đăng ký”. Tại thời điểm chốt dữ liệu, chỉ tài khoản đã đi hết ngày 28 mới được phân loại theo tiêu chí này. Một tài khoản mới đăng ký 10 ngày chưa có kết quả cuối cùng; coi họ là rời bỏ sẽ làm sai tỷ lệ.

Đây là vấn đề **chưa quan sát đủ thời gian**. Cách đơn giản cho phân tích theo đoàn hệ là chỉ dùng những đoàn hệ đã hoàn tất cửa sổ đo. Nếu cần phân tích các thời gian theo dõi khác nhau, có thể dùng phân tích sống sót với hỗ trợ của người có chuyên môn; không tự xem các trường hợp chưa đủ thời gian là đã rời bỏ hoặc được giữ chân.

Khi dùng công cụ phân tích, kiểm tra cả quy tắc mẫu số và ô chưa đủ dữ liệu. [Tài liệu tính retention của Amplitude](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation) minh họa vì sao các khoảng chưa hoàn tất có thể làm thay đổi cách đọc tỷ lệ tổng hợp.

### 3.2. Không chỉ nhìn trung bình toàn sản phẩm

Phân tách theo những đặc điểm có lý do nghiệp vụ, chẳng hạn:

- Người chưa từng nhận giá trị so với người đã dùng đều đặn.
- Nhu cầu sử dụng, vai trò và quy mô tổ chức.
- Kênh thu hút, lời hứa trong chiến dịch và thời điểm đăng ký.
- Gói dịch vụ, thời gian sử dụng, nền tảng, phiên bản hoặc khu vực nếu có liên quan.

Ưu tiên nhóm đặc điểm đã tồn tại trước biến cố đang phân tích. Một nhãn được tạo sau khi rời bỏ, như “người đã xem trang hủy”, không phải cơ sở tốt để mô tả nguyên nhân ban đầu. Chia quá nhiều nhóm nhỏ cũng dễ tạo khác biệt ngẫu nhiên và rủi ro nhận diện cá nhân.

## 4. Đọc hành trình để hình thành giả thuyết

### 4.1. Ba góc nhìn bổ sung nhau

**Theo tuổi đời tài khoản:** Từ đăng ký đến hành vi giá trị đầu tiên, lần lặp lại đầu tiên và thời điểm giảm dùng. Góc nhìn này giúp nhận ra rời bỏ sớm hay mất giá trị sau một thời gian.

**Theo chuỗi hành động:** Người dùng làm gì trước khi dừng? Họ mắc ở bước nào, quay lại bước nào, gặp lỗi gì? Cần xem cả số người bắt đầu bước và số người hoàn thành, không chỉ số sự kiện tổng.

**Theo mốc rời bỏ:** Đặt ngày hủy hoặc ngày hoạt động cuối làm mốc để xem các tuần trước đó. Ví dụ, độ trễ tăng, tác vụ thất bại và số đồng nghiệp hoạt động giảm có xuất hiện trước khi người dùng hủy không?

Không lấy ngày hoạt động cuối để kết luận ngay rằng thao tác cuối cùng gây ra rời bỏ. Đó chỉ là điểm cuối được quan sát; nguyên nhân có thể hình thành trước đó rất lâu.

### 4.2. Dùng nhóm đối chiếu có ý nghĩa

So sánh người rời bỏ với người tiếp tục dùng có cùng nhu cầu, tuổi đời và cơ hội sử dụng càng tốt. Nếu người dùng lâu năm có tỷ lệ dùng một tính năng cao hơn người mới, chưa thể nói tính năng đó tạo ra giữ chân: họ có nhiều thời gian khám phá hơn và có thể khác ngay từ mức độ quyết tâm ban đầu.

Với một đặc điểm hành vi, nên hỏi lần lượt:

1. Đặc điểm đó có xuất hiện **trước** kết quả cần giải thích không?
2. Hai nhóm có cùng cơ hội thực hiện hành vi đó không?
3. Có yếu tố chung nào vừa khiến người dùng làm hành vi, vừa khiến họ tiếp tục sử dụng không?
4. Có thể kiểm tra bằng thiết kế can thiệp, thay vì chỉ quan sát thêm tương quan không?

Một mối liên hệ mạnh là chỗ tốt để điều tra. Nó chưa phải lệnh đưa tính năng liên quan lên đầu lộ trình.

### 4.3. Quy trình nối dữ liệu với quyết định

```mermaid
flowchart TD
    A["Chốt đơn vị, hành vi giá trị và cửa sổ đo"] --> B["Kiểm tra sự kiện và danh tính"]
    B --> C{"Dữ liệu đáng tin và đủ thời gian?"}
    C -->|Chưa| D["Sửa đo lường hoặc chờ đủ cửa sổ"]
    D --> B
    C -->|Rồi| E["So sánh nhóm và dựng giả thuyết cạnh tranh"]
    E --> F["Phỏng vấn người rời bỏ và trường hợp đối chiếu"]
    F --> G["Tách quan sát, lời kể và diễn giải"]
    G --> H{"Cơ chế đã có bằng chứng đủ dùng?"}
    H -->|Chưa| F
    H -->|Rồi| I["Chọn can thiệp và chốt chỉ số bảo vệ"]
    I --> J["Đo kết quả rồi giữ, sửa hoặc dừng can thiệp"]
    J --> E
```

Nhánh quay lại nghiên cứu không có nghĩa phải phỏng vấn vô hạn. Đội cần nêu rõ điều chưa biết nào có thể đổi quyết định; nếu chưa thể giải quyết, báo giới hạn bằng chứng và chọn bước nhỏ có thể đảo ngược. Nhánh sửa đo lường phải diễn ra trước khi dùng tỷ lệ rời bỏ để phân bổ nguồn lực.

## 5. Sản phẩm mẫu: hồ sơ phân tích rời bỏ cho sản phẩm lập lịch ca làm

Toàn bộ số liệu trong ví dụ này là dữ liệu giả định dùng để học, không phải chuẩn tham chiếu thị trường.

Một sản phẩm giúp quản lý cửa hàng lập và công bố lịch ca hằng tuần. Đội muốn tìm hiểu vì sao các cửa hàng mới ngừng sử dụng trước khi hình thành thói quen.

Quy ước nghiên cứu:

- Đơn vị phân tích: một cửa hàng mới đăng ký, loại tài khoản nội bộ và đăng ký trùng.
- Hành vi giá trị: công bố thành công một lịch ca, không phải chỉ mở trang soạn lịch.
- Đoàn hệ: 400 cửa hàng đăng ký trong cùng một giai đoạn và đều đã có đủ 28 ngày quan sát.
- Nhận giá trị ban đầu: công bố ít nhất một lịch ca trong ngày 1–14.
- Kết quả tại cuối cửa sổ: có hoặc không có lịch ca được công bố trong ngày 15–28.
- “Không hoạt động” ở đây chỉ là nhãn theo định nghĩa đo lường, chưa phải xác nhận cửa hàng đã bỏ sản phẩm vĩnh viễn.

| Hành vi ngày 1–14 | Có công bố lịch ngày 15–28 | Không công bố lịch ngày 15–28 | Tổng |
|---|---:|---:|---:|
| Đã công bố ít nhất một lịch | 168 | 72 | 240 |
| Chưa công bố lịch nào | 24 | 136 | 160 |
| Tổng | 192 | 208 | 400 |

Từ bảng này:

- Tỷ lệ đạt giá trị ban đầu là `240 / 400 = 60%`.
- Tỷ lệ có hành vi giá trị trong cửa sổ sau là `192 / 400 = 48%`.
- Trong nhóm đã nhận giá trị ban đầu, `72 / 240 = 30%` không còn công bố lịch ở cửa sổ sau.
- Trong nhóm chưa nhận giá trị ban đầu, `24 / 160 = 15%` vẫn đạt được giá trị muộn hơn.

Không nên gom 208 cửa hàng thành một vấn đề đồng nhất. Có 72 cửa hàng từng nhận giá trị rồi ngừng, còn 136 cửa hàng chưa đạt giá trị trong cả hai cửa sổ. Mỗi nhóm cần câu hỏi nghiên cứu khác nhau. Đồng thời, việc 24 cửa hàng kích hoạt muộn nhắc đội không nên tự động coi mọi người chưa kích hoạt ngày 14 là đã mất hoàn toàn.

### 5.1. Một dấu vết hành vi đáng điều tra

Trong 240 cửa hàng đã công bố lịch ban đầu, xét việc có mời thành công ít nhất một nhân viên trong ngày 1–14:

| Mời nhân viên trong ngày 1–14 | Có công bố lịch ngày 15–28 | Không công bố lịch ngày 15–28 | Tổng |
|---|---:|---:|---:|
| Có | 140 | 20 | 160 |
| Không | 28 | 52 | 80 |
| Tổng | 168 | 72 | 240 |

Tỷ lệ không hoạt động của hai nhóm là `20 / 160 = 12,5%` và `52 / 80 = 65%`. Chênh lệch là **52,5 điểm phần trăm**, không phải 52,5%. Đây là mối liên hệ đáng chú ý, nhưng chưa chứng minh “mời nhân viên làm giảm rời bỏ”.

Các giải thích cạnh tranh gồm:

- Việc mời giúp nhân viên xem lịch và phản hồi, khiến sản phẩm trở thành quy trình chung.
- Cửa hàng có quản lý quyết tâm triển khai hơn vừa mời nhân viên vừa dùng tiếp.
- Cửa hàng nhỏ không cần mời ai, nhưng cũng ít cần công cụ lập lịch phức tạp.
- Giao diện, gói dịch vụ hoặc lỗi quyền truy cập khiến một số nhóm khó mời hơn.

Cần đi từ bảng số liệu sang câu hỏi “quy trình lập và trao đổi lịch thực sự diễn ra thế nào”, không nhảy thẳng sang “buộc mọi người mời nhân viên”.

### 5.2. Ví dụ hoàn chỉnh: từ tín hiệu đến bản quyết định nghiên cứu

Để hoàn thiện hồ sơ, giả định đội đã đối chiếu sự kiện công bố lịch với dữ liệu vận hành và không thấy thiếu sự kiện trong đoàn hệ này. Một vòng phỏng vấn **giả định**, không phải nghiên cứu đã thực hiện ngoài thực tế, bổ sung các dấu vết sau:

| Nhóm được chọn có chủ đích | Số cuộc | Dấu vết dùng để hình thành cơ chế |
|---|---:|---|
| Không mời nhân viên, không hoạt động ở cửa sổ sau | 4 | Ba người vẫn lập lịch nhưng quay về nhóm chat; một người tạm đóng cửa hàng theo mùa. |
| Đã mời nhân viên, không hoạt động ở cửa sổ sau | 2 | Một người mô tả đường dẫn nhận lịch bị lỗi; một người đã kết thúc nhu cầu thuê nhân viên thời vụ. |
| Không mời nhân viên, vẫn công bố lịch | 2 | Một người tự làm một mình; một người vẫn chia sẻ ảnh lịch từ sản phẩm. |

Các số đếm này chỉ mô tả tám trường hợp được chọn, không cho biết tỷ lệ nguyên nhân trong 400 cửa hàng. Chưa có bằng chứng rằng cả ba người quay về nhóm chat đều gặp cùng một trở ngại hay một tính năng chia sẻ mới sẽ giữ chân họ.

**Sản phẩm đầu ra: bản quyết định PM sau vòng nghiên cứu**

| Trường cần bàn giao | Nội dung đã điền cho tình huống này |
|---|---|
| Vấn đề đo được | 72/240 cửa hàng đã công bố lịch ngày 1–14 không công bố lịch ngày 15–28, tương đương 30%. |
| Phạm vi ưu tiên | Cửa hàng vẫn có nhu cầu xếp ca hằng tuần và cần chia sẻ với nhiều nhân viên; không đồng nhất với nhóm chưa kích hoạt hoặc đã hết nhu cầu. |
| Giả thuyết cần kiểm chứng | Việc nhận và trao đổi lịch khó hòa vào quy trình hiện có khiến một số quản lý quay về nhóm chat, làm giá trị công bố lịch không được lặp lại. |
| Bằng chứng và giới hạn | Chênh lệch không hoạt động 52,5 điểm phần trăm và lời kể về nhóm chat giúp khoanh vùng. Trường hợp vẫn dùng mà không mời, mức quyết tâm triển khai và tính mùa vụ vẫn là giải thích cạnh tranh. |
| Quyết định hiện tại | Chưa triển khai bắt buộc mời nhân viên. Kiểm tra và sửa lỗi đường dẫn được xác minh; dùng nguyên mẫu để quan sát quản lý và người nhận hoàn thành việc chia sẻ lịch. |
| Trách nhiệm và bàn giao | PM giữ sổ giả thuyết và quyết định; nhà nghiên cứu tổng hợp ghi chép đã ẩn danh; phân tích dữ liệu xác minh cửa sổ, mẫu số và nhóm; thiết kế cùng kỹ thuật kiểm tra luồng nhận lịch. |
| Điều kiện sang thử nghiệm | Nguyên mẫu giải quyết được trở ngại cụ thể quan sát được; quyền xem lịch đã qua kiểm tra. Chốt trước mức cải thiện tối thiểu đáng triển khai, cỡ mẫu và thời gian theo năng lực, chi phí và độ biến động nền, không suy từ tám cuộc phỏng vấn. |
| Đặc tả phép kiểm chứng | Khóa điều kiện đủ vào cuối ngày 14 rồi phân bổ ngẫu nhiên theo cửa hàng; nhóm đối chiếu giữ luồng hiện tại. Kết quả chính là tỷ lệ công bố lịch ngày 15–28; cơ chế là tỷ lệ cửa hàng có ít nhất một người nhận xem được lịch trong cùng cửa sổ; bảo vệ gồm lỗi truy cập, công sức quản lý và lộ lịch sai người. |
| Quy tắc đọc kết quả | Chờ đủ cửa sổ, phân tích theo phân bổ ban đầu. Chỉ mở rộng khi bằng chứng đáp ứng quy tắc hiệu quả đã chốt và điều kiện an toàn; nếu chỉ số cơ chế tăng mà giữ chân chưa rõ, ghi nhận chưa đủ bằng chứng và điều tra tiếp, không đổi chỉ số chính. |

Các điều kiện nghiệm thu sau giúp biến hồ sơ thành hành động kiểm tra được:

| Given (điều kiện) | When (tình huống) | Then (kết quả phải có) |
|---|---|---|
| Một cửa hàng mới chưa đi hết ngày 28 | Đến ngày chốt báo cáo | Gắn nhãn chưa đủ quan sát; không đưa vào tỷ lệ không hoạt động ngày 15–28 của đoàn hệ đã hoàn tất. |
| Cửa hàng đã được phân bổ vào thử nghiệm | Quản lý không dùng luồng mới | Vẫn giữ cửa hàng trong nhóm được phân bổ khi tính kết quả; không chỉ tính người đã dùng tính năng. |
| Người nhận không có quyền xem một lịch | Mở đường dẫn chia sẻ | Không lộ nội dung lịch; hiển thị cách yêu cầu quyền phù hợp và ghi nhận lỗi truy cập không chứa nội dung nhạy cảm. |
| Có xác nhận lịch bị lộ sai người trong can thiệp | Đội đang đánh giá kết quả | Dừng phát tán can thiệp, xử lý sự cố và đánh giá lại an toàn trước khi cân nhắc mở rộng, dù lượt xem tăng. |

**Ba lựa chọn thiết kế quan trọng:**

1. **Giữ cấp cửa hàng xuyên suốt:** Quản lý có thể đổi thiết bị hoặc người phụ trách; đếm đăng nhập cá nhân sẽ nhầm bàn giao công việc với rời bỏ tổ chức.
2. **Dùng mẫu phỏng vấn có trường hợp ngược xu hướng:** Hai cửa hàng không mời nhưng vẫn dùng giúp bác bỏ ý tưởng “mời là điều kiện bắt buộc”, đồng thời chỉ ra các cách chia sẻ thay thế.
3. **Tách quyết định sửa lỗi khỏi tuyên bố nhân quả:** Lỗi quyền truy cập xác minh được đáng sửa theo tác động của nó; tác dụng dài hạn của luồng mới vẫn cần phép kiểm chứng riêng và chỉ số giữ chân.

**Nhánh biên:** Với cửa hàng tự làm một mình hoặc đã hết nhu cầu thời vụ, không ép mời đồng nghiệp để được coi là sử dụng thành công. Nếu các điều kiện này biết trước phân bổ, xác định phạm vi đủ điều kiện ngay từ đầu; nếu phát hiện sau phân bổ, ghi nhận để giải thích và phân tích bổ sung, không loại tùy tiện khỏi kết quả chính. Hồ sơ kết thúc ở quyết định kiểm chứng có giới hạn, không biến bằng chứng hiện có thành cam kết tăng giữ chân.

## 6. Chọn người phỏng vấn để hiểu cả điều thấy được và điều bị bỏ sót

Chỉ phỏng vấn người đang hoạt động sẽ tạo thiên lệch sống sót. Chỉ phỏng vấn người gửi khiếu nại lại nghiêng về người sẵn sàng lên tiếng. Người im lặng rời đi có thể gặp vấn đề khác hoàn toàn.

Với ví dụ trên, một đợt nghiên cứu ban đầu có thể chủ động tìm người ở các nhóm:

- Đã công bố lịch, sau đó không hoạt động; có và không mời nhân viên.
- Chưa từng công bố lịch trong cả hai cửa sổ.
- Vẫn công bố lịch đều, đặc biệt người không mời nhân viên nhưng vẫn thành công.
- Đã tạm dừng rồi quay lại hoặc đã xác nhận chuyển sang cách làm khác.

Có thể bắt đầu với một số cuộc ở mỗi nhánh quan trọng rồi bổ sung khi xuất hiện cơ chế mới hoặc bằng chứng trái chiều. Không có một số cuộc phỏng vấn cố định bảo đảm tìm đủ nguyên nhân. Mẫu chủ đích giúp khám phá cơ chế, **không đại diện thống kê cho toàn bộ 400 cửa hàng**.

Nên mời người rời bỏ gần đây để họ còn nhớ, nhưng không tạo áp lực quay lại hoặc giải thích quyết định. Nêu mục đích học về trải nghiệm, thời lượng, việc tham gia tự nguyện và cách sử dụng thông tin. Nếu ghi âm hoặc chia sẻ trích dẫn, xin phép rõ ràng. Không đặt việc nhận hỗ trợ hoặc quyền lợi đã cam kết thành điều kiện phải trả lời tích cực.

Với cả ghi chép lẫn bản ghi âm, cần thống nhất mục đích sử dụng, người được xem và cách lưu giữ trước khi thu thập. [Hướng dẫn ghi nhận nghiên cứu của GOV.UK](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions) có các bước thực hành về sự đồng ý và bảo vệ tư liệu.

## 7. Phỏng vấn về một lần sử dụng thật, không khảo sát ý kiến về giải pháp

### 7.1. Một khung trao đổi có thể áp dụng

**Mở đầu và bối cảnh công việc**

“Anh/chị phụ trách việc xếp ca như thế nào? Trước khi thử sản phẩm, cửa hàng dùng cách gì?”

**Tình huống khiến họ bắt đầu tìm giải pháp**

“Lần nào khiến anh/chị thấy cần thay đổi? Có chuyện gì xảy ra? Khi ấy anh/chị muốn cải thiện điều gì?”

**Tái dựng lần sử dụng cụ thể**

“Anh/chị có thể kể lại lần gần nhất lập lịch bằng sản phẩm, từ lúc bắt đầu đến lúc gửi lịch cho mọi người không?”

Hỏi tiếp về người tham gia, công cụ đi kèm, dữ liệu cần có, chỗ phải làm lại và cách họ biết công việc đã hoàn tất. Nếu họ đồng ý và phù hợp với quyền riêng tư, có thể xem một ví dụ đã che thông tin nhân viên; không yêu cầu dữ liệu nhạy cảm chỉ để làm cuộc phỏng vấn sinh động hơn.

**Khoảnh khắc thay đổi và lựa chọn thay thế**

“Sau lần đó điều gì xảy ra? Lần xếp ca tiếp theo anh/chị làm bằng cách nào? Điều gì khiến cách đó phù hợp hơn vào lúc ấy?”

**Kiểm tra cách hiểu và kết thúc**

“Tôi hiểu rằng anh/chị vẫn cần lập lịch, nhưng nhân viên không nhận được thông báo nên anh/chị quay về nhóm chat. Tôi hiểu đúng chưa? Có điều quan trọng nào tôi đang bỏ sót không?”

Khung này vận dụng cách đi từ câu hỏi mở đến ví dụ cụ thể, thay vì hỏi người tham gia mô tả cách họ “nên” làm. Có thể đối chiếu cách chuẩn bị và hỏi tiếp trong [GOV.UK: Using in-depth interviews](https://www.gov.uk/service-manual/user-research/using-in-depth-interviews).

### 7.2. Những câu hỏi dễ tạo câu trả lời sai lệch

| Tránh hỏi | Nên hỏi |
|---|---|
| “Có phải onboarding quá khó nên anh/chị bỏ không?” | “Ở lần đầu, anh/chị đã làm gì? Bước nào phải dừng lại hoặc tìm trợ giúp?” |
| “Nếu có nhắc mời nhân viên thì anh/chị sẽ dùng tiếp chứ?” | “Khi cần gửi lịch cho nhân viên, anh/chị đã làm thế nào? Vì sao chọn cách đó?” |
| “Anh/chị có thích tính năng xuất lịch không?” | “Lần gần nhất cần chia sẻ lịch ra ngoài, anh/chị đã làm gì?” |
| “Tại sao anh/chị không dùng đúng quy trình?” | “Quy trình thực tế của cửa hàng khác cách sản phẩm hỗ trợ ở chỗ nào?” |
| “Giảm giá có khiến anh/chị quay lại không?” | “Khi quyết định ngừng trả phí, anh/chị cân nhắc chi phí với kết quả nhận được ra sao?” |

Dự định tương lai dễ thay đổi, nhất là khi người trả lời muốn lịch sự. Một cam kết “có tính năng này tôi sẽ dùng” yếu hơn mô tả chi tiết về công việc họ đã thực hiện, chi phí họ đang chịu và cách họ đang giải quyết hiện tại.

Không cần tranh luận hay bảo vệ sản phẩm. Khi người dùng nói “không có tính năng X” nhưng sản phẩm thực ra đã có, đó vẫn là bằng chứng về khả năng tìm thấy, cách hiểu hoặc mức phù hợp của tính năng. Cần xác minh cơ chế, không sửa lời họ thành “người dùng không biết dùng”.

## 8. Tách bằng chứng khỏi diễn giải

Sau mỗi cuộc trao đổi, ghi theo cấu trúc đủ ngắn để đối chiếu:

| Lớp thông tin | Ví dụ minh họa giả định |
|---|---|
| Hành vi quan sát được | Cửa hàng A công bố hai lịch trong tuần đầu, sau đó không công bố thêm; có một lần gửi lời mời thất bại. |
| Lời kể | “Tôi gửi ảnh lịch vào nhóm chat vì mọi người không muốn tạo thêm tài khoản.” |
| Bối cảnh | Quản lý vẫn lập lịch hằng tuần; nhân viên chủ yếu trao đổi trong nhóm chat có sẵn. |
| Diễn giải tạm thời | Chi phí chuyển quy trình chia sẻ lớn hơn lợi ích họ cảm nhận. |
| Điều chưa biết | Nhân viên không muốn tạo tài khoản hay không nhận được lời mời? Có giới hạn quyền nào không? |
| Cách kiểm tra tiếp | Đối chiếu lỗi gửi, hỏi về lần nhận lời mời và thử luồng xem lịch không cần thiết lập phức tạp. |

Lời kể giải thích ý nghĩa chủ quan nhưng có thể thiếu chính xác về thời điểm. Log ghi hành động nhưng có thể bỏ sót việc làm ngoài sản phẩm. Khi hai nguồn mâu thuẫn, coi đó là câu hỏi nghiên cứu: có lỗi đo lường, nhầm tài khoản, cách hiểu sự kiện khác nhau hay ký ức không đầy đủ?

Một mô hình nguyên nhân hữu ích có thể viết thành chuỗi:

> Cần gửi lịch cho nhân viên → luồng nhận lịch đòi hỏi thêm nhiều bước → quản lý quay về nhóm chat → việc cập nhật tách khỏi sản phẩm → giá trị công bố lịch giảm → ngừng sử dụng.

Chuỗi này vẫn là giả thuyết. Mỗi mũi tên cần có bằng chứng hoặc một cách kiểm chứng; không chỉ nối các sự kiện bằng câu chuyện nghe hợp lý.

Khi phân tích cùng đội, gom những quan sát tương tự rồi mới viết phát hiện và hành động, giữ đường truy ngược tới ghi chép gốc. [GOV.UK: Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session) trình bày quy trình tổng hợp này.

## 9. Tổng hợp nguyên nhân và đánh giá độ chắc chắn

### 9.1. Mã hóa theo cơ chế, không chỉ theo từ khóa

Có thể bắt đầu với các nhóm như: không có nhu cầu phù hợp, chưa nhận giá trị, giá trị không đủ bù chi phí, khó chuyển quy trình, lỗi chất lượng, mất quyền truy cập, thay đổi hoàn cảnh và lựa chọn cạnh tranh. Sau đó điều chỉnh theo dữ liệu thực tế.

“Đắt” không phải lúc nào cũng là vấn đề giá niêm yết. Nó có thể có nghĩa “cửa hàng chỉ dùng một chức năng”, “mất nhiều giờ nhập dữ liệu” hoặc “không chứng minh được lợi ích với người duyệt ngân sách”. Tương tự, “thiếu tính năng” có thể che một quy trình ngoại lệ rất quan trọng hoặc chỉ là ý tưởng mà người dùng chưa từng cần làm.

Cho phép nhiều nguyên nhân trên một trường hợp. Có thể ghi yếu tố khởi phát, yếu tố tích tụ và yếu tố khiến họ không quay lại. Không ép mỗi người vào đúng một nhãn rồi cộng tỷ lệ như các nhóm loại trừ nhau.

### 9.2. Bảng bằng chứng dẫn tới quyết định

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng ngược hoặc lỗ hổng | Bước tiếp theo |
|---|---|---|---|
| Chia sẻ lịch khó khiến quy trình không được duy trì | Nhóm không mời có tỷ lệ không hoạt động cao; một số cuộc phỏng vấn mô tả việc quay về nhóm chat | Cửa hàng nhỏ có thể không cần mời; chưa biết người nhận có thực sự xem lịch không | Kiểm tra luồng nhận lịch và thử hỗ trợ chia sẻ ở nhóm phù hợp |
| Lỗi kỹ thuật ngăn người dùng quay lại | Một số trường hợp có sự kiện lỗi trước khi dừng | Chưa rõ tần suất lỗi ở nhóm vẫn dùng; lỗi có thể không nghiêm trọng | So sánh mức phơi nhiễm, mức tác động và tái hiện lỗi |
| Người dùng đã hết nhu cầu theo mùa | Lời kể có kế hoạch đóng cửa tạm thời | Không giải thích được các cửa hàng vẫn hoạt động và chuyển sang công cụ khác | Tách nhóm mùa vụ, tránh chiến dịch kéo quay lại đại trà |

Không dùng số người nhắc đến một chủ đề trong mẫu phỏng vấn nhỏ làm tỷ lệ nguyên nhân của toàn bộ khách hàng. Có thể viết “4 trong 9 người được phỏng vấn ở nhóm này mô tả…” để minh bạch mẫu, nhưng không suy ra “44% người rời bỏ vì lý do này”. Nếu cần ước lượng quy mô, dùng khảo sát hoặc dữ liệu bổ sung với thiết kế mẫu và sai số phù hợp.

Độ chắc chắn tăng khi có trình tự thời gian hợp lý, nhiều nguồn độc lập, ví dụ cụ thể và kiểm tra được các giải thích cạnh tranh. Một câu trích dẫn rất xúc động hoặc một bảng tương quan rất lớn đều chưa đủ riêng lẻ để kết luận nhân quả.

## 10. Chuyển nghiên cứu thành ưu tiên và phép kiểm chứng

Nên ưu tiên theo ba lớp, không chỉ theo số lượt phàn nàn:

1. **Mức liên quan tới chiến lược:** Nhóm này có phải người dùng mục tiêu và nhu cầu sản phẩm cam kết giải quyết không?
2. **Quy mô và mức thiệt hại:** Bao nhiêu người có thể gặp, mất bao nhiêu giá trị, có vấn đề chất lượng nghiêm trọng cần xử lý ngay không?
3. **Khả năng can thiệp và bằng chứng:** Đội có thể thay đổi cơ chế nào, chi phí ra sao và có thể học được gì từ một thử nghiệm nhỏ?

Nếu chưa chắc cơ chế, ưu tiên bước kiểm chứng rẻ và đảo ngược được. Nếu đã xác nhận lỗi ngăn hoàn thành công việc, không nhất thiết chờ một thử nghiệm tăng trưởng mới sửa. Nếu sản phẩm thu hút sai người, chỉnh lời hứa hoặc kênh thu hút có thể hợp lý hơn việc nhét thêm tính năng.

### 10.1. Viết một giả thuyết hành động đầy đủ

> Với cửa hàng mới có nhiều nhân viên và đã công bố lịch đầu tiên, nếu việc nhận lịch thuận tiện hơn giúp đưa trao đổi lịch vào quy trình chung, thì một luồng chia sẻ đơn giản hơn sẽ làm tăng tỷ lệ cửa hàng công bố lịch ở ngày 15–28. Việc tăng số lời mời gửi đi chỉ là tín hiệu trung gian, không phải kết quả cuối cùng.

Phép kiểm chứng cần xác định trước:

- **Đối tượng đủ điều kiện:** Chỉ nhóm thực sự có nhu cầu chia sẻ, không tự ép toàn bộ người dùng vào luồng mới.
- **Can thiệp:** Một thay đổi rõ ràng, chẳng hạn cải thiện cách người được mời mở và hiểu lịch; không đồng thời đổi giá, ưu đãi và toàn bộ onboarding rồi kết luận riêng tác dụng của chia sẻ.
- **Đơn vị phân bổ:** Nếu nhân viên trong cùng cửa hàng ảnh hưởng lẫn nhau, phân bổ ở cấp cửa hàng để hạn chế trộn trải nghiệm.
- **Chỉ số chính:** Tỷ lệ cửa hàng đủ điều kiện có công bố lịch trong ngày 15–28; giữ cố định định nghĩa và mẫu số giữa các nhóm.
- **Chỉ số cơ chế:** Tỷ lệ người nhận xem được lịch hoặc hoàn tất bước liên quan, không chỉ số lần bấm nút mời.
- **Chỉ số bảo vệ:** Lỗi truy cập, thời gian quản lý bỏ ra, khiếu nại, lời mời ngoài ý muốn và rủi ro lộ thông tin lịch.
- **Thời gian và quy tắc đọc kết quả:** Đủ thời gian quan sát chu kỳ dùng và đủ mẫu theo mức thay đổi cần phát hiện; không dừng sớm chỉ vì có vài ngày đẹp.

Phân tích kết quả theo phân bổ ban đầu của thử nghiệm để tránh chỉ giữ lại những người đã làm đúng luồng. Nếu không thể phân bổ ngẫu nhiên, mô tả rõ cách chọn nhóm đối chiếu và giới hạn suy luận. So sánh trước–sau đơn thuần có thể bị nhiễu bởi mùa vụ, thay đổi kênh thu hút hoặc hoạt động chăm sóc khách hàng diễn ra cùng lúc.

Một thử nghiệm cho thấy lời mời tăng nhưng giữ chân không đổi là kết quả học được, không phải lý do đổi chỉ số chính sau khi xem dữ liệu. Có thể cơ chế giả định sai, thay đổi chưa đủ mạnh hoặc cửa sổ đo chưa phù hợp; cần phân biệt các khả năng bằng bằng chứng, không mặc định “cần làm thêm tính năng”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng “không đăng nhập bảy ngày” cho mọi sản phẩm. | Nhầm nhịp truy cập với chu kỳ nhận giá trị; người dùng theo tháng bị báo rời bỏ quá sớm. | Sai: gắn nhãn theo số lần mở. Đúng: xác định hành vi giá trị, nhịp công việc và cửa sổ đủ quan sát cho từng nhu cầu. |
| Gộp người chưa kích hoạt với người từng dùng rồi dừng. | Trộn rào cản thiết lập với rào cản duy trì quy trình; giải pháp không rõ phục vụ ai. | Giữ ít nhất hai nhóm và mẫu số riêng; ở mục 5 báo 72/240 cho mất giá trị sau kích hoạt, không gọi cả 208/400 là cùng một nguyên nhân. |
| Thấy nhóm mời nhân viên giữ chân cao rồi bắt mọi người mời. | Có thể do mức quyết tâm triển khai hoặc quy mô cửa hàng, chưa phải tác động của lời mời. | Lập giả thuyết cạnh tranh, tìm người không mời vẫn thành công và kiểm chứng can thiệp ở nhóm có nhu cầu chia sẻ. |
| Chỉ gọi người từng gửi khiếu nại hoặc đang dùng tích cực. | Bỏ sót người im lặng rời đi; kết luận nghiêng về tiếng nói dễ tiếp cận. | Lập ma trận tuyển từ tập đủ điều kiện, gồm rời bỏ im lặng và trường hợp đối chiếu; ghi nhóm chưa tiếp cận được vào giới hạn nghiên cứu. |
| Hỏi “Nếu thêm X thì anh/chị có ở lại không?” rồi coi “có” là bằng chứng. | Câu hỏi dẫn dắt và lời hứa giả định không tái dựng được cơ chế rời bỏ. | Hỏi lần gần nhất họ làm công việc, bước bị gián đoạn, công cụ thay thế và điều xảy ra sau đó; sau khi hiểu cơ chế mới thử giải pháp. |
| Viết “4/9 người được hỏi vì giá nên 44% khách hàng rời bỏ vì giá”. | Mẫu chủ đích nhỏ không đại diện; nhãn “giá” còn có thể che chi phí thời gian hoặc ít giá trị. | Báo đúng phạm vi 4/9 trường hợp được hỏi, giữ diễn giải tạm thời và dùng thiết kế đo bổ sung nếu cần ước lượng quy mô. |
| Tuyên bố thành công khi lời mời tăng, dù công bố lịch không đổi. | Tối ưu tín hiệu trung gian, đổi tiêu chí sau khi xem dữ liệu và có thể tạo thêm làm phiền. | Chốt kết quả chính, cơ chế và bảo vệ trước can thiệp; báo riêng từng loại, không thay kết quả giữ chân bằng lượt bấm. |

## Bài thực hành

Các tình huống sau độc lập, dữ liệu đều giả định. Làm từ Bài 1 đến Bài 5 để đi từ tính toán đến xử lý ngoại lệ và quyết định tổng hợp.

### Bài 1. Tách kích hoạt khỏi mất giá trị sau kích hoạt

Một công cụ báo cáo chi phí có 120 tổ chức mới, tất cả đủ 28 ngày quan sát. Trong ngày 1–14, 90 tổ chức gửi thành công báo cáo đầu tiên; trong số 90 tổ chức này, 27 không gửi báo cáo nào ở ngày 15–28. Yêu cầu: tính tỷ lệ kích hoạt, tỷ lệ không hoạt động sau kích hoạt và tỷ lệ tiếp tục có hành vi giá trị trong nhóm đã kích hoạt; viết một câu mô tả vấn đề không gán nguyên nhân. Không suy đoán hành vi cửa sổ sau của 30 tổ chức còn lại.

### Bài 2. Xử lý cửa sổ chưa hoàn tất

Một báo cáo gộp 150 cửa hàng mới: 100 cửa hàng đã đủ 28 ngày, trong đó 30 không công bố lịch ở ngày 15–28; 50 cửa hàng chỉ mới ở ngày thứ 10 và chưa công bố lịch lần nào. Đội báo “80/150 cửa hàng đã rời bỏ”. Yêu cầu: chỉ ra lỗi, tính tỷ lệ không hoạt động hợp lệ cho cửa sổ ngày 15–28 và viết cách hiển thị nhóm chưa đủ quan sát mà không coi họ là đã giữ chân.

### Bài 3. Giải quyết bằng chứng chưa khớp

Với một cửa hàng đã được gắn nhãn không hoạt động, log cho thấy quản lý công bố lịch ở ngày 7 và gặp lỗi lời mời ở ngày 8. Người quản lý kể: “Tôi không cần app nữa”; khi hỏi thêm, họ nói tuần sau vẫn lập lịch bằng bảng tính và gửi ảnh vào nhóm chat. Chưa biết họ đã thử gửi lời mời lại hay chưa. Yêu cầu: lập bảng tách quan sát, lời kể, diễn giải và điều chưa biết; đề xuất hai giả thuyết cạnh tranh, mỗi giả thuyết kèm một bước xác minh; viết hai câu hỏi tiếp theo trung lập.

### Bài 4. Đọc kết quả và xử lý ngoại lệ an toàn

Thử nghiệm chia sẻ lịch phân bổ ngẫu nhiên theo cửa hàng, mỗi nhóm 60 cửa hàng đủ điều kiện và đủ cửa sổ ngày 15–28. Nhóm cũ có 36 cửa hàng công bố lịch và 30 cửa hàng có ít nhất một người nhận xem được lịch; nhóm mới tương ứng là 39 và 48. Đội xác nhận một sự cố ở nhóm mới: người không có quyền đã xem được nội dung lịch. Yêu cầu: tính hai tỷ lệ và chênh lệch điểm phần trăm cho từng chỉ số; phân loại kết quả chính, cơ chế, bảo vệ; đưa ra quyết định trước mắt và hai điều cần kiểm tra trước khi nói can thiệp cải thiện giữ chân. Không tính hay khẳng định ý nghĩa thống kê khi chưa chọn phương pháp suy luận.

### Bài 5. Tổng hợp một đề xuất điều tra rời bỏ

Dùng hai bảng số liệu ở mục 5. Đội chỉ có khả năng thực hiện một đợt nghiên cứu ngắn trước khi quyết định ưu tiên tháng tới; chưa có kết quả phỏng vấn của mục 5.2. Nộp một bản đề xuất gồm sáu phần:

1. Viết một câu mô tả vấn đề, có đơn vị, nhóm người và cửa sổ thời gian; không dùng một nguyên nhân chưa được kiểm chứng làm sự thật.
2. Tính số và tỷ lệ không hoạt động trong nhóm đã nhận giá trị ban đầu. Giải thích vì sao không nên gộp nhóm này với người chưa từng công bố lịch.
3. Viết ba giả thuyết cạnh tranh giải thích mối liên hệ giữa mời nhân viên và tiếp tục dùng.
4. Chọn ít nhất ba nhóm cần phỏng vấn, nêu lý do có một nhóm đối chiếu hoặc trường hợp đi ngược xu hướng.
5. Soạn năm câu hỏi về hành vi thực tế, không nhắc sẵn giải pháp “bắt buộc mời nhân viên”.
6. Chọn một phép kiểm chứng và nêu chỉ số kết quả, chỉ số cơ chế, chỉ số bảo vệ cùng một điều có thể khiến kết luận bị sai.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Kích hoạt: `90/120 = 75%`; không hoạt động sau kích hoạt: `27/90 = 30%`; tiếp tục có hành vi giá trị trong nhóm đã kích hoạt: `(90−27)/90 = 70%`. Có thể viết: “Trong 90 tổ chức đã gửi báo cáo đầu tiên ngày 1–14, có 27 tổ chức không gửi báo cáo ở ngày 15–28; cần điều tra trở ngại với việc lặp lại giá trị”. Mẫu số 90 trả lời câu hỏi sau kích hoạt; chưa đủ dữ kiện tính tỷ lệ sử dụng cửa sổ sau của cả 120 tổ chức.

**Bài 2.** 50 cửa hàng ở ngày 10 chưa trải qua cửa sổ kết quả nên không thể bị cộng vào số không hoạt động ngày 15–28. Tỷ lệ hợp lệ là `30/100 = 30%`. Báo riêng “100 cửa hàng đủ quan sát, 30 không hoạt động theo định nghĩa; 50 cửa hàng chưa đủ quan sát”. Nhãn chưa đủ quan sát không mang nghĩa thất bại hoặc thành công; đo lại khi họ hoàn tất cửa sổ.

**Bài 3.** Có thể tách như sau:

| Lớp | Nội dung |
|---|---|
| Quan sát từ log | Công bố ngày 7, lỗi lời mời ngày 8. Chưa quan sát được hành động ngoài sản phẩm. |
| Lời kể | “Không cần app nữa”; vẫn lập lịch bằng bảng tính và gửi ảnh. |
| Diễn giải tạm thời | Nhu cầu xếp ca vẫn còn; có thể app không phù hợp khâu chia sẻ, chưa chắc nhu cầu app giống nhu cầu công việc. |
| Điều chưa biết | Lời mời có được thử lại, lỗi có chặn công việc và người nhận có muốn dùng luồng mới không? |

Giả thuyết A: lỗi nhận lịch làm họ bỏ luồng sản phẩm; kiểm tra mã lỗi, lịch sử thử lại và lần gửi lịch đó. Giả thuyết B: quy trình bảng tính/nhóm chat vốn phù hợp hơn, lỗi chỉ trùng thời điểm; đối chiếu quy trình trước khi dùng và tìm trường hợp lỗi tương tự nhưng vẫn dùng tiếp. Hai câu hỏi: “Ở lần gửi lời mời đó, anh/chị đã làm gì tiếp theo?” và “Lần xếp ca tuần sau, anh/chị chọn công cụ và gửi lịch cho mọi người như thế nào?”. Những câu này không mặc định lỗi là nguyên nhân.

**Bài 4.** Kết quả chính công bố lịch: nhóm cũ `36/60 = 60%`, nhóm mới `39/60 = 65%`, chênh `+5 điểm phần trăm`. Chỉ số cơ chế có người nhận xem lịch: `30/60 = 50%` và `48/60 = 80%`, chênh `+30 điểm phần trăm`. Sự cố lộ lịch là vi phạm bảo vệ, không được bù bằng tăng lượt xem. Quyết định trước mắt là dừng phát tán luồng có lỗi, xử lý sự cố và xác minh quyền truy cập. Trước kết luận hiệu quả, cần kiểm tra chất lượng phân bổ/ghi nhận và độ bất định của chênh lệch so với quy tắc hiệu quả đã chốt. Cơ chế tăng mạnh không tự chứng minh tác động giữ chân; kết quả này cũng chưa chứng minh “không có tác động”.

**Bài 5.** Một đáp án đạt yêu cầu bao gồm:

1. “Trong 240 cửa hàng mới đã công bố lịch ở ngày 1–14, có 72 cửa hàng không công bố lịch trong ngày 15–28; cần tìm hiểu điều gì ngăn việc lặp lại giá trị”. Câu này nêu hiện tượng và phạm vi, không khẳng định nguyên nhân là không mời nhân viên.
2. Tỷ lệ là `72/240 = 30%`. Nhóm chưa đạt giá trị có thể vướng hiểu sản phẩm, nhập dữ liệu hoặc thiết lập lần đầu; nhóm từng đạt giá trị có thể vướng duy trì quy trình. Gộp nhóm dễ dẫn tới giải pháp sai đối tượng.
3. Ba giả thuyết: chia sẻ tạo quy trình chung; mức sẵn sàng triển khai ảnh hưởng cả mời lẫn dùng tiếp; cửa hàng nhỏ vừa ít mời vừa ít cần công cụ. Kiểm tra lần lượt việc người nhận có dùng lịch thật, mức sẵn sàng trước khi thử, quy mô và nhu cầu xếp ca; không cần chấp nhận cả ba.
4. Có thể chọn người không mời rồi ngừng, đã mời rồi ngừng và không mời vẫn dùng. Nhóm cuối giúp kiểm tra lời giải thích ban đầu không bao quát trường hợp nào; bổ sung nhóm chưa từng nhận giá trị nếu câu hỏi nghiên cứu gồm kích hoạt. Tìm cả người rời đi im lặng, không chỉ người khiếu nại.
5. Năm câu hỏi: “Lần gần nhất lập lịch bằng sản phẩm, anh/chị bắt đầu từ đâu?”; “Ai tham gia và họ nhận lịch thế nào?”; “Ở bước nào anh/chị phải dừng hoặc làm lại?”; “Lần xếp ca tiếp theo anh/chị dùng cách nào?”; “Điều gì khiến cách đó phù hợp với cửa hàng lúc ấy?”. Chúng gắn với trải nghiệm cụ thể, không yêu cầu hứa trung thành với tính năng chưa dùng.
6. Sau khi xác minh cơ chế, thử một luồng chia sẻ đơn giản, có kiểm soát quyền ở cấp cửa hàng. Kết quả chính: công bố lịch ngày 15–28; cơ chế: cửa hàng có người nhận xem lịch; bảo vệ: lỗi truy cập và lộ thông tin lịch. Khác biệt mùa vụ, nguồn khách hoặc phân bổ sai đơn vị có thể làm sai kết luận; chốt điều kiện đủ và phân bổ phù hợp trước khi chạy, phân tích theo phân bổ ban đầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy gia hạn và ngừng dùng không thể thay thế nhau trong một định nghĩa rời bỏ?
2. Thanh toán thất bại khi người dùng vẫn muốn dùng tiếp nên dẫn tới hướng điều tra nào, thay vì mặc định xây thêm tính năng?
3. Tại sao nên ưu tiên đặc điểm tồn tại trước biến cố khi chọn nhóm so sánh?
4. Vì sao không thể dùng số lần một chủ đề xuất hiện trong mẫu phỏng vấn chủ đích để ước lượng tỷ lệ nguyên nhân toàn bộ khách hàng?
5. Một mối liên hệ hành vi rất mạnh còn thiếu gì trước khi được coi là quan hệ nhân quả?
6. Khi lời kể khác log, vì sao không nên tự động coi một trong hai nguồn là “sự thật đầy đủ”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người đã hủy gia hạn có thể vẫn dùng hết kỳ; người ngừng dùng có thể vẫn trả phí. Hai biến cố đo khác mặt của giá trị và doanh thu, nên cần định nghĩa, thời điểm và nguồn dữ liệu riêng.
2. Điều tra luồng thanh toán, phương thức trả tiền, thông báo và khả năng khôi phục quyền truy cập. Đây có thể là rời bỏ không chủ động, nên thêm tính năng sản phẩm không giải quyết chỗ đứt hiện tại.
3. Đặc điểm xuất hiện sau biến cố có thể là hệ quả thay vì nguyên nhân, tạo cách so sánh vòng tròn. Đặc điểm trước biến cố giúp giảm một dạng nhầm lẫn này nhưng vẫn không loại hết yếu tố gây nhiễu.
4. Xác suất được chọn không đại diện cho tổng thể và mỗi trường hợp có thể mang nhiều nguyên nhân. Báo rõ mẫu, cơ chế khám phá và giới hạn; muốn ước lượng quy mô phải có thiết kế đo phù hợp.
5. Cần xác minh thứ tự thời gian, chất lượng đo, cơ hội sử dụng và yếu tố chung ảnh hưởng cả hành vi lẫn kết quả. Thiết kế can thiệp có nhóm đối chiếu phù hợp giúp kiểm chứng tốt hơn chỉ quan sát tương quan.
6. Log có thể thiếu sự kiện, sai danh tính hoặc không ghi việc ngoài sản phẩm; ký ức có thể thiếu chi tiết thời gian. Giữ riêng hai bản ghi và tìm lần sử dụng cụ thể, dấu vết bổ sung để phân biệt các cách giải thích, thay vì sửa dữ liệu cho khớp câu chuyện.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ đơn vị phân tích, hành vi giá trị, điều kiện vào tập đo và cửa sổ không hoạt động.
- [ ] Đã tách chưa kích hoạt, ngừng dùng sau kích hoạt, hủy thuê bao và tạm dừng tự nhiên khi chúng có ý nghĩa khác nhau.
- [ ] Mọi đối tượng trong tỷ lệ kết quả đều đủ thời gian quan sát; số chưa đủ quan sát được báo riêng.
- [ ] Đã kiểm tra sự kiện thiếu/trùng, danh tính nhiều thiết bị và ánh xạ thành viên về tổ chức trước khi kết luận.
- [ ] Các nhóm so sánh có cơ hội sử dụng tương đương; đặc điểm phân nhóm và khả năng gây nhiễu được ghi rõ.
- [ ] Kế hoạch phỏng vấn gồm người rời đi im lặng và ít nhất một nhóm đối chiếu hoặc trường hợp ngược xu hướng.
- [ ] Câu hỏi bắt đầu từ hành vi cụ thể; việc ghi âm, ghi chép và chia sẻ tư liệu có sự đồng ý phù hợp, dữ liệu thừa đã được bỏ hoặc che.
- [ ] Bảng tổng hợp tách quan sát, lời kể, diễn giải, điều chưa biết và có ít nhất một giải thích cạnh tranh.
- [ ] Quyết định ưu tiên chỉ rõ nhóm được phục vụ, cơ chế cần sửa, bằng chứng còn yếu và người chịu trách nhiệm kiểm chứng.
- [ ] Can thiệp có chỉ số chính, chỉ số cơ chế, điều kiện an toàn, thời gian đọc kết quả và quy tắc giữ/sửa/dừng chốt trước khi xem kết quả.

## 11. Tóm tắt để áp dụng vào quyết định sản phẩm

Phân tích rời bỏ có chất lượng không bắt đầu bằng câu hỏi “cần thêm tính năng nào”, mà bằng việc xác định ai thực sự ngừng nhận giá trị và trong điều kiện nào. Dữ liệu hành vi giúp khoanh vùng, so sánh và kiểm tra trình tự. Phỏng vấn giúp hiểu công việc, kỳ vọng, trở ngại và lựa chọn ngoài sản phẩm. Tổng hợp hai nguồn thành giả thuyết có cả bằng chứng thuận lẫn nghịch, rồi chọn can thiệp đo được.

Trước khi đưa một giải pháp vào lộ trình, hãy kiểm tra:

- Đã định nghĩa đúng rời bỏ và loại người chưa đủ thời gian quan sát chưa?
- Đã tách quan sát, lời kể và diễn giải chưa?
- Đã tìm người rời bỏ im lặng và trường hợp đi ngược xu hướng chưa?
- Đã kiểm tra ít nhất một cách giải thích cạnh tranh chưa?
- Giải pháp dự kiến sửa cơ chế mất giá trị nào, cho ai?
- Sau thay đổi, thước đo nào cho biết người dùng thực sự tiếp tục nhận giá trị, thay vì chỉ có nhiều tương tác hơn?

Giữ chân bền vững là hệ quả của giá trị được lặp lại trong bối cảnh thực của người dùng. Nhiệm vụ của người quản lý sản phẩm là tìm đúng chỗ giá trị bị đứt, chọn việc đáng làm và giữ kết luận tương xứng với bằng chứng đang có.

## Tài liệu tham khảo

1. [Amplitude Docs: How the Retention Analysis chart calculates retention](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation)  
   Tra cứu mẫu số, khoảng giữ chân và cách xử lý các khoảng chưa có đủ dữ liệu; đối chiếu với định nghĩa cửa sổ của bài, không sao chép mặc định của công cụ.
2. [GOV.UK Service Manual: Using in-depth interviews](https://www.gov.uk/service-manual/user-research/using-in-depth-interviews)  
   Hướng dẫn chuẩn bị khung phỏng vấn, câu hỏi mở và khai thác câu chuyện, ví dụ có thật trong bối cảnh sử dụng.
3. [GOV.UK Service Manual: Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session)  
   Tra cứu cách nhóm quan sát thành chủ đề, hình thành phát hiện và quyết định việc cần thay đổi hoặc nghiên cứu tiếp.
4. [GOV.UK Service Manual: Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions)  
   Tra cứu cách ghi chép quan sát, quản lý sự đồng ý và bảo vệ thông tin cá nhân trong tài liệu nghiên cứu.
