# Xác định bên đang giữ tiền khi kết quả giao dịch chưa rõ

Khi người chuyển đã thấy tài khoản bị ghi nợ nhưng người nhận chưa thấy tiền, ngân hàng phải xác định khoản thanh toán đang ở bước nào và tổ chức nào đang kiểm soát hoặc đang ghi nhận nghĩa vụ đối với số tiền đó. Không thể kết luận ngân hàng trung gian đang giữ tiền chỉ vì tên ngân hàng đó xuất hiện trong thông điệp; cũng không thể kết luận giao dịch thất bại chỉ vì ứng dụng chưa nhận được phản hồi.

Để xác định đúng bên đang giữ tiền, cần theo dõi riêng **lệnh thanh toán** và **dòng tiền/quyết toán**. Lệnh có thể đã được gửi trong khi tiền chưa được quyết toán; tiền có thể đã được quyết toán đến ngân hàng nhận nhưng chưa được ghi có cho khách hàng; hoặc ngân hàng gửi đã ghi nợ khách hàng nhưng chưa hoàn tất bước chuyển tiền. Trong một số mô hình, không có một tổ chức duy nhất “cầm” số tiền cụ thể: các ngân hàng ghi nhận tài sản, nghĩa vụ và số dư trên tài khoản đại lý theo từng chặng.

Kết luận tra soát cần trả lời được ba câu hỏi: tài khoản khách hàng đã bị ghi nợ chưa; bằng chứng cuối cùng cho thấy tiền đã được quyết toán đến đâu; và tổ chức nào đang có trách nhiệm xử lý bước tiếp theo, ghi có hoặc hoàn trả. Nếu chưa đủ bằng chứng, phải ghi nhận “chưa xác định được vị trí tiền” thay vì gán tiền cho một ngân hàng theo suy đoán.

## 1. Phân biệt vị trí tiền, bên giữ tiền và bên chịu trách nhiệm xử lý

Trong tra soát, cụm từ “bên đang giữ tiền” thường được dùng cho ba khái niệm khác nhau. Cần tách chúng để tránh thông báo sai cho khách hàng hoặc yêu cầu nhầm ngân hàng.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Vị trí kế toán của tiền | Tiền đang được phản ánh trên tài khoản/sổ nào và ở tổ chức nào? | Số dư nostro của ngân hàng gửi tại ngân hàng đại lý; khoản phải trả chưa phân bổ tại ngân hàng nhận. |
| Bên đang kiểm soát hoặc quản lý khoản tiền | Tổ chức nào có thể tiếp tục quyết toán, ghi có, tạm giữ hoặc khởi tạo hoàn trả theo quy tắc? | Ngân hàng trung gian đang xử lý khoản thanh toán; ngân hàng nhận đang giữ khoản tiền chờ xác minh người hưởng. |
| Bên chịu trách nhiệm xử lý bước tiếp theo | Ai phải trả lời tra soát, bổ sung thông tin, giải phóng khoản chờ hoặc xác nhận trạng thái? | Ngân hàng gửi phải tra cứu đối tác; ngân hàng nhận phải xác minh tài khoản người hưởng. |

Ba vai trò này có thể thuộc cùng một ngân hàng hoặc khác nhau. Ví dụ, ngân hàng nhận có thể đã nhận quyết toán vào tài khoản đại lý và ghi nhận nghĩa vụ phải trả chưa phân bổ; ngân hàng nhận đang kiểm soát khoản tiền, nhưng người hưởng phải bổ sung hồ sơ trước khi ngân hàng ghi có. Trong một hệ thống bù trừ, đơn vị vận hành có thể nắm trạng thái lệnh nhưng không trực tiếp giữ số dư tiền của khách hàng.

Không mặc định rằng “tiền đang ở hệ thống thanh toán” có nghĩa hệ thống đó là chủ thể giữ tiền. Một số hệ thống chỉ định tuyến/thông điệp; một số hệ thống tính toán bù trừ; một số hệ thống thực hiện quyết toán trên tài khoản tại ngân hàng trung ương hoặc ngân hàng quyết toán. Phải xác định đúng vai trò của hệ thống trong phương thức cụ thể.

## 2. Các bên tham gia và vị trí có thể phát sinh khoản chờ

| Bên tham gia | Vai trò trong chuỗi | Dấu hiệu cho thấy đang xử lý hoặc quản lý khoản tiền |
|---|---|---|
| Ngân hàng gửi (ngân hàng của người chuyển) | Nhận lệnh, kiểm tra số dư/hạn mức, ghi nợ, gửi thông điệp và theo dõi thanh toán. | Khách hàng đã bị ghi nợ nhưng ngân hàng chưa có bằng chứng gửi/settlement; khoản tiền có thể đang được phản ánh trong tài khoản chuyển tiền chờ xử lý hoặc nghĩa vụ thanh toán của ngân hàng. |
| Hệ thống chuyển mạch/định tuyến | Tiếp nhận và chuyển tiếp thông điệp hoặc lệnh đến thành viên phù hợp. | Có mã tiếp nhận/định tuyến nhưng chưa có xác nhận ngân hàng nhận hoặc quyết toán. Hệ thống có thể không trực tiếp giữ tiền. |
| Đơn vị bù trừ | Tập hợp lệnh, tính nghĩa vụ ròng hoặc xử lý theo phiên. | Lệnh đã được nhận vào phiên nhưng chưa đến thời điểm quyết toán; trạng thái bù trừ chưa đồng nghĩa tiền đã đến ngân hàng nhận. |
| Ngân hàng quyết toán/ngân hàng trung ương | Thực hiện quyết toán nghĩa vụ giữa các thành viên trên tài khoản thanh toán tương ứng. | Có xác nhận ghi nợ/ghi có tài khoản quyết toán hoặc kết quả settlement theo quy tắc hệ thống. |
| Ngân hàng trung gian (intermediary) | Chuyển tiếp lệnh hoặc tham gia quyết toán giữa ngân hàng gửi và ngân hàng nhận. | Có xác nhận đã nhận, đang xử lý, đã chuyển tiếp, đã quyết toán hoặc đã từ chối; cần phân biệt từng trạng thái. |
| Ngân hàng đại lý (correspondent) | Cung cấp tài khoản nostro/vostro và dịch vụ thanh toán cho ngân hàng khác. | Sao kê tài khoản đại lý cho thấy khoản ghi nợ/ghi có, phí hoặc khoản treo của ngân hàng gửi/nhận. |
| Ngân hàng nhận (beneficiary bank) | Nhận khoản thanh toán, xác minh người hưởng và ghi có tài khoản đích. | Tiền đã được quyết toán/ghi có vào tài khoản đại lý của ngân hàng nhận nhưng đang chờ phân bổ, hồ sơ hoặc kiểm tra tài khoản. |
| Tài khoản chờ/suspense tại ngân hàng | Theo dõi khoản đã nhận nhưng chưa xác định được người hưởng hoặc chưa đủ điều kiện ghi có. | Có bút toán ghi nhận khoản tiền chờ và hồ sơ tra soát liên quan. |
| Người thụ hưởng | Chủ thể dự kiến nhận tiền. | Có thể chưa nhận được tiền dù ngân hàng nhận đã có khoản tiền; hoặc tài khoản đã ghi có nhưng bị phong tỏa/hạn chế sử dụng. |

Ngân hàng trung gian và ngân hàng đại lý có thể là cùng một tổ chức trong một giao dịch. Ngân hàng gửi cũng có thể dùng nhiều ngân hàng đại lý cho các đồng tiền khác nhau. Vì vậy, cần xác định vai trò theo từng chặng, không chỉ theo tên thương mại của ngân hàng.

