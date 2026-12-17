# Bàn giao hàng cần lắp đặt, kiểm tra hoặc xác nhận tại chỗ

> **Trọng tâm bài học:** Phân tích chuỗi bàn giao hàng thông thường có dịch vụ tại chỗ, từ kiện được kho xuất đến phần việc được khách nghiệm thu và khoản COD được đối soát. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái của đúng đối tượng khi có bằng chứng và thẩm quyền tương ứng; nhận kiện, hoàn tất dịch vụ, nghiệm thu và thu tiền là các kết quả riêng, không tự thay thế nhau.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và phiếu dịch vụ trong một ca giao có lắp đặt.
- Thiết kế điểm bàn giao với bên giữ hàng, người chịu trách nhiệm công việc và bằng chứng xác nhận cụ thể.
- Xác định điều kiện chuyển trạng thái khi giao một phần, chờ đủ kiện hoặc chờ người có quyền nghiệm thu.
- Kiểm chứng nhật ký quét, POD và hồ sơ dịch vụ khi gửi trùng, mất kết nối hoặc cập nhật sai thứ tự.
- Tính riêng khoản đến hạn chưa thu, tiền thực thu chưa nộp và khoản COD chưa đến hạn.
- Viết tiêu chí nghiệm thu và hàng đợi xử lý để không đóng đơn khi còn nghĩa vụ hàng hóa, dịch vụ hoặc tài chính.

Một chiếc bàn đã được đưa đến địa chỉ chưa chắc đã được khách nhận; khách đã ký nhận ba kiện cũng chưa chắc đã xác nhận một bộ nội thất hoàn chỉnh. Khi dịch vụ có lắp đặt hoặc kiểm tra tại chỗ, kết quả vận chuyển, kết quả dịch vụ và kết quả thu tiền có thể hoàn tất ở những thời điểm khác nhau.

Với BA logistics, vấn đề cần phân tích không phải là hướng dẫn thợ thực hiện thao tác kỹ thuật. Vấn đề là thiết kế các điểm bàn giao có thể chứng minh: ai đang giữ kiện nào, khách đồng ý điều gì, việc gì còn thiếu, ai phải xử lý tiếp và căn cứ nào cho phép đóng công việc. Bài này chỉ dùng hàng thông thường, không nguy hiểm như bàn và tủ sách; phần lắp đặt do nhân sự được đào tạo, có phạm vi công việc phù hợp đảm nhận.

## 1. Phạm vi bàn giao và kết quả cần phân biệt

Luồng thông thường có thể chỉ cần giao đúng kiện cho đúng người. Luồng có dịch vụ tại chỗ thường bổ sung lịch hẹn, điều kiện tiếp cận, kiểm tra ngoại quan, đối chiếu linh kiện, bàn giao cho đội lắp đặt và xác nhận kết quả dịch vụ.

Không nên dùng một cờ `hoan_tat = true` cho tất cả các kết quả sau:

| Kết quả | Câu hỏi nghiệp vụ | Bằng chứng phù hợp |
|---|---|---|
| Đến địa điểm | Nhân viên đã đến điểm hẹn của lần giao nào? | Sự kiện đến điểm, thời điểm, thông tin điểm giao theo chính sách |
| Giao kiện | Người nhận đã tiếp nhận thực tế những kiện nào? | POD liệt kê mã kiện, số lượng, tình trạng và người nhận |
| Bàn giao lắp đặt | Đội đủ điều kiện đã nhận hàng và nhận công việc chưa? | Phiếu bàn giao có bên giao, bên nhận, phạm vi và ngoại lệ |
| Hoàn thành dịch vụ | Các hạng mục đã thỏa thuận đã được thực hiện chưa? | Biên bản dịch vụ, kết quả kiểm tra trong phạm vi, xác nhận của người phụ trách |
| Nghiệm thu với khách | Khách đã chấp nhận toàn bộ hay chỉ một phần kết quả? | Xác nhận gắn với đúng sản phẩm, hạng mục và nội dung còn bảo lưu |
| Thu hộ và đối soát | Đã thu bao nhiêu, nộp bao nhiêu, còn lệch bao nhiêu? | Biên nhận thu, bảng kê COD, chứng từ nộp và kết quả đối chiếu |

POD là bằng chứng giao hàng, không mặc nhiên là biên bản nghiệm thu lắp đặt. Một chữ ký có thể dùng cho nhiều mục đích chỉ khi biểu mẫu nói rõ từng nội dung, từng đối tượng và từng quyết định khách xác nhận. Không suy diễn rằng ký nhận bao bì nguyên vẹn đồng nghĩa với chấp nhận chất lượng sau lắp đặt.

### Đầu ra BA cần chốt

- Ranh giới trách nhiệm giữa kho, vận chuyển, đội dịch vụ, khách và đơn vị bán hàng.
- Điều kiện trước khi xuất kho, trước khi giao kiện và trước khi xác nhận nghiệm thu.
- Mô hình dữ liệu nối được đơn hàng, kiện, vận đơn, lần giao và phiếu dịch vụ.
- Quy tắc cho giao một phần, thiếu kiện, chờ lắp đặt, từ chối, đổi lịch và thu hộ.
- Bộ bằng chứng tối thiểu cùng tiêu chí nghiệm thu hệ thống khi sự kiện về trùng, sai thứ tự hoặc sau mất kết nối.

## 2. Đúng đối tượng trước khi thiết kế trạng thái

### 2.1. Năm đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Đơn hàng | Cam kết thương mại gồm sản phẩm, dịch vụ, khoản phải thu và điều kiện khách chọn | `DH-501` có một bàn và một tủ sách |
| Kiện hàng | Đơn vị đóng gói có mã để quét và theo dõi vị trí, tình trạng, bên giữ | `K01`, `K02` là hai kiện của tủ; `K03` là kiện bàn |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng gửi, tuyến, điểm nhận và dịch vụ được giao cho đơn vị vận chuyển | `VD-501` quản lý ba kiện của đơn này |
| Lần giao | Một lần tổ chức thực hiện việc giao theo lịch, người phụ trách và tập kiện cụ thể | `LG-01` giao trước, `LG-02` giao phần còn lại |
| Phiếu dịch vụ tại chỗ | Công việc lắp đặt hoặc kiểm tra với người thực hiện, hạng mục, lịch và kết quả riêng | `DV-BAN-01`, `DV-TU-01` |

Đây là mô hình minh họa. Trong triển khai thực tế, một đơn có thể được tách nhiều vận đơn và một phiếu dịch vụ có thể cần nhiều lượt thực hiện. BA phải ghi rõ quy tắc liên kết thay vì mặc định một đơn luôn bằng một vận đơn hoặc một lần giao.

### 2.2. Cần thêm quan hệ sản phẩm–kiện

Chỉ biết đã giao hai trong ba kiện chưa đủ để biết đã giao xong sản phẩm nào. Cần bảng liên kết:

| Sản phẩm trong đơn | Kiện cấu thành | Điều kiện đủ bộ trong tình huống minh họa |
|---|---|---|
| Bàn `SP-BAN` | `K03` | Có `K03`, kiểm tra thành phần theo danh mục được duyệt |
| Tủ sách `SP-TU` | `K01`, `K02` | Có cả hai kiện và không còn thiếu thành phần bắt buộc |

Nếu khách nhận `K01` nhưng chưa có `K02`, kết quả là nhận một phần kiện của tủ. Không được nâng thành “đã nhận một tủ hoàn chỉnh”, kể cả số lượng kiện giao trong ngày đạt kế hoạch điều chỉnh.

### 2.3. Tách hai loại trách nhiệm

**Trách nhiệm bảo quản kiện** trả lời ai giữ hàng khi có mất, thiếu hoặc hư hỏng. **Trách nhiệm hoàn thành công việc** trả lời ai phải bố trí lắp đặt, kiểm tra hoặc xin xác nhận còn thiếu. Hai trách nhiệm có thể thuộc hai bên khác nhau.

Ví dụ, khách nhận `K01` để lưu giữ trong lúc chờ `K02`, còn điều phối dịch vụ vẫn chịu trách nhiệm hẹn lượt hoàn tất tủ. Nếu đội lắp đặt nhận kiện trực tiếp từ tài xế tại nhà khách thì phải có sự kiện bàn giao giữa hai người, không chỉ có ảnh xe đã đến.