## 3. Tách luồng lệnh khỏi luồng tiền

Luồng lệnh cho biết thông điệp thanh toán đã đi đến đâu; luồng tiền cho biết nghĩa vụ đã được quyết toán trên tài khoản nào. Hai luồng có quan hệ nhưng không luôn đồng bộ.

```mermaid
flowchart LR
    P[Người chuyển] --> A[Ngân hàng gửi]
    A -->|Lệnh thanh toán| S[Hệ thống / ngân hàng trung gian]
    S -->|Lệnh tiếp tục| B[Ngân hàng nhận]
    B --> R[Người hưởng]
    A -.->|Ghi nợ khách hàng| LA[Sổ tài khoản khách hàng]
    A -.->|Quyết toán| N[Nostro / tài khoản thanh toán]
    S -.->|Bù trừ / settlement| N
    B -.->|Nhận tiền| U[Tài khoản chờ / suspense]
    U -.->|Đủ điều kiện| RB[Ghi có người hưởng]
```

Ví dụ, ngân hàng gửi đã phát thông điệp thanh toán nhưng chưa có xác nhận quyết toán. Khi đó lệnh đã rời ngân hàng gửi, nhưng chưa đủ bằng chứng để kết luận tiền đã đến ngân hàng nhận. Ngược lại, ngân hàng nhận có thể đã nhận tiền vào tài khoản đại lý nhưng chưa ghi có cho khách hàng vì đang xác minh người hưởng. Khi đó dòng tiền đã đến ngân hàng nhận, còn bước phân bổ/ghi có vẫn đang chờ.

Trong chuyển tiền quốc tế, thông điệp có thể đi theo luồng serial qua các ngân hàng; hoặc thông tin thanh toán và luồng cover/quyết toán có thể đi theo hai tuyến khác nhau. Vì vậy, trạng thái “đã chuyển tiếp thông điệp” không chứng minh khoản tiền đã đi qua cùng ngân hàng hoặc đã được quyết toán ở cùng thời điểm.

## 4. Các mốc trạng thái và ý nghĩa đối với vị trí tiền

| Mốc nghiệp vụ | Bằng chứng thường cần có | Kết luận có thể đưa ra |
|---|---|---|
| Khách hàng tạo lệnh | Lệnh đã xác nhận, mã yêu cầu, dấu thời gian. | Có ý định thanh toán; chưa chứng minh ngân hàng đã giữ hoặc ghi nợ tiền. |
| Ngân hàng gửi tiếp nhận | Mã giao dịch nội bộ, trạng thái tiếp nhận. | Ngân hàng gửi đã nhận yêu cầu; cần kiểm tra riêng bước giữ/ghi nợ. |
| Ngân hàng gửi giữ tiền | Bản ghi hold/reservation và số tiền còn giữ. | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi. Tiền vẫn thuộc phạm vi kiểm soát của ngân hàng gửi theo cơ chế giữ chỗ. |
| Ngân hàng gửi ghi nợ khách hàng | Bút toán ghi nợ tài khoản nguồn. | Khách hàng đã bị trích tiền; chưa tự chứng minh tiền đã rời ngân hàng gửi hoặc đến người hưởng. |
| Lệnh đã gửi ra ngoài | Bằng chứng gửi thông điệp và tham chiếu của bên nhận. | Ngân hàng gửi đã phát lệnh; chưa đồng nghĩa đã quyết toán. |
| Đã nhận vào hệ thống bù trừ | Xác nhận tiếp nhận/đưa vào phiên. | Lệnh đang được xử lý theo cơ chế bù trừ; có thể chưa quyết toán. |
| Đã quyết toán | Xác nhận settlement hoặc sao kê tài khoản quyết toán. | Nghĩa vụ liên ngân hàng đã được quyết toán tại phạm vi được xác nhận; cần xác định ngân hàng nhận đã nhận và ghi có chưa. |
| Ngân hàng trung gian đã nhận | Xác nhận nhận tiền/thông điệp và dữ liệu tài khoản đại lý. | Trung gian đang xử lý hoặc đã nhận một chặng; phải biết tiền đã chuyển tiếp hay còn chờ tại đây. |
| Ngân hàng nhận đã nhận tiền | Sao kê nostro/vostro hoặc xác nhận quyết toán/nhận tiền của ngân hàng nhận. | Tiền đã đến ngân hàng nhận ở cấp liên ngân hàng; chưa chắc đã ghi có tài khoản người hưởng. |
| Ngân hàng nhận ghi có suspense | Bút toán tài khoản chờ và mã hồ sơ chưa phân bổ. | Ngân hàng nhận đang quản lý nghĩa vụ chưa phân bổ; người hưởng chưa có số dư khách hàng nếu chưa ghi có. |
| Ngân hàng nhận ghi có khách hàng | Bút toán ghi có tài khoản người hưởng và xác nhận cuối. | Người hưởng đã được ghi có; khả năng sử dụng tiền còn phụ thuộc hold/phong tỏa khác. |
| Yêu cầu hoàn trả đã gửi | Mã yêu cầu return/recall và phản hồi tiếp nhận. | Mới có yêu cầu; chưa chứng minh tiền đã quay về. |
| Hoàn trả đã quyết toán | Bằng chứng tiền thực nhận lại và bút toán tương ứng. | Khoản tiền đã quay về đến ngân hàng gửi trong phạm vi được xác nhận; cần ghi có lại khách hàng theo quy trình. |

Trạng thái “đã gửi”, “đã nhận”, “đã bù trừ”, “đã quyết toán”, “đã ghi có” phải có định nghĩa riêng. Không gộp tất cả thành “thành công”. Nếu hệ thống chỉ trả một trạng thái tổng quát, nhân viên tra soát cần lấy bằng chứng chi tiết từ nguồn xử lý liên quan.

## 5. Xác định vị trí tiền theo mô hình thanh toán

### 5.1. Chuyển nội bộ cùng ngân hàng

Với chuyển khoản giữa hai tài khoản trong cùng ngân hàng, ngân hàng quản lý cả nguồn và đích. Nếu tài khoản nguồn đã bị ghi nợ nhưng tài khoản đích chưa ghi có, khoản tiền thường vẫn nằm trong sổ kế toán nội bộ của ngân hàng dưới dạng giao dịch đang xử lý, khoản phải trả hoặc tài khoản chờ tùy kiến trúc kế toán. Cần kiểm tra trạng thái hai bút toán và mã giao dịch nội bộ.

Không có ngân hàng trung gian bên ngoài trong luồng chuyển nội bộ thông thường. Nếu một phía đã ghi sổ còn phía kia chưa ghi sổ, đây là sai lệch nội bộ cần được xử lý theo quy trình bút toán treo/đối soát; không yêu cầu khách hàng gửi lại lệnh.

### 5.2. Chuyển nhanh liên ngân hàng

Lệnh có thể được định tuyến qua hệ thống chuyển mạch nhanh và ngân hàng nhận. Cần phân biệt hệ thống đã chấp nhận thông điệp, ngân hàng gửi đã bị trích tài khoản quyết toán, ngân hàng nhận đã nhận tiền và ngân hàng nhận đã ghi có khách hàng.

Nếu ngân hàng gửi đã ghi nợ khách hàng nhưng chưa có xác nhận quyết toán, ngân hàng gửi phải tra cứu hệ thống thanh toán và tài khoản quyết toán của mình. Nếu đã có xác nhận quyết toán đến ngân hàng nhận nhưng người hưởng chưa được ghi có, ngân hàng nhận phải xác minh tài khoản đích, trạng thái tài khoản và khoản suspense. Quy tắc thời gian thực của từng hệ thống quyết định mốc nào là cuối cùng.

### 5.3. Chuyển qua bù trừ theo lô

Trong phương thức bù trừ theo lô, lệnh có thể được nhận vào phiên nhưng nghĩa vụ ròng chỉ được quyết toán tại thời điểm quy định. Một lệnh riêng lẻ có thể đang ở trạng thái chờ phiên, đã được chấp nhận nhưng chưa được thanh toán, hoặc bị loại khỏi phiên.

Để xác định bên đang giữ tiền, cần xem ngân hàng đã giữ/ghi nợ khách hàng chưa, lệnh đã vào phiên nào, kết quả bù trừ là gì, tài khoản quyết toán đã được ghi nợ/ghi có chưa và ngân hàng nhận có nhận được khoản tiền tương ứng không. Không suy ra tiền đã đến ngân hàng nhận chỉ từ trạng thái “đã nhận vào hệ thống bù trừ”.

### 5.4. Chuyển quốc tế qua ngân hàng trung gian

Với chuyển quốc tế, ngân hàng gửi có thể ghi nợ khách hàng rồi chuyển khoản qua một hoặc nhiều ngân hàng đại lý. Mỗi chặng có thể có tham chiếu, ngày giá trị, đồng tiền và phí riêng. Ngân hàng gửi phải đối chiếu thông điệp với sao kê nostro; ngân hàng trung gian phải xác nhận đang giữ/xử lý hay đã chuyển tiếp; ngân hàng nhận phải xác nhận đã nhận settlement và trạng thái ghi có.

Nếu một ngân hàng trung gian đã ghi nợ tài khoản nostro của ngân hàng gửi nhưng ngân hàng nhận chưa xác nhận nhận tiền, cần yêu cầu trung gian xác định chặng tiếp theo và cung cấp tham chiếu/đối tác đã chuyển. Nếu trung gian chỉ chuyển thông điệp nhưng không phải nơi quyết toán, không được kết luận tiền đang nằm tại ngân hàng đó.

## 6. Đọc tài khoản nostro/vostro để xác định chặng tiền

Nostro/vostro là quan hệ tài khoản đại lý giữa các ngân hàng. Sao kê tài khoản này là bằng chứng quan trọng về dòng tiền liên ngân hàng, nhưng không phải sao kê tài khoản khách hàng cuối.

- **Nostro** là tài khoản của ngân hàng mình mở tại ngân hàng khác. Ngân hàng gửi nhìn sao kê nostro để biết tài khoản của mình tại đại lý bị ghi nợ/ghi có thế nào.
- **Vostro** là tài khoản của ngân hàng khác mở tại ngân hàng mình. Ngân hàng đại lý nhìn sổ vostro để biết nghĩa vụ đối với ngân hàng đối tác.
- Một bút toán ghi nợ nostro của ngân hàng gửi có thể cho thấy tiền đã rời tài khoản đại lý của ngân hàng gửi; cần xác định tài khoản đối ứng và bên nhận của chặng tiếp theo.
- Một bút toán ghi có nostro của ngân hàng nhận có thể cho thấy ngân hàng nhận đã nhận tiền qua đại lý; vẫn cần kiểm tra khoản tiền đã được phân bổ cho người hưởng chưa.

Khi đối chiếu sao kê đại lý, cần lấy tối thiểu số tiền/đồng tiền, ngày giá trị, ngày hạch toán, tài khoản đối ứng, mã tham chiếu, nội dung, phí và trạng thái bút toán. Nếu chỉ có một dòng debit không rõ tham chiếu, chưa đủ căn cứ nối nó với lệnh khách hàng cụ thể.

## 7. Tài khoản chờ/suspense và khoản tiền chưa phân bổ

Khi ngân hàng nhận đã nhận tiền nhưng chưa thể ghi có người hưởng, khoản tiền có thể được ghi nhận trong tài khoản chờ phân bổ hoặc tài khoản phải trả chưa xác định. Tên tài khoản và bút toán cụ thể phụ thuộc hệ thống kế toán ngân hàng; điều quan trọng là khoản tiền phải có mã hồ sơ, số tiền, đồng tiền, căn cứ chờ và chủ thể chịu trách nhiệm.

Ví dụ khái quát khi ngân hàng nhận đã nhận 10.000 USD qua tài khoản đại lý nhưng chưa xác định được tài khoản người hưởng:

```text
Nợ: Tài khoản nostro/tiền thanh toán tại ngân hàng đại lý   10.000 USD
Có: Tài khoản tiền đến chờ phân bổ/suspense                 10.000 USD
```

Khi xác định đúng người hưởng và đủ điều kiện ghi có:

```text
Nợ: Tài khoản tiền đến chờ phân bổ/suspense                 10.000 USD
Có: Tài khoản tiền gửi của người hưởng                      10.000 USD
```

Nếu khoản tiền bị từ chối và được trả lại:

```text
Nợ: Tài khoản tiền đến chờ phân bổ/suspense                 10.000 USD
Có: Tài khoản thanh toán/nostro dùng để hoàn trả             10.000 USD
```

Đây là sơ đồ logic để hiểu vị trí nghĩa vụ, không phải định khoản bắt buộc cho mọi ngân hàng. Nếu phí đã bị khấu trừ hoặc hoàn trả bằng đồng tiền khác, số tiền thực tế và tài khoản đối ứng phải phản ánh đúng chứng từ.

Phải phân biệt hai mô hình:

- **Chờ trước ghi có:** tiền nằm trong tài khoản chờ; tài khoản khách hàng chưa tăng số dư sổ cái.
- **Ghi có rồi hạn chế:** tài khoản khách hàng đã tăng số dư sổ cái nhưng số dư khả dụng bị giảm bởi hold/phong tỏa. Đây không phải khoản suspense chưa phân bổ.

Không ghi có khách hàng và vẫn giữ toàn bộ cùng số tiền ở suspense như hai nghĩa vụ độc lập. Khi chuyển từ suspense sang tiền gửi khách hàng, phải tất toán đúng khoản chờ và giữ liên kết với bút toán gốc.

## 8. Ma trận xác định bên đang giữ tiền