## 3. Chốt điều kiện trước khi đưa hàng lên tuyến

Không để tài xế đến nơi mới phát hiện khách đặt dịch vụ nhưng đội lắp đặt chưa được giao việc. Các điều kiện đầu vào nên được xác nhận từ tiếp nhận đơn và được kiểm lại khi lập chuyến.

| Nhóm điều kiện | Dữ liệu cần có | Cách xử lý khi chưa đạt |
|---|---|---|
| Phạm vi dịch vụ | Sản phẩm nào cần lắp, kiểm tra gì, nội dung nào ngoài phạm vi | Chờ làm rõ hoặc phát hành phạm vi đã được chấp thuận; không tự thêm việc tại điểm giao |
| Lịch phối hợp | Khung giờ giao, khung giờ đội dịch vụ, người liên hệ, điều kiện đổi lịch | Điều phối lại trước xuất tuyến hoặc ghi rõ giao hàng và làm dịch vụ khác lượt |
| Điều kiện điểm giao | Địa chỉ, vị trí tiếp nhận được thỏa thuận, quy định tiếp cận và người cho phép nhận | Xác minh hoặc ghi nhận ngoại lệ; không ép nhân viên thực hiện ngoài điều kiện đã duyệt |
| Tính đủ bộ | Danh sách kiện theo sản phẩm, phụ kiện, chứng từ cần bàn giao | Chặn xác nhận đủ bộ nếu thiếu; quyết định giao một phần phải được phép |
| Nhân sự dịch vụ | Đội phụ trách, xác nhận nhận việc, năng lực phù hợp với loại công việc | Không cho bắt đầu hoặc xác nhận hoàn thành bằng tài khoản không có quyền |
| Quyền xác nhận | Ai được nhận kiện, ai được nghiệm thu, cần ủy quyền nào | Tách người nhận thay khỏi người có quyền nghiệm thu nếu chính sách yêu cầu |
| Thanh toán | Khoản COD, cơ sở chia khoản thu, thời điểm được thu, phương thức được phép | Yêu cầu chỉ dẫn hợp lệ trước khi tài xế tự giảm hoặc phân bổ tiền |

Một ô “có lắp đặt” không thay thế được các dữ liệu trên. Cũng không dùng việc khách thanh toán làm bằng chứng tự động rằng dịch vụ đã hoàn thành.

Nếu điều kiện tại điểm giao khác với thông tin đặt trước, nhân viên ghi mã lý do và chuyển điều phối quyết định trong phạm vi thẩm quyền. Bài này không đưa hướng dẫn kỹ thuật lắp đặt; các dấu hiệu không đủ điều kiện thực hiện phải dẫn tới dừng công việc và bàn giao cho người phụ trách được đào tạo, không yêu cầu tài xế ứng biến.

## 4. Các điểm kiểm soát từ kho đến xác nhận tại chỗ

```mermaid
flowchart TD
    A["Chốt phạm vi dịch vụ, quyền xác nhận và khoản thu"] --> B["Kho đối chiếu kiện và bàn giao thực tế"]
    B --> C{"Đủ kiện của sản phẩm?"}
    C -->|Không| D["Xin quyết định giao một phần và ghi bên giữ từng kiện"]
    D --> E["Khách nhận đúng phạm vi trong POD"]
    C -->|Có| E
    E --> F{"Đủ điều kiện dịch vụ và đúng đội được phân công?"}
    F -->|Không| G["Giữ phiếu dịch vụ mở và giao điều phối xử lý"]
    G --> F
    F -->|Có| H["Đội được đào tạo thực hiện và ghi kết quả từng hạng mục"]
    H --> I{"Người có quyền đã chấp nhận kết quả?"}
    I -->|Chưa hoặc có bảo lưu| J["Lưu phần chưa chấp nhận và người xử lý tiếp"]
    J --> I
    I -->|Có| K["Xác định khoản đến hạn theo chỉ dẫn thu đã duyệt"]
    K --> L["Ghi thực thu, nộp tiền và đối soát riêng"]
    L --> M{"Còn nghĩa vụ hàng, dịch vụ hoặc tài chính?"}
    M -->|Có| N["Giữ đơn mở và chuyển đúng hàng đợi"]
    M -->|Không| O["Đóng đơn theo điều kiện đã thống nhất"]
```

Sơ đồ biểu diễn các điểm kiểm soát cho từng sản phẩm, không quy định mọi doanh nghiệp đều thu sau nghiệm thu. Nhánh thu sau nghiệm thu là chính sách minh họa ở mục 8; nếu hợp đồng quy định khác, BA thay điều kiện đến hạn nhưng vẫn tách bằng chứng thu khỏi bằng chứng dịch vụ. Một sản phẩm đủ điều kiện có thể đi tiếp trong khi sản phẩm khác còn ở hàng đợi, không cần kéo lùi các kết quả hợp lệ đã có.

### 4.1. Tại kho: đủ kiện, đúng người giữ, đúng kế hoạch

Kho đối chiếu danh sách kiện dự kiến với thực tế quét xuất. Cần lưu riêng:

- Kiện dự kiến giao trong lần này.
- Kiện đã quét bàn giao thực tế cho tuyến.
- Kiện còn tại kho hoặc trung chuyển và lý do chưa đi.
- Quyết định cho phép giao phần đã đủ điều kiện, người duyệt và yêu cầu thông báo khách.

Quét xuất tuyến không phải giao thành công. Nếu `K02` chưa được bàn giao cho tài xế thì việc đóng bảng kê tuyến không được tự chuyển kiện đó sang “đang ở cùng tài xế”. Khi đổi kế hoạch cần giữ bản kế hoạch cũ để truy vết vì sao thiếu, thay vì xóa `K02` khỏi danh sách rồi báo tỷ lệ đủ kiện đạt 100%.

### 4.2. Tại điểm giao: đối chiếu trước khi ký

Nhân viên xác minh lần giao đang thực hiện, người nhận, danh sách kiện thực tế và tình trạng nhận. Kết quả tối thiểu có ba khả năng:

1. Nhận đủ các kiện trong phạm vi bàn giao, chưa có bảo lưu về kiện.
2. Nhận một phần hoặc nhận có bảo lưu, chỉ rõ kiện và nội dung bảo lưu.
3. Không nhận, có lý do và phương án quản lý hàng tiếp theo.

Biểu mẫu phải cho khách thấy họ đang nhận gì. Không dùng thông điệp “ký để hoàn tất” khi biên bản thực tế gộp cả những sản phẩm chưa có mặt hoặc công việc chưa làm.

### 4.3. Bàn giao cho đội dịch vụ

Đội dịch vụ nhận đúng phiếu công việc và chỉ những kiện thực tế được bàn giao. Bản ghi gồm bên giao, bên nhận, danh sách kiện, tình trạng, thời điểm và các điểm còn thiếu.

Nếu hàng đã được khách nhận trước, đội dịch vụ ghi nhận tiếp nhận công việc và đối chiếu hiện trạng với khách. Không tạo hồi tố một lần bàn giao tài xế–thợ nếu hai người không gặp nhau. Trách nhiệm với hư hỏng phát hiện sau phải được điều tra dựa trên chuỗi bằng chứng, không suy đoán chỉ từ người ký cuối cùng.

### 4.4. Hoàn thành dịch vụ và xin nghiệm thu

Nhân sự được giao việc đánh dấu kết quả từng hạng mục theo phạm vi đã thỏa thuận. Có thể ghi “đã thực hiện, chờ khách xác nhận”, “chưa đủ điều kiện”, “hoàn thành một phần” hoặc “hoàn thành và được chấp nhận”.

Biên bản nghiệm thu cần nêu sản phẩm, hạng mục đã được xác nhận, hạng mục còn mở và quyết định của khách. Với phần còn mở, phải có người chịu trách nhiệm tiếp theo và cách hẹn lại. Ảnh kết quả hỗ trợ hồ sơ nhưng không tự thay chữ ký hoặc cách xác nhận được chính sách chấp nhận.

### 4.5. Đóng lần giao, không đóng nhầm toàn bộ đơn

Một lần giao có thể kết thúc với kết quả “giao một phần”. Việc đó chỉ đóng hoạt động của lượt ấy; không xóa nghĩa vụ giao thiếu, lắp đặt bổ sung hoặc xử lý COD. Đơn chỉ hoàn tất khi các điều kiện đóng đơn được thống nhất đều đạt, hoặc phần còn lại đã được hủy/điều chỉnh hợp lệ và lưu căn cứ.