| Bằng chứng cuối cùng hiện có | Kết luận tạm thời về vị trí tiền | Bên cần hành động tiếp theo |
|---|---|---|
| Chỉ có xác nhận khách hàng tạo lệnh; chưa có hold/debit. | Chưa có bằng chứng tiền bị trích; tiền có thể vẫn nằm trong tài khoản khách hàng. | Ngân hàng gửi kiểm tra tiếp nhận và trạng thái lệnh. |
| Có hold, chưa có debit. | Tiền vẫn trong tài khoản khách hàng nhưng bị dành riêng; ngân hàng gửi kiểm soát khoản giữ. | Ngân hàng gửi tiếp tục thực hiện hoặc giải phóng hold theo kết quả. |
| Có debit khách hàng, chưa có bằng chứng gửi/settlement. | Khách hàng đã bị trích; vị trí tiền chưa xác định ngoài sổ khách hàng. Có thể đang trong nghĩa vụ thanh toán nội bộ của ngân hàng gửi. | Ngân hàng gửi đối chiếu tài khoản chuyển tiền/clearing và nhật ký gửi. |
| Có bằng chứng gửi lệnh, chưa có xác nhận hệ thống/đối tác nhận. | Lệnh đã rời ngân hàng gửi; chưa xác định tiền đã chuyển hay đang ở bước nào. | Ngân hàng gửi tra cứu hệ thống/đối tác nhận lệnh. |
| Đã vào phiên bù trừ, chưa quyết toán. | Nghĩa vụ đang ở quy trình bù trừ; chưa đủ bằng chứng tiền đã đến ngân hàng nhận. | Đơn vị bù trừ/ngân hàng thành viên liên quan xác nhận kết quả phiên. |
| Có settlement debit ở ngân hàng gửi nhưng chưa có settlement credit phía nhận. | Tiền đã rời vị trí quyết toán của ngân hàng gửi theo bằng chứng; cần xác định bên nhận/đối ứng của chặng đó. | Ngân hàng gửi yêu cầu ngân hàng đại lý/đơn vị quyết toán truy vết. |
| Có settlement credit/nostro credit tại ngân hàng nhận, chưa ghi có khách hàng. | Ngân hàng nhận đã nhận tiền; có thể đang giữ ở suspense hoặc chờ xác minh/phân bổ. | Ngân hàng nhận xác định hồ sơ, người hưởng, hold hoặc lý do chưa ghi có. |
| Có bút toán suspense tại ngân hàng nhận. | Ngân hàng nhận đang quản lý khoản phải trả chưa phân bổ. | Ngân hàng nhận hoàn tất hồ sơ, ghi có hoặc quyết định trả lại. |
| Có bút toán ghi có tài khoản người hưởng nhưng khả dụng chưa tăng. | Tiền đã vào số dư sổ cái khách hàng nhưng đang bị hạn chế/hold. | Ngân hàng nhận xác minh căn cứ hạn chế và điều kiện giải phóng. |
| Có thông điệp return nhưng chưa có tiền hoàn/settlement credit. | Yêu cầu hoàn trả đã được phát hành; tiền chưa có bằng chứng quay về. | Ngân hàng gửi tiếp tục theo dõi ngân hàng trả và tài khoản quyết toán. |
| Có settlement credit hoàn trả và bút toán ghi có lại khách hàng. | Tiền đã quay về ngân hàng gửi và được hoàn cho khách hàng theo số tiền thực nhận. | Đối soát hoàn tất; giải thích chênh lệch phí/tỷ giá nếu có. |

Ma trận này là cách kết luận theo bằng chứng hiện có, không thay thế quy tắc thanh toán cụ thể. Nếu bằng chứng mâu thuẫn, cần ghi rõ mâu thuẫn và yêu cầu xác nhận bổ sung; không chọn một trạng thái thuận tiện để đóng tra soát.

## 9. Bằng chứng và thứ tự ưu tiên khi tra soát

Không phải mọi thông tin trạng thái đều có giá trị chứng minh như nhau. Dữ liệu hiển thị trên ứng dụng có thể chỉ là bản sao trạng thái; email hoặc lời nói của một bên có thể chưa phải xác nhận quyết toán. Khi cần xác định vị trí tiền, nên đối chiếu nhiều nguồn theo mức độ trực tiếp với sự kiện.

| Bằng chứng | Sự kiện có thể chứng minh | Giới hạn cần lưu ý |
|---|---|---|
| Sổ cái tài khoản khách hàng | Tài khoản nguồn đã ghi nợ hoặc tài khoản đích đã ghi có. | Không tự chứng minh settlement liên ngân hàng hoặc người hưởng cuối đã nhận. |
| Bản ghi hold/reservation | Số tiền đang bị giữ và thời điểm giữ/giải phóng. | Hold không phải debit và không chứng minh tiền đã rời ngân hàng. |
| Sao kê tài khoản nostro/vostro | Bút toán liên ngân hàng trên tài khoản đại lý. | Cần nối đúng tham chiếu; một bút toán có thể bao gồm nhiều giao dịch hoặc phí. |
| Xác nhận settlement của hệ thống/ngân hàng quyết toán | Nghĩa vụ đã quyết toán tại điểm được xác nhận. | Không nhất thiết chứng minh ngân hàng nhận đã ghi có tài khoản khách hàng. |
| Phản hồi của ngân hàng trung gian | Trạng thái nhận, chuyển tiếp, từ chối hoặc quyết toán tại chặng trung gian. | Cần phân biệt “đã nhận thông điệp” với “đã nhận/đã chuyển tiền”. |
| Xác nhận ghi có của ngân hàng thụ hưởng | Tài khoản người hưởng đã được ghi có theo số tiền/đồng tiền nêu. | Nếu khách hàng chưa sử dụng được tiền, cần kiểm tra hold/phong tỏa sau ghi có. |
| Thông điệp thanh toán/trạng thái (ví dụ ISO 20022/SWIFT) | Nội dung lệnh, tham chiếu, trạng thái và các bên liên quan theo trường được hỗ trợ. | Thông điệp “đã gửi/đã nhận” không đồng nghĩa đã quyết toán hoặc ghi có cuối. |
| Xác nhận khách hàng/người hưởng | Người hưởng có thấy khoản ghi có hoặc chưa thấy tiền. | Là thông tin hỗ trợ; cần đối chiếu với sổ ngân hàng và thời điểm cập nhật. |

Kết luận vững chắc thường cần ít nhất hai mảnh bằng chứng liên kết được cùng giao dịch: tham chiếu lệnh và bút toán/sao kê tương ứng; hoặc xác nhận settlement và xác nhận ngân hàng nhận. Không nên đặt một thứ tự ưu tiên tuyệt đối cho mọi tài liệu: sổ cái có thẩm quyền về bút toán của chính ngân hàng, còn xác nhận settlement của hệ thống có thẩm quyền về sự kiện quyết toán trong hệ thống đó.

## 10. Mã tham chiếu để nối các chặng

Một lệnh có thể có nhiều mã: mã yêu cầu ở kênh khách hàng, mã giao dịch nội bộ, sender's reference, End-to-End ID, UETR, mã phiên bù trừ, mã bút toán nostro và mã hồ sơ suspense. Tra soát cần duy trì bảng liên kết các mã này.

| Mã/thông tin | Dùng để làm gì |
|---|---|
| Mã yêu cầu khách hàng | Nhận diện ý định thanh toán và các lần khách hàng gửi lại. |
| Mã giao dịch nội bộ ngân hàng gửi | Nối lệnh với bút toán ghi nợ, phí và hồ sơ xử lý. |
| Sender's reference | Tham chiếu do ngân hàng gửi tạo và truyền sang đối tác. |
| End-to-End ID | Tham chiếu xuyên suốt trong các luồng ISO 20022 khi được sử dụng. |
| UETR | Mã theo dõi duy nhất trong các luồng SWIFT có hỗ trợ. |
| Clearing/settlement reference | Nối lệnh với phiên bù trừ và kết quả quyết toán. |
| Nostro statement reference | Nối bút toán tài khoản đại lý với giao dịch/đối tác. |
| Mã suspense/hồ sơ tiền chờ | Theo dõi khoản đã nhận nhưng chưa phân bổ hoặc chưa đủ điều kiện ghi có. |
| Return/recall reference | Nối yêu cầu thu hồi/hoàn trả với giao dịch gốc. |

Không dùng riêng tên người gửi, người hưởng, số tiền và ngày giao dịch để xác định khoản tiền trong chuỗi có nhiều giao dịch tương tự. Nếu ngân hàng đối tác tạo mã mới ở mỗi chặng, cần lưu ánh xạ mã mới với mã gốc và thời điểm nhận.

## 11. Quy trình tra soát để xác định bên đang giữ tiền

### Bước 1: Xác định sự kiện trên tài khoản khách hàng

Kiểm tra tài khoản nguồn có hold hay debit; số tiền chuyển và phí được xử lý riêng hay cùng lúc; ngày hạch toán/ngày giá trị; bút toán có bị đảo/hoàn chưa. Nếu chưa có debit, không được nói khách hàng đã mất tiền. Nếu có hold, xác định số tiền còn giữ và trạng thái lệnh.

### Bước 2: Xác nhận ngân hàng gửi đã phát lệnh chưa

Tra cứu nhật ký gửi và tham chiếu bên nhận. Nếu chưa phát lệnh, ngân hàng gửi chịu trách nhiệm xử lý trong nội bộ hoặc giải phóng hold theo kết quả. Nếu đã phát lệnh, ghi nhận thời điểm, kênh, ngân hàng nhận lệnh và mã tham chiếu.

### Bước 3: Xác định phương thức và điểm quyết toán

Làm rõ giao dịch đi qua chuyển nhanh, bù trừ theo lô, RTGS, mạng thẻ, chuyển nội bộ hay chuyển quốc tế. Mỗi phương thức có sự kiện quyết toán và nguồn xác nhận riêng. Không dùng trạng thái của một phương thức để suy ra phương thức khác.

### Bước 4: Đối chiếu tài khoản thanh toán/nostro

Kiểm tra bút toán tài khoản quyết toán của ngân hàng gửi và sao kê nostro/vostro. Xác định tiền đã bị ghi nợ khỏi tài khoản của ngân hàng gửi hay chưa, đối tác nhận là ai, số tiền/đồng tiền và ngày giá trị. Nếu có phí hoặc giao dịch gộp, tách đúng phần liên quan.

### Bước 5: Hỏi đúng ngân hàng đang ở chặng tiếp theo

Gửi tra soát đến thành viên đã nhận lệnh hoặc tiền theo bằng chứng. Yêu cầu họ xác nhận rõ: chỉ nhận thông điệp hay đã nhận tiền; đang chờ xử lý hay đã chuyển tiếp; đã quyết toán hay chưa; nếu giữ thì lý do và trạng thái; nếu đã chuyển thì mã tham chiếu/chặng tiếp theo.

### Bước 6: Xác nhận ngân hàng nhận và người hưởng

Nếu tiền đã đến ngân hàng nhận, kiểm tra ngân hàng nhận đã ghi có tài khoản người hưởng chưa. Nếu chưa, xác định tiền đang ở suspense, đang chờ bổ sung hồ sơ, bị từ chối do sai tài khoản hay bị hạn chế theo quy định. Nếu đã ghi có, xác định số tiền, đồng tiền, ngày giá trị và mọi hold/phong tỏa.

### Bước 7: Kết luận vị trí tiền và chủ thể hành động

Kết luận theo mẫu: “Bằng chứng cuối cùng xác nhận tiền đã đến [tổ chức/tài khoản/trạng thái] vào [thời điểm/ngày giá trị]. Hiện [bên] đang xử lý [bước cụ thể]. Bằng chứng còn thiếu là [dữ liệu]. Bước tiếp theo thuộc trách nhiệm [bên].” Nếu chưa xác định, nêu rõ điểm cuối cùng đã xác nhận và chặng chưa có bằng chứng.

### Bước 8: Theo dõi đến kết quả cuối

Theo dõi ghi có, từ chối hoặc hoàn trả. Không đóng hồ sơ khi chỉ mới nhận xác nhận “đã tiếp nhận tra soát”. Chỉ đóng khi trạng thái cuối và bút toán khách hàng/đối tác được đối chiếu, hoặc có quyết định xử lý theo quy định cho trường hợp không thể xác định.

## 12. Cách đặt câu hỏi tra soát cho từng bên

Tra soát hiệu quả cần hỏi sự kiện cụ thể, tránh câu hỏi chung “tiền đang ở đâu?”.

| Bên được hỏi | Câu hỏi cần xác nhận | Bằng chứng cần yêu cầu |
|---|---|---|
| Ngân hàng gửi | Đã ghi nợ khách hàng chưa? Đã gửi lệnh đến ai, lúc nào? Tiền đã bị ghi nợ tài khoản quyết toán/nostro chưa? | Bút toán khách hàng, nhật ký gửi, tham chiếu, sao kê tài khoản quyết toán. |
| Đơn vị chuyển mạch/định tuyến | Đã nhận lệnh chưa? Đã chuyển đến thành viên nào? Có mã lỗi hoặc trạng thái từ chối không? | Mã tiếp nhận, trạng thái định tuyến, thời điểm và thành viên nhận. |
| Đơn vị bù trừ | Lệnh vào phiên nào? Đã được chấp nhận, loại bỏ hay đưa vào kết quả bù trừ? Khi nào quyết toán? | Kết quả phiên, mã lệnh, trạng thái và tham chiếu settlement. |
| Ngân hàng quyết toán | Nghĩa vụ của thành viên nào đã bị ghi nợ/ghi có? Có kết quả settlement cuối chưa? | Xác nhận settlement và thông tin tài khoản quyết toán theo phạm vi được cung cấp. |
| Ngân hàng trung gian/đại lý | Đã nhận tiền hay chỉ nhận thông điệp? Đã chuyển tiếp/ghi có ngân hàng tiếp theo chưa? Có khoản phí hoặc khoản treo nào? | Sao kê nostro/vostro, tham chiếu đối ứng, xác nhận chặng tiếp theo và phí. |
| Ngân hàng nhận | Đã nhận settlement chưa? Tiền đã được ghi vào tài khoản suspense hay tài khoản khách hàng? Lý do chưa ghi có là gì? | Bút toán nhận tiền, mã suspense, hồ sơ chờ, bút toán ghi có/hold hoặc lý do từ chối. |
| Người hưởng | Tài khoản có ghi có chưa? Có hold hoặc thông báo bổ sung hồ sơ không? | Sao kê tài khoản, thông báo của ngân hàng nhận và thời điểm kiểm tra. |

Khi hỏi ngân hàng trung gian, cần phân biệt rõ “received the payment message” với “received/settled the funds”. Khi hỏi ngân hàng nhận, cần phân biệt “funds received by the bank” với “credited to beneficiary account”. Đây là hai cặp trạng thái thường bị hiểu nhầm trong tra soát.

## 13. Phân biệt giao dịch chưa rõ kết quả với giao dịch bị từ chối/hoàn trả

| Tình huống | Bản chất | Cách xử lý |
|---|---|---|
| Timeout tại kênh khách hàng | Không nhận được phản hồi đúng hạn; trạng thái phía ngân hàng có thể đã thay đổi. | Tra cứu mã gốc; không kết luận thất bại và không tạo lệnh mới khi chưa rõ. |
| Ngân hàng gửi chưa phát lệnh | Giao dịch chưa rời bước xử lý nội bộ. | Tiếp tục xử lý hoặc hủy; giải phóng hold nếu lệnh kết thúc trước debit. |
| Ngân hàng trung gian từ chối | Có phản hồi từ chối tại một chặng. | Xác định tiền đã bị trích/settled chưa; giải phóng hold hoặc theo dõi return. |
| Ngân hàng nhận từ chối ghi có | Tiền có thể đã đến ngân hàng nhận nhưng không thể ghi có người hưởng. | Theo dõi khoản tiền chờ và thông điệp return; chưa coi là tiền đã về ngân hàng gửi. |
| Yêu cầu recall đã gửi | Ngân hàng gửi đề nghị thu hồi khoản thanh toán. | Theo dõi chấp nhận/từ chối và tiền thực tế quay về; không ghi có lại chỉ vì đã gửi recall. |
| Return đã được chấp nhận nhưng chưa quyết toán | Bên nhận đã chấp nhận quy trình trả lại, tiền có thể vẫn đang đi ngược. | Tiếp tục theo dõi settlement và tài khoản đại lý. |
| Return đã quyết toán về ngân hàng gửi | Tiền đã quay về theo bằng chứng thanh toán. | Ghi có lại khách hàng theo số tiền thực nhận và phí/tỷ giá hợp lệ. |
| Đã ghi có người hưởng nhưng người hưởng báo chưa thấy | Có thể khác thời điểm hiển thị, sai tài khoản tra cứu hoặc hold sau ghi có. | Ngân hàng nhận kiểm tra sổ cái, tài khoản, ngày giá trị và hạn chế; không gửi lệnh lần hai. |