## 5. Trạng thái nhiều chiều và điều kiện chuyển

### 5.1. Các chiều nên theo dõi riêng

| Chiều theo dõi | Ví dụ giá trị nghiệp vụ | Nguồn tính hoặc xác nhận |
|---|---|---|
| Vị trí và bên giữ kiện | Tại kho, trên tuyến, khách giữ, đội dịch vụ giữ, đang hoàn | Nhật ký quét và biên bản bàn giao có thẩm quyền |
| Kết quả lần giao | Chưa thực hiện, đang thực hiện, giao đủ, giao một phần, không giao được | Tập kiện dự kiến, tập kiện đã nhận và kết quả POD của lượt |
| Tình trạng dịch vụ | Chưa bố trí, đã hẹn, chờ đủ kiện, đang làm, chờ nghiệm thu, còn việc mở, hoàn tất | Phiếu dịch vụ và xác nhận của đội được phân công |
| Nghiệm thu sản phẩm | Chưa xác nhận, chấp nhận, chấp nhận có bảo lưu, không chấp nhận | Bản xác nhận của đúng người có quyền |
| COD | Chưa đến hạn thu, đến hạn thu, đã thu, còn thiếu, đã nộp, có chênh lệch, đối soát xong | Chính sách khoản thu, giao dịch thực tế và bảng kê |

Tên trạng thái cụ thể có thể khác giữa doanh nghiệp. Điều cốt lõi là một sự kiện không được suy ra nhiều kết luận hơn bằng chứng của nó. Ví dụ “đội dịch vụ đã đến” không đủ để ghi “dịch vụ hoàn tất”.

### 5.2. Bảng quy tắc chuyển trạng thái mẫu

| Sự kiện yêu cầu chuyển | Điều kiện chấp nhận | Khi thiếu điều kiện |
|---|---|---|
| Xác nhận kiện đã giao | Đúng mã kiện, đúng lần giao hoặc điều chỉnh hợp lệ, có người nhận và POD tối thiểu | Đưa vào hàng đợi xác minh; chưa tính vào số kiện được chấp nhận giao |
| Xác nhận nhận đủ sản phẩm | Đủ kiện cấu thành và kết quả đối chiếu thành phần trong phạm vi kiểm tra | Giữ kết quả nhận một phần, không tự suy từ số kiện toàn đơn |
| Xác nhận đã giao cho đội dịch vụ | Đội được giao việc nhận đúng kiện hoặc nhận công việc theo đúng mô hình bàn giao | Không thay bên giữ chỉ vì đã tạo lịch hẹn |
| Xác nhận hoàn tất dịch vụ | Đúng người có quyền, đủ hạng mục bắt buộc, đủ bằng chứng theo chính sách | Ghi kết quả đang chờ bổ sung hoặc ngoại lệ; không đánh dấu hoàn tất |
| Xác nhận nghiệm thu | Đúng sản phẩm, đúng phạm vi, đúng người xác nhận và quyết định rõ ràng | Lưu trạng thái chờ xác nhận hoặc bảo lưu; không mặc định chấp nhận |
| Xác nhận số tiền đã thu | Có giao dịch thu thực tế, số tiền, phương thức, người thu và liên kết khoản phải thu | Không tạo khoản thu từ thao tác quét hay ký nhận kiện |
| Đóng toàn bộ đơn | Hàng và dịch vụ đã hoàn thành/được điều chỉnh hợp lệ; không còn nghĩa vụ chưa được chuyển xử lý; tài chính đạt điều kiện đóng | Giữ các nghĩa vụ mở và chỉ ra nguyên nhân chưa thể đóng |

Nếu khách đã nhận hàng nhưng chưa thể nghiệm thu vì người có thẩm quyền vắng mặt, phải phản ánh đúng thực tế này. Không chuyển hàng trở lại “chưa giao” chỉ để báo cáo dịch vụ chưa xong; cũng không dùng “đã giao” để che khoản nghiệm thu đang chờ.

## 6. Thiết kế bằng chứng và nhật ký sự kiện

### 6.1. Bộ dữ liệu tối thiểu

Một bản ghi bàn giao cần đủ để trả lời ai, giao gì, cho ai, ở lần nào và với ngoại lệ nào:

| Nhóm | Trường cần cân nhắc |
|---|---|
| Định danh | Mã sự kiện, đơn hàng, vận đơn, lần giao, danh sách kiện, sản phẩm, phiếu dịch vụ liên quan |
| Chủ thể | Người thực hiện, vai trò, đội được giao việc, bên giao, bên nhận, cơ sở ủy quyền nếu cần |
| Thời gian | Thời điểm xảy ra theo thiết bị, thời điểm hệ thống nhận, múi giờ và độ tin cậy khi đồng hồ thiết bị lệch |
| Kết quả | Loại bàn giao, quyết định nhận/nghiệm thu, mã lý do, phần đã hoàn thành, phần còn mở |
| Chứng cứ | Mã POD, biên bản, tệp ảnh đúng đối tượng, cách xác nhận khách, tình trạng tải lên |
| Tài chính | Mã khoản phải thu, mã giao dịch, số tiền và đơn vị tiền tệ, phương thức, người thu, bảng kê liên quan |
| Kiểm soát | Phiên bản phạm vi, người phê duyệt ngoại lệ, sự kiện được đính chính, lý do và lịch sử thay đổi |

Không yêu cầu thu thập mọi dữ liệu cá nhân có thể có. BA phải xác định dữ liệu nào thật sự cần, ai được xem, thời gian lưu theo chính sách đã được phê duyệt và cách hạn chế ảnh chứa không gian riêng không liên quan.

### 6.2. Ba loại hồ sơ không thay thế nhau

**Nhật ký quét mã** chứng minh sự kiện nhận dạng kiện tại một bước, kèm người thực hiện và ngữ cảnh. Nó không tự chứng minh nội dung bên trong đủ hoặc khách đã nghiệm thu.

**Bằng chứng giao hàng và nghiệm thu** chứng minh quyết định của bên nhận đối với phạm vi cụ thể. POD phải chỉ ra kiện nào đã nhận, còn biên bản dịch vụ chỉ ra việc nào đã được chấp nhận.

**Bảng kê COD** tập hợp các khoản dự kiến thu, thực thu, đã nộp và chênh lệch theo phạm vi đối soát. Nó không thay biên nhận thu và không có quyền sửa ngược số tiền thực tế chỉ để khớp đơn.

Ví dụ cấu trúc sự kiện, không phải yêu cầu dùng một công nghệ cụ thể:

```json
{
  "event_id": "EV-LG01-K03-POD-01",
  "event_type": "PARCEL_ACCEPTED",
  "order_id": "DH-501",
  "waybill_id": "VD-501",
  "delivery_attempt_id": "LG-01",
  "parcel_ids": ["K03"],
  "occurred_at": "2026-05-12T10:05:00+07:00",
  "received_at": "2026-05-12T11:30:00+07:00",
  "actor_id": "NV-GIAO-07",
  "recipient_role": "AUTHORIZED_RECIPIENT",
  "decision": "ACCEPTED_FOR_DELIVERY",
  "evidence_refs": ["POD-LG01-01"],
  "service_acceptance": "NOT_ASSERTED"
}
```

Giá trị `NOT_ASSERTED` cho biết sự kiện này không khẳng định kết quả nghiệm thu dịch vụ, chứ không khẳng định dịch vụ bị từ chối.

## 7. Ngoại lệ làm thay đổi quyết định vận hành

### 7.1. Giao một phần và lắp đặt một phần

Chỉ cho phép nhận một phần khi phạm vi dịch vụ và thỏa thuận khách cho phép. Ghi đồng thời phần được nhận và phần chưa hoàn thành; không chỉ ghi chung “khách đồng ý”.

- Nếu đã giao đủ một sản phẩm độc lập, có thể nghiệm thu sản phẩm đó theo quy tắc của nó.
- Nếu mới giao một kiện của sản phẩm nhiều kiện, chỉ ghi nhận kiện được nhận. Không tạo nghiệm thu sản phẩm hoàn chỉnh.
- Nếu khách không đồng ý giữ kiện rời, tài xế và điều phối phải ghi nơi giữ tiếp theo; không để hệ thống hiển thị khách giữ hàng khi kiện vẫn trên xe.
- Nếu hẹn lại, giữ liên kết giữa phần thiếu, lượt mới và hồ sơ cũ để lượt sau không giao hoặc thu tiền lặp.