“Đã gửi yêu cầu hoàn trả” không đồng nghĩa “đã hoàn tiền”. “Ngân hàng nhận từ chối” không nhất thiết có nghĩa tiền đã quay về. Cần bằng chứng riêng cho sự kiện return và bút toán ghi có lại.

## 14. Giao dịch gửi lại và hai giao dịch hợp lệ cùng số tiền

Trong khi tra soát, khách hàng có thể gửi lại cùng lệnh vì chưa biết tiền đang ở đâu. Đồng thời, khách hàng có thể có hai lệnh độc lập cùng số tiền và cùng người nhận. Cần áp dụng định danh từng ý định và từng khoản quyết toán.

| Trường hợp | Dấu hiệu | Xử lý đúng |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã yêu cầu gốc, cùng nội dung đã xác nhận và cùng ý định. | Tra cứu giao dịch gốc; không ghi nợ hoặc phát lệnh lần hai. |
| Hai lệnh độc lập | Hai mã lệnh, hai xác nhận và hai tham chiếu thanh toán riêng. | Tra soát từng lệnh; có thể một lệnh thành công, lệnh kia đang chờ hoặc bị trả. |
| Cùng số tiền/người nhận nhưng mã khác | Chưa đủ để kết luận trùng hay độc lập. | Kiểm tra bằng chứng xác nhận, bút toán nguồn và tham chiếu settlement. |
| Thông điệp bị gửi lại nhưng chỉ một lần quyết toán | Có nhiều lần nhận thông điệp nhưng một lần ghi nợ/settlement. | Một khoản tiền; liên kết bản tin lặp vào hồ sơ gốc. |
| Hai khoản quyết toán riêng | Hai bút toán settlement hoặc hai tham chiếu độc lập. | Hai khoản tiền; không gộp chỉ vì số tiền giống nhau. |

Ví dụ, tài khoản người chuyển có hai lệnh độc lập `PAY-101` và `PAY-102`, mỗi lệnh 10.000.000 đồng. `PAY-101` đã quyết toán đến ngân hàng nhận nhưng đang nằm ở suspense do thiếu hồ sơ; `PAY-102` đang chờ phiên bù trừ. Không thể nói cả hai khoản đều đang ở ngân hàng nhận, cũng không thể coi `PAY-102` là lần gửi lại của `PAY-101`. Mỗi lệnh cần hồ sơ, tham chiếu và kết luận vị trí tiền riêng.

## 15. Tác động đến số dư khách hàng và bút toán

Để xác định tiền đang ở đâu, phải đối chiếu đồng thời số dư khách hàng và tài khoản trung gian. Các bút toán dưới đây là mô hình logic; tài khoản kế toán cụ thể phụ thuộc sơ đồ tài khoản của ngân hàng.

| Sự kiện | Số dư khách hàng | Tài khoản/ nghĩa vụ ngân hàng |
|---|---|---|
| Chỉ tạo lệnh | Không đổi. | Có thể có hồ sơ lệnh chờ, chưa có bút toán tiền. |
| Giữ chỗ | Số dư sổ cái không đổi; số dư khả dụng giảm. | Ghi nhận khoản hold/commitment theo hệ thống quản lý số dư. |
| Ghi nợ khách hàng trước settlement | Số dư sổ cái giảm. | Ngân hàng ghi nhận nghĩa vụ thanh toán/tiền đang chuyển cho đến khi quyết toán hoặc hoàn trả. |
| Settlement qua tài khoản đại lý | Không ghi nợ khách hàng lần nữa. | Tài khoản nostro/vostro hoặc tài khoản quyết toán thay đổi theo chặng. |
| Ngân hàng nhận vào suspense | Người hưởng chưa tăng số dư nếu chưa ghi có. | Tài khoản tiền đến chờ/phải trả chưa phân bổ tăng hoặc được duy trì. |
| Ghi có người hưởng | Số dư sổ cái người hưởng tăng; khả dụng phụ thuộc hold. | Giảm khoản suspense/phải trả và ghi nhận tiền gửi khách hàng. |
| Return hoàn về ngân hàng gửi | Người chuyển chưa được ghi có lại cho đến khi có căn cứ hoàn. | Tiền/settlement hoàn về; giảm khoản đang chuyển hoặc khoản phải thu/đối ứng. |
| Ghi có lại người chuyển | Số dư người chuyển tăng theo số tiền thực hoàn. | Tất toán nghĩa vụ hoàn trả; phí/tỷ giá được hạch toán riêng nếu có. |

Không được đồng thời giữ nguyên khoản hold và ghi nợ toàn bộ cùng số tiền khi tính số dư khả dụng. Khi hold được chuyển thành debit, phải tiêu thụ/giải phóng hold tương ứng. Không ghi có lại khách hàng chỉ vì đã gửi yêu cầu recall hoặc nhận thông báo “return initiated”.

## 16. Tải cao, độ trễ và bảo đảm tính đúng khi kết quả chưa rõ

Trong tải cao, trạng thái ở kênh khách hàng, sổ cái, hệ thống thanh toán và ngân hàng đối tác có thể cập nhật ở các thời điểm khác nhau. Yêu cầu nghiệp vụ phải xác định mục tiêu độ trễ riêng cho tiếp nhận lệnh, ghi nợ, gửi thông điệp, nhận xác nhận settlement, ghi có người hưởng và hoàn trả. Theo dõi p95/p99 theo phương thức, đồng tiền và kênh.

Các nguyên tắc cần bảo đảm:

- Mỗi ý định thanh toán chỉ có một tác động ghi nợ; gửi lại cùng mã phải trả trạng thái của lệnh gốc.
- Hai lệnh độc lập có mã và bằng chứng xác nhận riêng được theo dõi riêng, kể cả cùng số tiền/người nhận.
- Không suy ra vị trí tiền từ trạng thái giao diện; cần bằng chứng sổ cái, settlement hoặc xác nhận đối tác tương ứng.
- Không giải phóng hold khi lệnh vẫn có thể hoàn tất hoặc đã được gửi đi mà chưa có kết quả cuối.
- Không ghi có lại khách hàng trước khi có bằng chứng tiền đã hoàn về hoặc căn cứ chắc chắn theo chính sách.
- Không ghi có người hưởng hai lần do thông điệp đến bị gửi lại.
- Khoản suspense phải có tuổi nợ/tuổi treo, lý do, chủ sở hữu xử lý và thời hạn nhắc/đối soát.
- Giao dịch chưa rõ kết quả phải được đưa vào hàng đợi tra soát có mã, không bị tự động đóng là thất bại chỉ vì hết timeout.
- Khi nhiều yêu cầu tra soát cùng tham chiếu, gộp cập nhật vào một hồ sơ gốc; không tạo nhiều kết luận mâu thuẫn.
- Số dư sổ cái, số dư khả dụng, khoản hold, khoản phải trả đang chuyển và suspense phải đối chiếu được theo từng giao dịch.