### 7.2. Đủ hàng nhưng chưa có đội lắp đặt

Nếu được phép giao trước, lấy xác nhận riêng cho việc nhận kiện và ghi rõ dịch vụ đang chờ. Điều phối dịch vụ tiếp tục sở hữu công việc, có lịch hẹn hoặc thời hạn xử lý theo cam kết áp dụng. Nếu hợp đồng yêu cầu giao và lắp trong cùng lượt, kết quả phải phản ánh không hoàn thành cam kết, không dùng POD nhận kiện để báo hoàn tất toàn bộ.

### 7.3. Khách nhận hàng nhưng bảo lưu kết quả

Ví dụ khách nhận đủ kiện nhưng ghi nhận một bề mặt bị trầy. Bản ghi cần mã sản phẩm/kiện, mô tả và bằng chứng tương ứng, quyết định nhận có bảo lưu, người phụ trách xử lý và bước tiếp theo. Không buộc khách chọn một trong hai cực “không nhận gì” hoặc “nghiệm thu toàn bộ” nếu nghiệp vụ cho phép bảo lưu.

### 7.4. Quét trùng và gửi lại sau mất kết nối

Một hành động đã thành công có thể được thiết bị gửi nhiều lần. Hệ thống phải nhận biết lần gửi lại bằng mã sự kiện ổn định và không tăng số kiện giao hoặc tạo thêm khoản COD.

Hai sự kiện khác mã nhưng cùng kiện, cùng lần giao và cùng hành động cũng cần kiểm tra xung đột ngữ nghĩa. Không loại mọi lần quét thứ hai: một lần bàn giao thật sự từ tài xế sang đội dịch vụ là sự kiện khác với lần đội dịch vụ giao lại cho khách. Phải so loại hành động và cặp bên giao–bên nhận.

Ứng dụng cần phân biệt “đã lưu trên máy”, “đã gửi”, “đã được chấp nhận” và “cần xử lý”. Khi chưa tải đủ POD bắt buộc, trạng thái trung tâm chỉ được thể hiện ở mức chính sách cho phép, không giả định mọi bằng chứng đã có.

### 7.5. Sự kiện đến sai thứ tự

Giả sử biên bản nghiệm thu được tải lên trước POD vì hai thiết bị mất mạng khác nhau. Trình tự nhận trên máy chủ không phải trình tự công việc thực tế. Hệ thống giữ cả thời điểm xảy ra và thời điểm nhận, đối chiếu đối tượng, quyền xác nhận và chuỗi tiền đề.

Nếu còn thiếu tiền đề, giữ hồ sơ chờ đối chiếu thay vì xóa sự kiện hoặc đóng đơn ngay. Khi tiền đề hợp lệ đến sau, đánh giá lại. Không chỉ sắp xếp theo đồng hồ thiết bị để quyết định, vì đồng hồ đó cũng có thể sai; trường hợp mâu thuẫn cần xác minh và lưu quyết định có thẩm quyền.

### 7.6. Xác nhận sai hoặc cần đính chính

Người dùng có thể chọn nhầm kiện hay nhầm kết quả nghiệm thu. Việc sửa phải tạo dấu vết liên kết bản gốc, lý do và người duyệt theo mức ảnh hưởng. Nếu đã thu hộ hoặc chuyển trách nhiệm giữ hàng, phải đánh giá tác động tương ứng. Không xóa lịch sử rồi giả vờ sự kiện chưa từng xảy ra.

Đính chính POD không tự đảo tiền đã thu; điều chỉnh tài chính cần giao dịch hoặc hồ sơ điều chỉnh riêng được phép.

## 8. COD gắn với nghĩa vụ thu, không gắn cứng với số kiện

BA cần hỏi rõ thu theo đơn, theo sản phẩm, theo từng đợt, trước hay sau nghiệm thu. Không chia tiền theo số kiện nếu chưa có chỉ dẫn của bên có quyền quyết định khoản phải thu.

Trong tình huống bài học, giả định bên bán đã cho phép:

- Thu theo sản phẩm hoàn chỉnh đã được khách nghiệm thu.
- Bàn có khoản COD 2.000.000 đồng; tủ có khoản COD 6.000.000 đồng.
- Tổng COD của đơn là 8.000.000 đồng. Phí dịch vụ do bên bán thanh toán riêng, không cộng vào COD tại điểm giao.
- Không phát sinh khoản điều chỉnh khác. Không thu thêm tại nhà nếu chưa có chỉ dẫn hợp lệ.

Đây là quy tắc riêng của tình huống, không phải mặc định áp dụng cho mọi dịch vụ logistics.

Tại một thời điểm đối soát, nên trình bày ít nhất ba đại lượng:

```text
Tiền còn phải thu đến hạn = Tổng khoản đã đến hạn thu - Tổng thực thu hợp lệ
Tiền còn phải nộp = Tổng thực thu thuộc trách nhiệm nộp - Tổng đã nộp được ghi nhận
Khoản chưa đến hạn = Tổng khoản dự kiến thu - Tổng khoản đã đến hạn thu
```

Các công thức trên dùng cho tình huống không có hoàn tiền hoặc điều chỉnh. Khi có, phải bổ sung các bút toán điều chỉnh được duyệt, không sửa thẳng giao dịch gốc.

Chênh lệch “phải thu–thực thu” khác chênh lệch “thực thu–đã nộp”. Một khoản còn thiếu ở khách không được tự quy thành tài xế chưa nộp, và tiền tài xế đã thu nhưng chưa nộp không được trình bày thành khách chưa thanh toán.

## 9. Sản phẩm mẫu: một đơn, ba kiện, hai lần giao

### 9.1. Dữ kiện và giả định

Đây là dữ liệu minh họa được dựng cho bài học, không phải dữ liệu thực tế của doanh nghiệp.

- `DH-501`: một bàn `SP-BAN` gồm `K03`; một tủ sách `SP-TU` gồm `K01`, `K02`.
- `VD-501`: vận đơn quản lý cả ba kiện.
- `LG-01` ngày 12/05/2026 dự kiến giao cả ba kiện. Khi xuất tuyến, kho chỉ bàn giao `K01`, `K03`; `K02` vẫn tại kho vì chưa hoàn tất đối chiếu kiện.
- Điều phối được phép cho giao một phần. Khách đồng ý nhận `K01` để giữ, nhận và nghiệm thu bàn trong lượt đầu; tủ chỉ nghiệm thu sau khi đủ `K02` và hoàn thành dịch vụ.
- Khách là người có quyền nhận và nghiệm thu. Các phiếu dịch vụ được giao cho đội có năng lực phù hợp. Bài không mô tả thao tác lắp đặt.
- `LG-02` ngày 13/05/2026 giao `K02`. Không thay đổi người giữ `K01` trong thời gian chờ.
- Áp dụng khoản thu và điều kiện thu ở mục 8. Mọi số tiền đều là đồng Việt Nam.

### 9.2. Nhật ký sự kiện rút gọn

| Mốc nghiệp vụ | Sự kiện thực tế | Điều cần kết luận, không kết luận quá mức |
|---|---|---|
| Trước `LG-01` | Kho bàn giao `K01`, `K03` cho tài xế; ghi `K02` còn tại kho | Tài xế chỉ giữ hai kiện; tủ chưa đủ bộ |
| 10:05 ngày 12/05 | Khách nhận `K01`, `K03`; POD ghi tủ còn thiếu `K02` | Hai kiện đã giao, không phải hai sản phẩm hoàn chỉnh được nghiệm thu |
| 10:20 ngày 12/05 | Đội được giao việc hoàn tất bàn; khách nghiệm thu `SP-BAN` | Bàn hoàn thành; phiếu tủ vẫn chờ đủ kiện |
| 10:25 ngày 12/05 | Tài xế thu 2.000.000 đồng, lập một biên nhận | Bàn đã được thanh toán theo khoản thu đến hạn; tủ chưa đến hạn |
| 11:15 ngày 12/05 | Hệ thống nhận hồ sơ nghiệm thu bàn trước POD do mất mạng | Chưa suy ra đầy đủ chuỗi bàn giao ở trung tâm; giữ để đối chiếu |
| 11:30 ngày 12/05 | POD 10:05 đến hệ thống | Đánh giá lại liên kết và tiền đề; không đảo kết quả bàn chỉ vì thứ tự nhận |
| Sau đó | Thiết bị gửi lại đúng mã sự kiện thu 2.000.000 đồng | Vẫn chỉ một giao dịch thu, không tăng thành 4.000.000 đồng |
| Cuối ngày 12/05 | Khoản 2.000.000 đồng đã nộp và được đối chiếu đủ | Phần đã thu được đối soát; đơn chưa hoàn tất |
| Ngày 13/05 | `LG-02` giao `K02`; đối chiếu đủ tủ, hoàn tất dịch vụ và khách nghiệm thu | Tủ đủ điều kiện thu 6.000.000 đồng theo giả định |
| Sau nghiệm thu tủ | Thu thêm 6.000.000 đồng bằng giao dịch mới; sau đó nộp và đối soát đủ | Tổng thực thu 8.000.000 đồng, không thu lại phần bàn |

### 9.3. Ảnh chụp trạng thái cuối ngày đầu

| Đối tượng | Kết quả đúng |
|---|---|
| `K01` | Khách giữ, đã nhận theo POD có ghi thiếu kiện còn lại của tủ |
| `K02` | Vẫn tại kho, chưa bàn giao cho khách và chưa nằm trên tuyến `LG-01` |
| `K03` | Đã giao, liên kết với bàn đã được nghiệm thu |
| `LG-01` | Đã kết thúc, kết quả giao một phần so với kế hoạch ban đầu |
| `SP-BAN` | Nhận đủ, dịch vụ hoàn tất và được nghiệm thu |
| `SP-TU` | Nhận một phần kiện, chưa hoàn tất dịch vụ, chưa nghiệm thu |
| COD | Đến hạn 2.000.000; đã thu 2.000.000; đã nộp 2.000.000; chưa đến hạn 6.000.000 |
| `DH-501` | Còn nghĩa vụ giao `K02` và hoàn tất tủ; không được đóng toàn bộ |

Tổng tiền còn phải thu đến hạn bằng 0 không có nghĩa toàn bộ đơn đã trả xong. Cần hiển thị khoản 6.000.000 đồng chưa đến hạn theo điều kiện nghiệm thu, tránh điều phối hoặc khách hiểu lầm rằng khoản đó được miễn.

### 9.4. Bộ đầu ra đặc tả sau khi hoàn tất lượt hai

BA bàn giao một bộ quy tắc nối các hồ sơ dưới đây. Các mã hồ sơ bổ sung chỉ là định danh minh họa trong cùng ca, không phải dữ liệu doanh nghiệp có sẵn.

| Hồ sơ đầu ra | Nội dung đủ để kiểm chứng kết quả cuối |
|---|---|
| POD `POD-LG01-01` | `DH-501` / `VD-501` / `LG-01`; khách nhận `K01`, `K03`; `K02` chưa giao; xác nhận nhận một phần, không khẳng định nghiệm thu tủ |
| Phiếu `DV-BAN-01` và nghiệm thu `NT-BAN-01` | Đội được giao việc báo đủ hạng mục bàn; người có quyền chấp nhận `SP-BAN`; liên kết `K03` và bằng chứng hợp lệ |
| POD `POD-LG02-01` | `LG-02` chỉ giao bổ sung `K02`; không tạo lần giao lại `K01`, `K03`; kết nối phần thiếu của lượt trước |
| Phiếu `DV-TU-01` và nghiệm thu `NT-TU-01` | Đối chiếu `K01` đang do khách giữ và `K02` vừa nhận; tủ đủ bộ, hạng mục dịch vụ hoàn tất, khách có quyền chấp nhận `SP-TU` |
| Sổ thu `THU-BAN-01`, `THU-TU-01` | Hai giao dịch thực thu riêng lần lượt 2.000.000 và 6.000.000 đồng; mỗi giao dịch nối đúng khoản đến hạn, không sinh lại khoản bàn ở lượt hai |
| Bảng kê `BK-LG01`, `BK-LG02` | Lần lượt thực thu/đã nộp 2.000.000/2.000.000 và 6.000.000/6.000.000 đồng; tổng đối soát 8.000.000/8.000.000, không có chênh lệch |
| Kết quả đóng | Cả ba kiện đã nhận; hai sản phẩm đã nghiệm thu; không còn phần việc mở; khoản đến hạn chưa thu, khoản thực thu chưa nộp và khoản chưa đến hạn đều bằng 0; `DH-501` đủ điều kiện đóng theo giả định bài |

`LG-01` vẫn mang kết quả giao một phần sau khi đơn đã hoàn tất; lịch sử không bị đổi thành giao đủ. `LG-02` có thể giao đủ phạm vi một kiện của chính lượt đó, nhưng chỉ khi kết hợp hai lượt mới chứng minh đủ hàng của đơn.

Bộ quy tắc nghiệm thu rút ra từ hồ sơ mẫu:

| Mã | Given – When – Then |
|---|---|
| `AC-01` | **Given** kho chỉ giao `K01`, `K03` cho tuyến và khách cho phép nhận một phần, **When** ghi POD lượt đầu, **Then** chỉ hai kiện chuyển sang khách giữ, `K02` vẫn tại kho, tủ còn mở và đơn chưa hoàn tất. |
| `AC-02` | **Given** bàn đủ bằng chứng nghiệm thu và tủ chưa đủ bộ, **When** tính khoản phải thu lượt đầu, **Then** đến hạn 2.000.000 đồng, chưa đến hạn 6.000.000 đồng; không phân bổ theo hai trên ba kiện. |
| `AC-03` | **Given** `THU-BAN-01` đã có hiệu lực, **When** thiết bị gửi lại cùng mã sự kiện sau mất mạng, **Then** tổng thực thu bàn vẫn 2.000.000 đồng và kết quả xử lý cũ được trả về. |
| `AC-04` | **Given** hồ sơ nghiệm thu bàn đã đến nhưng thiếu POD làm tiền đề, **When** POD hợp lệ đến sau, **Then** đánh giá lại hồ sơ chờ, chấp nhận theo chuỗi bằng chứng và không dựng thêm một lần giao. |
| `AC-05` | **Given** lượt hai đã đủ hồ sơ hàng, dịch vụ, nghiệm thu và hai bảng kê đã khớp, **When** kiểm tra đóng đơn, **Then** cho đóng `DH-501` nhưng giữ nguyên lịch sử giao một phần của `LG-01`. |

### 9.5. Vì sao chọn thiết kế này và xử lý nhánh biên

1. **Tách POD khỏi nghiệm thu theo sản phẩm:** `K01` có thể đã nhận nhưng tủ chưa đủ bộ. Thiết kế này giữ được sự thật về bên giữ hàng mà không tạo cam kết sai về dịch vụ.
2. **Giữ phạm vi từng lượt và phần thiếu:** `LG-02` chỉ xử lý phần còn lại; nhờ liên kết về `LG-01`, điều phối không giao lại hoặc thu lại phần bàn và báo cáo vẫn thấy lượt đầu không đạt kế hoạch ban đầu.
3. **Nối COD với khoản đến hạn thay vì số kiện:** bàn một kiện trị giá 2.000.000 đồng, tủ hai kiện trị giá 6.000.000 đồng theo chỉ dẫn riêng. Nếu chia COD theo số kiện, kết quả thu không còn phản ánh thỏa thuận đã duyệt.
4. **Giữ sự kiện gốc và chờ tiền đề:** nhật ký có hai thời điểm và mã sự kiện ổn định giúp tiếp nhận hồ sơ offline mà không đếm trùng hoặc coi thứ tự tải lên là thứ tự bàn giao thực tế.

**Nhánh ngoại lệ độc lập:** nếu chỉ thu bàn 1.900.000 đồng và nộp đủ đúng số này, sổ phải thể hiện thiếu thu 100.000 đồng, thiếu nộp 0 đồng và tủ chưa đến hạn 6.000.000 đồng. Bàn vẫn được nghiệm thu nếu bằng chứng hợp lệ, nhưng chưa được dùng dòng “đối soát đủ toàn bộ nghĩa vụ” để đóng đơn. Chuyển khoản thiếu thu cho người có trách nhiệm xử lý; chỉ khi có thu bổ sung hoặc điều chỉnh được duyệt mới đánh giá lại điều kiện tài chính. Nhánh này không cộng vào số tiền của ca chính đã khớp.