Ví dụ, một tài khoản có hai lệnh độc lập cùng được ghi nợ trong tải cao. Nếu một lệnh đã settlement và một lệnh còn ở trạng thái pending, ngân hàng phải báo đúng hai trạng thái; không lấy trạng thái thành công của lệnh thứ nhất để kết luận lệnh thứ hai đã đến ngân hàng nhận. Nếu một lệnh bị gửi lại cùng mã, số dư không được giảm lần hai.

## 17. Đối soát cuối ngày và quản lý khoản tiền treo

Đối soát cần nối được lệnh khách hàng, bút toán tài khoản nguồn, bút toán quyết toán, sao kê tài khoản đại lý, hồ sơ suspense và kết quả ghi có/hoàn trả. Các kiểm tra tối thiểu:

1. Mọi debit khách hàng có lệnh gốc, tham chiếu và trạng thái thanh toán tương ứng.
2. Mọi hold còn hiệu lực thuộc một lệnh đang chờ hợp lệ; hold của lệnh đã ghi nợ/từ chối/hủy được tất toán đúng.
3. Mọi lệnh đã gửi có bằng chứng gửi và phản hồi/trạng thái tiếp theo hoặc hồ sơ tra soát mở.
4. Mọi settlement debit/credit trên tài khoản đại lý được ghép với lệnh hoặc nhóm lệnh phù hợp.
5. Khoản tiền đã nhận tại ngân hàng nhận nhưng chưa ghi có phải có hồ sơ suspense, người xử lý, lý do và thời hạn.
6. Mọi khoản ghi có khách hàng có bút toán nguồn tương ứng; không ghi có dựa trên thông điệp chưa quyết toán.
7. Mọi return/recall có mã tham chiếu và trạng thái; chỉ ghi có lại khách hàng khi có căn cứ hoàn.
8. Phí và tỷ giá được đối chiếu riêng, không làm sai lệch số tiền gốc.
9. Các lần gửi lại cùng mã không tạo debit, settlement hoặc credit trùng.
10. Hai giao dịch độc lập cùng số tiền có hồ sơ riêng và không bị gộp nhầm.

Quản lý suspense cần báo cáo ít nhất theo tuổi khoản treo, đồng tiền, ngân hàng gửi, người hưởng dự kiến, lý do chờ, số tiền, ngày giá trị và đơn vị chịu trách nhiệm. Khoản treo quá hạn phải có nhắc/escalation và quyết định xử lý; không tự động chuyển thành thu nhập hoặc xóa khỏi sổ để làm sạch số liệu.

Các sai lệch cần cảnh báo gồm: debit khách hàng không có lệnh gửi; lệnh gửi không có debit/hold theo chính sách; settlement debit không có đối tác nhận; settlement credit tại ngân hàng nhận không có hồ sơ tiền đến; suspense không giảm sau khi ghi có; khách hàng đã được ghi có lại nhưng tiền hoàn chưa về; và một tham chiếu có nhiều lần ghi có.

## 18. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Khách hàng bị ghi nợ nhưng không có bằng chứng gửi lệnh | Sổ cái, nhật ký gửi, tài khoản chuyển tiền chờ. | Ngân hàng gửi chịu trách nhiệm xác minh; xử lý hoàn/điều chỉnh nếu lệnh không được phát hành. |
| Có bằng chứng gửi nhưng chưa có phản hồi đối tác | Mã tham chiếu, trạng thái kênh, phản hồi hệ thống thanh toán. | Chưa kết luận tiền ở ngân hàng trung gian; tiếp tục tra soát chặng kế tiếp. |
| Đã vào phiên bù trừ nhưng chưa settlement | Kết quả phiên, thời gian cut-off và tài khoản quyết toán. | Xác định đang chờ phiên/quyết toán; không thông báo đã đến người nhận. |
| Ngân hàng gửi bị ghi nợ tài khoản nostro nhưng chưa rõ ngân hàng nhận | Sao kê nostro, đối ứng, tham chiếu và thông tin trung gian. | Truy vết đối tác tiếp theo; không gán tiền cho ngân hàng chỉ xuất hiện trong trường intermediary. |
| Ngân hàng nhận có settlement credit nhưng chưa ghi có khách hàng | Sổ nhận tiền, suspense, hồ sơ người hưởng và hạn chế tài khoản. | Ngân hàng nhận xác định lý do giữ/phân bổ; thông báo đúng trạng thái. |
| Người hưởng đã được ghi có nhưng tiền không khả dụng | Số dư sổ cái, hold/phong tỏa và căn cứ hạn chế. | Phân biệt ghi có với khả dụng; xử lý giải tỏa theo căn cứ. |
| Có thông điệp return nhưng tiền chưa về | Tham chiếu return, phản hồi đối tác và sao kê settlement. | Chưa ghi có lại người chuyển; tiếp tục theo dõi dòng tiền hoàn. |
| Tiền hoàn về thiếu do phí/tỷ giá | Số tiền gốc, phí từng chặng, đồng tiền và tỷ giá. | Ghi có số thực nhận; giải thích phần chênh lệch theo chứng từ. |
| Thông điệp bị gửi lại | Tham chiếu gốc, UETR/EndToEndId và bút toán. | Một khoản tiền; không tạo suspense hoặc ghi có trùng. |
| Hai khoản chuyển độc lập cùng số tiền | Hai tham chiếu và hai lần settlement riêng. | Hai hồ sơ riêng; không gộp theo tên/số tiền. |
| Tài khoản suspense không có người hưởng xác định | Thông tin lệnh, ngân hàng gửi và tham chiếu. | Yêu cầu bổ sung/tra soát; không tự phân bổ cho tài khoản gần giống. |
| Bằng chứng giữa các ngân hàng mâu thuẫn | Thời điểm, ngày giá trị, đồng tiền, tham chiếu và nguồn dữ liệu. | Mở tra soát liên ngân hàng; ghi rõ điểm chưa xác định và không đóng hồ sơ sớm. |

## 19. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Ngân hàng gửi đã ghi nợ nhưng chưa có settlement

Khách hàng chuyển 20.000.000 đồng. Sổ tài khoản khách hàng có bút toán debit, nhưng ngân hàng gửi chưa tìm thấy xác nhận từ hệ thống thanh toán và sao kê tài khoản quyết toán chưa có dòng debit tương ứng.

Kết luận hiện tại: khách hàng đã bị ghi nợ; chưa có bằng chứng khoản tiền đã rời vị trí quyết toán của ngân hàng gửi. Ngân hàng gửi phải kiểm tra tài khoản thanh toán nội bộ, hàng đợi gửi, kết quả timeout và mã tham chiếu. Không nói tiền đang ở ngân hàng nhận hoặc ngân hàng trung gian. Nếu xác nhận lệnh chưa được phát hành và không thể tiếp tục, ngân hàng xử lý hoàn/đảo theo quy trình.

### Ví dụ B: Ngân hàng trung gian đã chuyển tiếp nhưng chưa xác nhận ngân hàng nhận

Ngân hàng gửi chuyển 5.000 USD qua Bank B. Bank B xác nhận đã nhận thông điệp và chuyển tiếp đến Bank C, nhưng chưa có xác nhận settlement hoặc ghi có từ ngân hàng thụ hưởng.

Kết luận hiện tại: Bank B xác nhận đã xử lý/chuyển tiếp lệnh; vị trí tiền sau chặng đó chưa được chứng minh chỉ bằng thông điệp. Ngân hàng gửi cần yêu cầu Bank B cung cấp thông tin quyết toán/tài khoản đối ứng và tham chiếu Bank C; sau đó tra soát tiếp Bank C hoặc ngân hàng nhận. Không thông báo Bank B vẫn giữ tiền nếu không có bằng chứng.