## 10. Tiêu chí nghiệm thu cho hệ thống vận hành

Các tiêu chí dưới đây kiểm chứng hành vi nghiệp vụ, không chỉ kiểm tra màn hình có nút hoặc trường dữ liệu.

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Giao thiếu kiện cấu thành | `K01` đã nhận, `K02` chưa giao; gửi yêu cầu nghiệm thu toàn bộ tủ | Không chấp nhận xác nhận hoàn tất tủ; chỉ rõ thiếu kiện và giữ nghĩa vụ mở |
| Giao một phần được phép | POD chỉ có `K01`, `K03`, khách xác nhận phạm vi | Chỉ hai kiện được ghi giao; `K02` vẫn thuộc bên giữ trước đó; `LG-01` có kết quả một phần |
| Người nhận thay không có quyền nghiệm thu | Người được nhận kiện ký POD nhưng không có quyền nghiệm thu theo cấu hình | Ghi nhận giao kiện nếu hợp lệ, giữ nghiệm thu chờ đúng người; không gộp hai quyền |
| Tài xế không phải đội lắp đặt | Tài khoản giao hàng yêu cầu hoàn tất phiếu dịch vụ ngoài quyền | Không ghi hoàn tất; giữ được thông tin ai đã thử thao tác và lý do từ chối |
| Gửi trùng cùng sự kiện | Gửi cùng `event_id` của POD hoặc khoản thu hai lần | Chỉ một hiệu lực nghiệp vụ; không tăng kiện, không tăng COD; thiết bị nhận biết kết quả đã xử lý |
| Trùng ngữ nghĩa khác mã | Gửi hai yêu cầu nhận cùng kiện trong cùng lần giao, không có bàn giao mới | Không tính thành hai lần nhận; nếu mâu thuẫn kết quả thì chuyển xác minh, không ghi đè im lặng |
| Bằng chứng đến muộn | Nghiệm thu đến trước POD như mục 9 | Lưu hồ sơ chờ tiền đề, đánh giá lại khi POD đến; không đóng đơn sớm hoặc đánh mất nghiệm thu |
| Đồng hồ thiết bị không hợp lý | Thời điểm sự kiện mâu thuẫn với chuỗi bàn giao đã xác nhận | Gắn cờ và yêu cầu đối chiếu; không tự dựng lại chuỗi chỉ từ giờ thiết bị |
| Mất kết nối, chưa tải ảnh | Thiết bị có kết quả cục bộ nhưng tệp bắt buộc chưa lên | Hiển thị đúng mức đồng bộ; không ghi hồ sơ đủ bằng chứng khi chưa đủ; gửi lại không tạo bản ghi có hiệu lực trùng |
| Thu theo sản phẩm đã nghiệm thu | Chỉ bàn đủ điều kiện, tủ còn thiếu | Khoản đến hạn là 2.000.000 đồng; không tự thu 8.000.000 hoặc chia theo hai trên ba kiện |
| Thu thiếu, là nhánh độc lập | Bàn đến hạn 2.000.000 nhưng thực thu 1.900.000 đồng | Ghi thực thu 1.900.000; thiếu thu 100.000; không sửa nghiệm thu bàn và không báo đã thu đủ |
| Nộp thiếu, là nhánh độc lập khác | Đã thực thu 2.000.000 nhưng chỉ ghi nhận nộp 1.900.000 đồng | Hiển thị chênh lệch nộp 100.000; không ghi khách còn thiếu 100.000 |
| Đổi lịch phần còn lại | Kết thúc `LG-01`, lập `LG-02` cho `K02` | Giữ lịch sử lượt đầu; lượt sau chỉ chứa phần phải thực hiện; không tạo lại khoản bàn đã thu |
| Đính chính kết quả | Phát hiện xác nhận nhầm một kiện đã giao | Có lịch sử bản gốc và quyết định sửa; các nghĩa vụ liên quan được đánh giá lại, không tự xóa giao dịch tiền |

Các dòng “thu thiếu” và “nộp thiếu” là hai ca kiểm thử độc lập, không cộng dồn vào tình huống chính đã đối soát đủ ở mục 9.

## 11. Hàng đợi xử lý và chỉ số không che giấu việc còn mở

Một thiết kế tốt không chỉ ghi trạng thái mà còn giúp người vận hành biết phải làm gì tiếp theo.

| Hàng đợi | Người chịu trách nhiệm chính cần chốt | Thông tin để xử lý |
|---|---|---|
| Thiếu kiện trước tuyến | Kho và điều phối vận chuyển | Kiện thiếu, vị trí/bên giữ cuối cùng, quyết định giao một phần |
| Đã giao nhưng chờ dịch vụ | Điều phối dịch vụ | Phiếu còn mở, lý do, lịch hẹn, khách liên hệ và cam kết áp dụng |
| Chờ nghiệm thu | Người phụ trách dịch vụ/đơn vị có thẩm quyền | Phạm vi đã làm, ai cần xác nhận, bằng chứng còn thiếu |
| Sự kiện mâu thuẫn | Giám sát vận hành | Chuỗi sự kiện, hai thời điểm, bằng chứng và quyết định đính chính |
| Chênh lệch COD | Người đối soát và đơn vị chịu trách nhiệm khoản chênh | Khoản đến hạn, biên nhận thu, số đã nộp, lịch sử điều chỉnh |

Chỉ số nên tách tỷ lệ giao đủ kiện, tỷ lệ sản phẩm được nghiệm thu, số việc chờ dịch vụ, tuổi tồn của phần việc mở và chênh lệch COD. Khi báo cáo “giao thành công”, phải ghi rõ mẫu số là lần giao, kiện hay sản phẩm; không dùng tỷ lệ giao kiện để đại diện cho chất lượng hoàn tất dịch vụ.

Mốc đo thời gian cũng cần rõ: thời gian từ nhận đủ kiện đến hoàn tất dịch vụ khác thời gian từ nhận đơn đến nghiệm thu. Các ngưỡng cảnh báo phải lấy từ cam kết và năng lực vận hành đã chốt, không tự coi một con số minh họa là chuẩn bắt buộc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Khách ký POD của `K01`, `K03` thì đánh dấu đã nghiệm thu cả đơn | Gộp bằng chứng nhận kiện với chấp nhận sản phẩm; tủ còn thiếu `K02` bị báo hoàn tất | **Sai:** một chữ ký đóng cả đơn. **Đúng:** POD liệt kê hai kiện; nghiệm thu bàn riêng; tủ giữ trạng thái chưa đủ bộ. |
| Xóa `K02` khỏi kế hoạch cũ để lượt đầu được báo giao đủ | Ghi đè phạm vi làm mất dấu cam kết ban đầu và che kiện chưa đi | Giữ kế hoạch gốc ba kiện, lưu quyết định giao một phần và kế hoạch điều chỉnh; tạo lượt bổ sung cho `K02`, không sửa lịch sử `LG-01`. |
| Tạo lịch đội lắp đặt rồi tự chuyển bên giữ kiện sang đội đó | Nhầm nhận việc với nhận giữ hàng; khi hư hỏng không biết ai thực sự chịu trách nhiệm bảo quản | Lịch chỉ thay trạng thái công việc. Chỉ đổi bên giữ khi có bàn giao thực tế với mã kiện, hai bên, hiện trạng và bằng chứng phù hợp. |
| Thấy hồ sơ nghiệm thu tải lên trước POD thì xóa hồ sơ hoặc đóng đơn ngay | Coi thứ tự hệ thống nhận là thứ tự vận hành; hoặc mất bằng chứng hợp lệ, hoặc bỏ qua tiền đề | Lưu sự kiện chờ đối chiếu, kiểm tra hai thời điểm và thẩm quyền; khi POD đến thì đánh giá lại, mâu thuẫn vẫn phải chuyển xác minh. |
| Gửi lại khoản thu sau mất mạng tạo thêm 2.000.000 đồng | Không nhận diện mã sự kiện ổn định và hiệu lực đã xử lý, dẫn tới ghi nhận thu hai lần | Giữ nguyên mã sự kiện khi gửi lại và trả kết quả cũ; với khác mã nhưng cùng khoản thu, kiểm tra ngữ nghĩa trước khi cho hiệu lực lần hai. |
| Ghi thiếu nộp 100.000 đồng khi khách trả thiếu nhưng tài xế đã nộp đủ thực thu | Lấy phải thu trừ đã nộp mà bỏ qua sổ thực thu, quy sai trách nhiệm cho tài xế | Nếu đến hạn 2.000.000, thu/nộp 1.900.000 thì ghi thiếu thu 100.000, thiếu nộp 0; chỉ định người xử lý khoản thiếu thu. |
| Tài xế tự nhận hoàn tất lắp đặt để kết thúc lượt | Không kiểm soát vai trò và phạm vi, làm phát sinh kết quả không có thẩm quyền hoặc công việc ngoài năng lực | Tài xế chỉ xác nhận phần được giao; phiếu dịch vụ chuyển đúng đội được đào tạo. Chặn hoàn tất ngoài quyền và giữ công việc mở để điều phối xử lý. |

## Bài thực hành

Bốn bài dưới đây là bốn lần đánh giá độc lập, không mang kết quả hoặc khoản chênh lệch của bài trước sang bài sau. Các quan hệ sản phẩm–kiện và quy tắc thu nêu lại trong từng đề là đầu vào, không phải kết quả phải suy từ bài khác.

### Bài 1. Xác định phần đã giao và nghĩa vụ còn mở

**Dữ kiện:** `DH-501` gồm bàn `K03` và tủ `K01`, `K02`, cùng `VD-501`. Cuối ngày 12/05, `LG-01` dự kiến ba kiện nhưng chỉ giao `K01`, `K03`; `K02` còn tại kho. Khách ký POD hai kiện, bàn đã nghiệm thu và khoản bàn 2.000.000 đồng đã thu/nộp đủ. Tủ 6.000.000 đồng chỉ đến hạn thu sau nghiệm thu. Đội dịch vụ tủ chưa thực hiện vì thiếu kiện. Kinh doanh muốn đánh dấu đơn “hoàn tất”.

**Yêu cầu đầu ra:** Lập bảng riêng cho ba kiện, hai sản phẩm, lần giao và COD; kết luận có được đóng đơn không. Liệt kê nghĩa vụ vẫn mở và bằng chứng cần có sau `LG-02` để đánh giá đóng đơn.

### Bài 2. Phân biệt gửi lại và bàn giao mới

**Dữ kiện:** `K03` thuộc bàn của `DH-501`, `VD-501`, `LG-01`. Hai bản gửi đều có `event_id = EV-POD-K03-01`, cùng nội dung khách nhận `K03`. Sự kiện thứ ba `EV-DV-BAN-01` do đội được phân công gửi, nội dung chỉ là “nhận việc bàn”; chưa có bên giao hay xác nhận giao giữ kiện. Các tệp POD bắt buộc đã tải đủ.

**Yêu cầu đầu ra:** Chỉ ra số hiệu lực giao kiện và hiệu lực nhận việc. Quyết định có được chuyển bên giữ kiện từ khách sang đội dịch vụ không. Nếu đội đề nghị sửa nội dung thành “đã nhận giữ kiện”, liệt kê dữ liệu và bằng chứng cần bổ sung cùng cách giữ dấu vết bản gốc.

### Bài 3. Tách thiếu thu khỏi thiếu nộp

**Dữ kiện:** Trong một nhánh riêng, bàn của `DH-501` đã nghiệm thu, đến hạn thu 2.000.000 đồng; khách chỉ trả 1.900.000 đồng, tài xế nộp đúng 1.900.000 đồng và khoản nộp đã được ghi nhận. Tủ 6.000.000 đồng chưa đủ bộ, chưa đến hạn thu. Không có hoàn tiền hay điều chỉnh được duyệt.

**Yêu cầu đầu ra:** Tính khoản đến hạn chưa thu, khoản thực thu chưa nộp và khoản chưa đến hạn. Chọn hàng đợi xử lý phù hợp; giải thích có được sửa kết quả nghiệm thu bàn để cân số tiền hay không.

### Bài 4. Thiết kế chờ nghiệm thu và tiêu chí đóng

**Dữ kiện:** Ở một nhánh độc lập khác của `DH-501`, cả `K01`, `K02`, `K03` đã giao đủ và có POD hợp lệ; bàn đã nghiệm thu, thu/nộp và đối soát đủ 2.000.000 đồng. Đội được phân công đã làm xong tủ và có hồ sơ hạng mục, nhưng người có quyền nghiệm thu tủ chưa có mặt. Người nhận thay chỉ có quyền nhận kiện. Theo chỉ dẫn đã duyệt, khoản tủ 6.000.000 đồng chỉ đến hạn sau khi người có quyền nghiệm thu chấp nhận; chưa có giao dịch thu tủ.

**Yêu cầu đầu ra:** Mô tả bốn chiều hàng, dịch vụ, nghiệm thu, COD; chỉ định vai trò xử lý tiếp. Viết hai tiêu chí Given–When–Then: một tiêu chí khi người nhận thay cố nghiệm thu, một tiêu chí khi đúng người nghiệm thu và khoản tủ đã được thu/nộp, đối soát đủ. Kết luận điều kiện còn thiếu để đóng đơn ở hiện tại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng kết quả tối thiểu:

| Đối tượng | Kết quả và nghĩa vụ |
|---|---|
| `K01` | Khách giữ, mới là một phần kiện tủ |
| `K02` | Kho giữ; còn nghĩa vụ giao bổ sung |
| `K03` | Đã giao, thuộc bàn đã nghiệm thu |
| Bàn | Đủ bộ, dịch vụ và nghiệm thu hoàn tất |
| Tủ | Chưa đủ bộ, dịch vụ chưa thực hiện, chưa nghiệm thu |
| `LG-01` | Kết thúc với kết quả giao một phần so với kế hoạch gốc |
| COD | Đến hạn 2.000.000, thực thu/đã nộp 2.000.000/2.000.000; thiếu thu 0, thiếu nộp 0, chưa đến hạn 6.000.000 đồng |

Không đóng đơn vì còn giao `K02`, kiểm tra đủ bộ tủ, thực hiện và nghiệm thu dịch vụ tủ, thu khoản đến hạn và đối soát theo điều kiện đóng đơn. POD lượt đầu chỉ chứng minh phạm vi đã nhận ở lượt đầu. Sau lượt hai cần nối POD `K02`, hồ sơ dịch vụ, nghiệm thu tủ và chứng từ tài chính với đúng đối tượng; không cần ký lại bàn nếu không có thay đổi hợp lệ.

**Bài 2.** Hai bản cùng mã POD là một sự kiện có hiệu lực giao kiện; bản sau chỉ nhận lại kết quả xử lý. Nhận công việc bàn là một hiệu lực khác về phiếu dịch vụ, không mặc nhiên chuyển quyền giữ hàng. Khách vẫn là bên giữ theo POD hiện có. Nếu có nhận giữ kiện, phải có bên giao, bên nhận, mã kiện, hiện trạng, thời điểm và bằng chứng bàn giao thực tế; không suy từ việc nhận lịch. Lưu hồ sơ đính chính liên kết sự kiện gốc cùng lý do/người có quyền duyệt; không sửa ngầm “nhận việc” thành một bàn giao không được chứng minh.

**Bài 3.** Khoản đến hạn chưa thu = 2.000.000 − 1.900.000 = **100.000 đồng**; khoản thực thu chưa nộp = 1.900.000 − 1.900.000 = **0 đồng**; khoản tủ chưa đến hạn = **6.000.000 đồng**. Chuyển hàng đợi chênh lệch COD với loại thiếu thu và người chịu trách nhiệm xử lý khoản phải thu, không kết luận tài xế thiếu nộp. Không sửa nghiệm thu để cân tiền vì bằng chứng chất lượng dịch vụ không thay đổi theo số thực thu. Khoản chênh cần căn cứ điều chỉnh nếu sau này được duyệt.

**Bài 4.** Hàng đã giao đủ; dịch vụ tủ đã thực hiện và chờ nghiệm thu; nghiệm thu tủ chưa có hiệu lực. Khoản COD tủ chưa đến hạn theo chính sách minh họa; bàn không phát sinh thu lại. Điều phối dịch vụ chịu trách nhiệm xin xác nhận đúng người, không buộc người nhận thay ký nghiệm thu hoặc coi báo xong của đội là khách chấp nhận.