### Ví dụ C: Ngân hàng nhận đã nhận tiền nhưng chờ hồ sơ

Bank D xác nhận đã nhận 3.000 EUR qua tài khoản đại lý và ghi nhận vào suspense vì tên người hưởng cần xác minh. Người hưởng chưa thấy số dư tăng.

Kết luận: tiền đã đến ngân hàng nhận ở cấp liên ngân hàng; ngân hàng nhận đang quản lý khoản phải trả chưa phân bổ trong suspense. Người hưởng cần bổ sung thông tin theo yêu cầu. Khi hồ sơ đạt, Bank D ghi giảm suspense và ghi có tài khoản người hưởng. Không yêu cầu ngân hàng gửi chuyển lại khoản tiền.

### Ví dụ D: Người hưởng đã được ghi có nhưng tài khoản bị hạn chế

Ngân hàng nhận xác nhận đã ghi có 10.000 USD vào tài khoản người hưởng, nhưng khách hàng báo số dư khả dụng chưa tăng. Kiểm tra cho thấy tài khoản đã tăng số dư sổ cái nhưng có hold theo căn cứ kiểm tra.

Kết luận: khoản tiền đã được ghi có cho người hưởng; ngân hàng nhận đang hạn chế khả năng sử dụng theo hồ sơ hold. Tra soát cần chuyển sang kiểm tra căn cứ và điều kiện giải phóng hold, không tiếp tục truy tìm tiền ở ngân hàng trung gian.

### Ví dụ E: Hai lệnh cùng số tiền ở hai chặng khác nhau

Người chuyển có hai lệnh độc lập `PAY-101` và `PAY-102`, mỗi lệnh 10.000.000 đồng. `PAY-101` đã đến ngân hàng nhận nhưng đang chờ xác minh; `PAY-102` mới được tiếp nhận vào phiên bù trừ.

Ngân hàng phải duy trì hai hồ sơ. Với `PAY-101`, ngân hàng nhận xác nhận vị trí tiền và lý do chờ. Với `PAY-102`, ngân hàng gửi/đơn vị bù trừ tiếp tục xác định kết quả phiên và settlement. Không dùng kết quả của một lệnh để kết luận lệnh còn lại.

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận khả năng xác định bên đang giữ tiền khi giao dịch chưa rõ kết quả. Thời hạn xử lý, SLA, quy tắc settlement và sơ đồ tài khoản phải lấy từ phương thức thanh toán, thỏa thuận đại lý và chính sách ngân hàng có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Khách hàng tạo lệnh nhưng chưa có hold/debit. | Không kết luận tiền đã bị trích; xác định lệnh mới được tiếp nhận hay chưa. |
| AC-02 | Có hold nhưng chưa ghi nợ. | Xác định tiền vẫn nằm trong tài khoản khách hàng dưới dạng khoản giữ; số dư khả dụng giảm đúng. |
| AC-03 | Khách hàng đã bị ghi nợ nhưng chưa có bằng chứng gửi/settlement. | Xác định ngân hàng gửi là bên phải tra cứu bước nội bộ; không kết luận tiền đã đến trung gian/ngân hàng nhận. |
| AC-04 | Lệnh đã gửi nhưng chưa có xác nhận quyết toán. | Phân biệt đã gửi thông điệp với đã chuyển tiền; lưu chặng cuối có bằng chứng và chặng chưa rõ. |
| AC-05 | Lệnh đã vào phiên bù trừ nhưng chưa settlement. | Xác định trạng thái phiên và ngân hàng/đơn vị chịu trách nhiệm bước kế tiếp; không báo đã ghi có người nhận. |
| AC-06 | Có settlement debit tại ngân hàng gửi/tài khoản đại lý. | Nối được bút toán với lệnh và xác định đối tác nhận của chặng thanh toán. |
| AC-07 | Ngân hàng trung gian xác nhận đã nhận thông điệp. | Không suy diễn thành đã nhận tiền; yêu cầu bằng chứng settlement hoặc trạng thái chuyển tiếp. |
| AC-08 | Ngân hàng trung gian xác nhận đã chuyển tiếp. | Lưu ngân hàng tiếp theo, tham chiếu và thời điểm; không kết luận trung gian vẫn giữ tiền. |
| AC-09 | Ngân hàng nhận có settlement credit/nostro credit. | Xác định tiền đã đến ngân hàng nhận; kiểm tra tiếp suspense hoặc ghi có người hưởng. |
| AC-10 | Ngân hàng nhận ghi nhận tiền trong suspense. | Có mã hồ sơ, số tiền/đồng tiền, lý do chờ, người xử lý và thời hạn; người hưởng chưa tăng số dư nếu chưa ghi có. |
| AC-11 | Ngân hàng nhận đã ghi có tài khoản người hưởng. | Có bút toán ghi có và số tiền/ngày giá trị; không tiếp tục nói tiền còn ở ngân hàng trung gian. |
| AC-12 | Tài khoản người hưởng đã ghi có nhưng bị hold. | Phân biệt số dư sổ cái với số dư khả dụng; có căn cứ, phạm vi và trạng thái hold. |
| AC-13 | Có yêu cầu recall/return nhưng chưa có settlement hoàn. | Không ghi có lại người chuyển; theo dõi yêu cầu và dòng tiền hoàn riêng. |
| AC-14 | Tiền hoàn đã settlement về ngân hàng gửi. | Có bằng chứng nhận hoàn và bút toán đối ứng; ghi có lại khách hàng theo số tiền thực nhận. |
| AC-15 | Có nhiều ngân hàng trung gian/đại lý. | Xác định đúng vai trò và trạng thái từng chặng; không nhầm ngân hàng định tuyến với bên đang giữ tiền. |
| AC-16 | Có nhiều mã tham chiếu cho một lệnh. | Duy trì ánh xạ mã kênh, mã nội bộ, UETR/EndToEndId, settlement, nostro và return về lệnh gốc. |
| AC-17 | Một lệnh bị gửi lại sau timeout. | Chỉ một lần ghi nợ/settlement/ghi có; lần gửi lại trả trạng thái của lệnh gốc. |
| AC-18 | Hai lệnh độc lập cùng số tiền/người nhận. | Tra soát riêng từng lệnh; không gộp khi có hai bằng chứng xác nhận/tham chiếu quyết toán riêng. |
| AC-19 | Tải cao, trạng thái các hệ thống cập nhật lệch thời điểm. | Độ trễ p95/p99 đáp ứng mục tiêu; trạng thái “chưa rõ” được giữ và không phát sinh debit/credit/return trùng. |
| AC-20 | Đối soát cuối ngày giao dịch chưa rõ kết quả. | Khớp sổ khách hàng, hold, tài khoản quyết toán/nostro, suspense, settlement, ghi có/return; mọi khoản treo có chủ xử lý và mã tra soát. |

Một kết luận “bên đang giữ tiền” chỉ được coi là có căn cứ khi ngân hàng chỉ ra được điểm cuối cùng đã xác nhận bằng chứng, tài khoản hoặc nghĩa vụ đang phản ánh khoản tiền, trạng thái ghi nợ/quyết toán/ghi có và tổ chức chịu trách nhiệm bước kế tiếp. Nếu chưa có bằng chứng đủ để xác định, kết luận phải là “vị trí tiền chưa xác định; đang tra soát từ [chặng cuối đã xác nhận] đến [chặng chưa có xác nhận]”. Mọi lần gửi lại cùng một lệnh chỉ có một tác động tài chính; hai lệnh độc lập phải có hồ sơ và kết quả riêng.