- **Given** người nhận thay chỉ có quyền nhận kiện và hồ sơ tủ đang chờ nghiệm thu, **When** tài khoản/người này yêu cầu xác nhận nghiệm thu, **Then** không ghi chấp nhận tủ, giữ trạng thái chờ, ghi lý do và chuyển đúng người có quyền; POD nhận kiện vẫn giữ hiệu lực.
- **Given** đúng người đã chấp nhận tủ, mọi hồ sơ dịch vụ hợp lệ và không có bảo lưu mở, **When** khoản tủ đã đến hạn được thu/nộp 6.000.000 đồng, đối soát đủ và kiểm tra đóng đơn, **Then** ghi tài chính hoàn tất, không thu lại bàn và cho đóng đơn nếu không còn nghĩa vụ khác.

Ở hiện tại còn thiếu nghiệm thu tủ, sau đó là thu và đối soát khoản tủ. Vì vậy chưa được đóng đơn dù hàng đã giao đủ và đội dịch vụ đã hoàn thành phần việc của mình.

</details>

## Câu hỏi tự kiểm tra

1. Một đơn có hai lần giao có nhất thiết phải có hai vận đơn không? Vì sao phải giữ định danh lần giao riêng?
2. Một phiếu dịch vụ đã được đội nhận việc có chứng minh đội đó đang giữ hàng không?
3. Vì sao tổng số kiện đã giao của đơn không đủ để kết luận sản phẩm nhiều kiện đã được nhận đủ?
4. Khi hồ sơ tải lên trước thiếu tiền đề hợp lệ, vì sao không chỉ sắp xếp lại theo giờ thiết bị rồi tự chấp nhận?
5. Khách nhận hàng có bảo lưu khác gì từ chối nhận toàn bộ? Hai kết quả cần ghi khác nhau ở đâu?
6. Khi đính chính một POD giao nhầm, vì sao không tự xóa giao dịch COD đã thu và không chỉ giữ bản POD mới nhất?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không nhất thiết.** Một vận đơn có thể phục vụ nhiều lượt theo mô hình doanh nghiệp. Định danh lần giao giữ phạm vi kiện, người thực hiện, lịch và kết quả của từng lượt, để lượt sau không ghi đè cam kết hoặc thu tiền lặp của lượt trước.
2. **Không.** Nhận việc xác nhận trách nhiệm làm dịch vụ, còn nhận giữ hàng cần bằng chứng chuyển giao thực tế. Hai trách nhiệm có thể thuộc hai bên khác nhau nên không tự đổi bên giữ từ một sự kiện nhận lịch.
3. Cần đối chiếu **đúng tập kiện theo từng sản phẩm**, không chỉ tổng số. Ví dụ hai kiện gồm một kiện tủ và một kiện bàn không chứng minh tủ hai kiện đã đủ; sau đủ kiện vẫn phải kiểm tra thành phần trong phạm vi được duyệt.
4. Đồng hồ thiết bị có thể lệch và thời điểm không chứng minh quyền xác nhận, đúng đối tượng hay chất lượng bằng chứng. Phải giữ hai thời điểm, chờ/đối chiếu tiền đề và chuyển xác minh nếu mâu thuẫn, thay vì tự dựng chuỗi hợp lệ chỉ từ giờ.
5. Nhận có bảo lưu vẫn có phạm vi hàng được tiếp nhận, kèm nội dung chưa chấp nhận và người xử lý; từ chối toàn bộ thì chưa chuyển hàng sang khách giữ. Phải ghi mã kiện, quyết định nhận, bên giữ sau xử lý và nghĩa vụ tiếp theo để không làm mất hàng trên hệ thống hoặc đóng việc quá sớm.
6. POD và giao dịch thu phản ánh hai sự kiện thực tế riêng. Sửa bằng chứng giao không chứng minh tiền đã được hoàn hay chưa từng thu; cần đánh giá tác động và hồ sơ tài chính điều chỉnh được duyệt nếu có. Giữ bản gốc cùng liên kết đính chính để truy vết ai đã sửa gì, vì sao và trách nhiệm ở thời điểm xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Mỗi POD nối đúng đơn, vận đơn, lần giao và danh sách kiện thực tế; kiện chưa giao không tự đổi bên giữ.
- [ ] Bảng sản phẩm–kiện chỉ cho xác nhận đủ bộ khi đúng tập kiện và kết quả đối chiếu thành phần đã đạt.
- [ ] Kế hoạch gốc, quyết định giao một phần và lượt bổ sung có thể truy vết; không đổi lịch sử lượt một thành giao đủ.
- [ ] Nhận kiện, nhận công việc dịch vụ, hoàn tất hạng mục và nghiệm thu khách có bằng chứng riêng hoặc phạm vi xác nhận được ghi rõ trong biểu mẫu chung.
- [ ] Chỉ đội được phân công, đủ năng lực và quyền thao tác mới được ghi kết quả dịch vụ; người nhận thay không tự có quyền nghiệm thu.
- [ ] Mỗi phần bảo lưu, thiếu kiện hoặc chờ nghiệm thu có người xử lý tiếp và lịch/cam kết xử lý theo chính sách đã chốt.
- [ ] Gửi lại cùng mã sự kiện chỉ có một hiệu lực; khác mã nhưng cùng hành động được kiểm tra xung đột, không đếm thêm kiện hoặc tiền.
- [ ] Sự kiện sai thứ tự được giữ chờ và đánh giá lại khi đủ tiền đề; giờ thiết bị bất hợp lý không tự quyết định chuỗi bàn giao.
- [ ] Thiết bị phân biệt lưu cục bộ, đã gửi, được chấp nhận và cần xử lý; hồ sơ trung tâm không báo đủ bằng chứng khi tệp bắt buộc chưa tải xong.
- [ ] Bảng kê COD tách khoản đến hạn chưa thu, khoản thực thu chưa nộp và khoản chưa đến hạn; ca thu thiếu và ca nộp thiếu được kiểm thử độc lập.
- [ ] Đính chính giữ sự kiện gốc, lý do, thẩm quyền duyệt và đánh giá tác động; không tự đảo tiền chỉ vì sửa POD.
- [ ] Chỉ đóng đơn khi hàng, dịch vụ, nghiệm thu và tài chính đạt điều kiện đã duyệt; dữ liệu/ảnh thu thập chỉ trong phạm vi cần thiết, có kiểm soát quyền xem.

## Kết luận

Bàn giao có lắp đặt hoặc kiểm tra tại chỗ phải được nhìn như một chuỗi cam kết, không phải một nút “giao thành công”. BA logistics cần nối từng kiện, từng lần giao, từng phiếu dịch vụ và từng khoản thu với đúng bằng chứng. Khi các chiều hàng hóa, dịch vụ, nghiệm thu và COD được tách rõ, hệ thống mới phản ánh đúng việc đã làm, việc còn thiếu và người phải tiếp tục xử lý, kể cả khi có giao một phần, quét trùng hoặc mất kết nối.

## Tài liệu tham khảo

Các chuẩn dưới đây là nguồn tra cứu thiết kế hồ sơ và kiểm soát chất lượng, không thay điều khoản dịch vụ, chỉ dẫn COD hoặc phạm vi công việc được doanh nghiệp phê duyệt. Với nguồn ISO dẫn trang gốc, tra cứu theo đúng mã tiêu chuẩn và mục được nêu; bài không mặc định doanh nghiệp đã được chứng nhận hoặc phải áp dụng toàn bộ tiêu chuẩn.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)  
   Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để nối các lần quét/bàn giao; không dùng sự kiện nhận dạng kiện thay cho nghiệm thu dịch vụ tại chỗ.
2. [ISO — ISO 9001:2015, Quality management systems — Requirements](https://www.iso.org/)  
   Tra cứu mục 8.5 về cung cấp sản phẩm/dịch vụ, 8.6 về thông qua sản phẩm/dịch vụ và 8.7 về kiểm soát đầu ra không phù hợp khi xác định điều kiện hoàn tất, bằng chứng và phần việc còn bảo lưu.
3. [ISO — ISO 10002:2018, Quality management — Customer satisfaction — Guidelines for complaints handling in organizations](https://www.iso.org/)  
   Tra cứu hướng dẫn tiếp nhận, theo dõi và xử lý phản hồi/khiếu nại để thiết kế luồng xử lý khi khách không chấp nhận kết quả hoặc còn bảo lưu sau bàn giao tại chỗ.
