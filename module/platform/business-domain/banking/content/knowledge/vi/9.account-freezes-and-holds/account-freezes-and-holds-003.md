# Phong tỏa toàn bộ, một phần và theo phạm vi giao dịch

## 1. Bản chất nghiệp vụ của phong tỏa và giữ tiền

Phong tỏa và giữ tiền đều hạn chế khả năng sử dụng một khoản tiền, nhưng căn cứ, phạm vi và vòng đời khác nhau. Khi phân tích nghiệp vụ ngân hàng, cần xác định rõ **đối tượng bị hạn chế**, **số tiền bị hạn chế**, **loại giao dịch bị chặn**, **thời hạn**, **người có thẩm quyền** và **điều kiện giải tỏa**.

Ba hình thức thường gặp:

- **Phong tỏa toàn bộ tài khoản hoặc toàn bộ tài sản thuộc phạm vi xác định:** hạn chế giao dịch trên toàn bộ tài khoản hoặc toàn bộ số tiền/tài sản được nêu trong căn cứ. “Toàn bộ” phải được hiểu theo đúng nội dung quyết định: có thể cấm ghi Nợ, cấm cả ghi Nợ và ghi Có, hoặc áp dụng một biện pháp cụ thể khác.
- **Phong tỏa một phần số dư:** chỉ một số tiền xác định bị hạn chế. Phần số dư còn lại vẫn có thể sử dụng nếu không có hạn chế khác và giao dịch đáp ứng điều kiện.
- **Giữ tiền theo phạm vi một giao dịch:** dành trước một khoản tiền để bảo đảm một lệnh đang xử lý, ví dụ giao dịch thẻ, chuyển tiền hoặc thanh toán. Khoản giữ chỗ gắn với mã giao dịch; khi giao dịch hoàn tất, khoản giữ được chuyển thành ghi Nợ hoặc được giải phóng nếu giao dịch thất bại/hủy hợp lệ.

Phong tỏa thường xuất phát từ căn cứ pháp lý, yêu cầu của cơ quan có thẩm quyền, thỏa thuận bảo đảm hoặc quyết định kiểm soát rủi ro theo chính sách được phép. Giữ tiền giao dịch thường là bước vận hành để tránh khách hàng sử dụng cùng một khoản tiền cho nhiều lệnh đang xử lý. Không được dùng trạng thái “hold” chung để thay thế căn cứ phong tỏa pháp lý; cũng không được coi một khoản giữ chỗ thanh toán là lệnh phong tỏa tài sản.

Phong tỏa/giữ tiền không mặc nhiên làm thay đổi quyền sở hữu số dư. Một khoản tiền bị hạn chế vẫn có thể được ghi nhận trong số dư ghi sổ của khách hàng, trong khi số dư khả dụng giảm. Bút toán kế toán chỉ phát sinh khi có nghiệp vụ tài chính thực tế như ghi Nợ, ghi Có, thu phí, trả lãi, hoàn trả hoặc chuyển tiền theo căn cứ hợp lệ. Việc ghi nhận trạng thái hạn chế cần có dấu vết quản lý riêng để kiểm soát số tiền và quyền sử dụng.

## 2. Phân biệt ba phạm vi hạn chế

### 2.1. Phong tỏa toàn bộ

Phong tỏa toàn bộ áp dụng cho toàn bộ tài khoản hoặc toàn bộ số tiền thuộc phạm vi căn cứ. Ngân hàng cần đọc chính xác nội dung yêu cầu để xác định:

- Phong tỏa toàn bộ một tài khoản hay toàn bộ tài khoản/tài sản của khách hàng tại ngân hàng.
- Cấm ghi Nợ, cấm ghi Có hay hạn chế cả hai chiều.
- Có cho phép thu phí, trả lãi, điều chỉnh sai sót, hoàn trả giao dịch hoặc nhận tiền đến hay không.
- Có áp dụng cho khoản tiền đang giữ chỗ, tiền gửi có kỳ hạn, khoản tiền mới ghi Có sau thời điểm phong tỏa hay không.
- Thời điểm bắt đầu, thời hạn, điều kiện rà soát và căn cứ giải tỏa.

Không suy ra “phong tỏa toàn bộ” đồng nghĩa mọi khoản ghi Có đều phải bị từ chối. Một căn cứ có thể chỉ cấm khách hàng rút/chuyển tiền, trong khi ngân hàng vẫn tiếp nhận tiền đến; căn cứ khác có thể yêu cầu xử lý cả khoản ghi Có. Hệ thống và nhân viên phải áp dụng đúng nội dung, không tự mở rộng hoặc thu hẹp phạm vi.

Nếu lệnh phong tỏa áp dụng cho toàn bộ số dư khả dụng, tài khoản có thể vẫn hiển thị số dư ghi sổ nhưng số dư khả dụng bằng 0. Nếu lệnh chỉ hạn chế giao dịch ghi Nợ, các giao dịch ghi Có vẫn có thể làm tăng số dư ghi sổ; số tiền mới ghi Có có bị phong tỏa tiếp hay không phải theo nội dung căn cứ và quy tắc được phê duyệt.

### 2.2. Phong tỏa một phần

Phong tỏa một phần xác định số tiền cụ thể, có thể theo số tiền cố định hoặc theo giới hạn được nêu trong căn cứ. Phần còn lại được tiếp tục sử dụng nếu không bị ràng buộc khác.

Ví dụ: tài khoản có số dư ghi sổ 100 triệu đồng. Ngân hàng nhận căn cứ hợp lệ phong tỏa 30 triệu đồng. Nếu không có khoản giữ chỗ khác và không có thấu chi, số dư khả dụng còn 70 triệu đồng. Số dư ghi sổ vẫn là 100 triệu đồng cho tới khi phát sinh bút toán tài chính.

Nếu số dư thấp hơn số tiền cần phong tỏa, ngân hàng phải áp dụng quy tắc của căn cứ: phong tỏa số tiền hiện có và tiếp tục theo dõi phần còn thiếu; chờ ghi Có để phong tỏa bổ sung; hoặc xử lý theo chỉ dẫn cụ thể. Không tự ghi nhận số tiền phong tỏa lớn hơn tài sản thực tế như thể tiền đã có trong tài khoản.

Khi có nhiều yêu cầu phong tỏa trên cùng tài khoản, ngân hàng cần xác định chúng có cộng dồn hay trùng lặp về cùng một khoản tiền. Không được trừ hai lần một khoản bị hạn chế nếu hai yêu cầu cùng tham chiếu một tài sản; cũng không được bỏ sót yêu cầu độc lập chỉ vì số tiền và khách hàng giống nhau.

### 2.3. Giữ tiền theo phạm vi giao dịch

Giữ tiền theo giao dịch là việc dành một khoản tiền để bảo đảm lệnh cụ thể đang được xử lý. Khoản giữ phải gắn với một mã giao dịch duy nhất, tài khoản nguồn, số tiền, loại tiền, người thụ hưởng/đơn vị chấp nhận, thời điểm tạo và trạng thái.

Ví dụ: khách hàng có 20 triệu đồng khả dụng và tạo lệnh chuyển 6 triệu đồng. Khi lệnh được tiếp nhận và ngân hàng quyết định giữ tiền, số dư ghi sổ có thể vẫn là 20 triệu đồng nhưng số dư khả dụng giảm còn 14 triệu đồng. Nếu lệnh thành công, ngân hàng ghi Nợ 6 triệu đồng và giải phóng khoản giữ tương ứng. Số dư ghi sổ còn 14 triệu đồng; số dư khả dụng cũng là 14 triệu đồng nếu không có khoản hạn chế khác.

Nếu lệnh bị từ chối hoặc hủy hợp lệ trước khi ghi Nợ, ngân hàng giải phóng 6 triệu đồng đã giữ. Số dư ghi sổ vẫn là 20 triệu đồng và số dư khả dụng trở lại 20 triệu đồng, trừ khi có giao dịch hoặc hạn chế khác.

Giữ tiền theo giao dịch không đồng nghĩa phong tỏa toàn bộ tài khoản. Khách hàng có thể tiếp tục sử dụng phần tiền còn lại và thực hiện lệnh khác nếu đủ số dư khả dụng, hạn mức và quyền phê duyệt.

## 3. Phân biệt số dư ghi sổ, số dư khả dụng và khoản bị hạn chế

### 3.1. Các chỉ tiêu phải theo dõi riêng

- **Số dư ghi sổ:** số tiền đã được ghi nhận trên sổ phụ tài khoản sau các bút toán đã hạch toán.
- **Số dư khả dụng:** số tiền khách hàng được phép sử dụng tại thời điểm kiểm tra sau khi xét các khoản phong tỏa, giữ chỗ, giao dịch đã dành tiền và hạn mức thấu chi còn khả dụng nếu có.
- **Số tiền phong tỏa:** khoản tiền bị hạn chế theo một căn cứ có hiệu lực; cần lưu số tiền, phạm vi, lý do và thời hạn.
- **Số tiền giữ chỗ:** khoản tiền được dành cho một giao dịch cụ thể đang xử lý; phải liên kết với mã giao dịch và trạng thái của giao dịch đó.
- **Khoản ghi Nợ đang chờ/đã hạch toán:** phải phân biệt giao dịch đã làm giảm số dư ghi sổ với khoản mới chỉ được giữ chỗ. Không trừ cùng khoản tiền ở cả hai trạng thái.

Công thức khái quát khi không có các cấu phần đặc biệt:

\[
\text{Số dư khả dụng} = \text{Số dư ghi sổ} - \text{Tổng hạn chế ghi Nợ còn hiệu lực} + \text{Thấu chi còn khả dụng}
\]

Trong đó, tổng hạn chế ghi Nợ phải tính các khoản phong tỏa và giữ chỗ không bị trùng lặp. Nếu giao dịch đã được ghi Nợ vào sổ phụ, khoản giữ chỗ tương ứng phải được giải phóng; không tiếp tục tính nó như một khoản trừ khả dụng riêng. Công thức thực tế còn phụ thuộc cách ngân hàng xử lý giao dịch chờ ghi Có, phí, giao dịch ngoại tệ và giới hạn theo sản phẩm.

### 3.2. Ví dụ tính số dư

Tài khoản có số dư ghi sổ 80 triệu đồng, phong tỏa 15 triệu đồng và đang giữ chỗ 10 triệu đồng cho một lệnh chuyển. Không có thấu chi hoặc hạn chế khác.

\[
80 - 15 - 10 = 55\text{ triệu đồng khả dụng}
\]

Khi lệnh 10 triệu đồng thành công, sổ phụ ghi Nợ 10 triệu đồng và khoản giữ chỗ được giải phóng. Số dư ghi sổ còn 70 triệu đồng; số dư khả dụng còn 55 triệu đồng vì khoản phong tỏa 15 triệu đồng vẫn hiệu lực. Nếu ngân hàng vừa ghi Nợ 10 triệu vừa tiếp tục trừ khoản giữ chỗ 10 triệu, số dư khả dụng sẽ bị giảm sai thêm 10 triệu.

### 3.3. Phân biệt hạn chế ghi Nợ và hạn chế ghi Có

Một chỉ dẫn phong tỏa có thể giới hạn một hoặc cả hai chiều giao dịch. Do đó, trạng thái tài khoản phải thể hiện rõ:

| Loại hạn chế | Giao dịch ghi Nợ | Giao dịch ghi Có | Cách theo dõi |
|---|---|---|---|
| Chỉ hạn chế ghi Nợ | Từ chối hoặc chờ theo căn cứ | Tiếp nhận nếu không bị cấm | Số dư ghi sổ có thể tăng; số dư khả dụng vẫn bị hạn chế |
| Chỉ hạn chế ghi Có | Theo quy tắc được phép | Từ chối/hoàn trả/chuyển xử lý theo căn cứ | Ghi nhận kết quả tiền đến và lý do không ghi Có |
| Hạn chế cả hai chiều | Không thực hiện giao dịch thông thường | Không thực hiện ghi Có thông thường nếu căn cứ yêu cầu | Theo dõi khoản tiền đến, giao dịch tự động và ngoại lệ theo chỉ dẫn |
| Giữ chỗ một giao dịch | Chỉ dành số tiền của lệnh cụ thể | Không tự cấm các khoản ghi Có khác | Gắn với mã giao dịch và giải phóng/chuyển ghi Nợ theo kết quả |

Các ngoại lệ như lãi tiền gửi, phí bắt buộc, giao dịch hoàn trả, điều chỉnh sai sót, tiền đến tự động hoặc giao dịch đã cam kết trước đó phải được quy định riêng. Không tự động cho phép hoặc từ chối các ngoại lệ này khi căn cứ phong tỏa không nói rõ.

## 4. Căn cứ tạo phong tỏa và thẩm quyền phê duyệt

### 4.1. Nhóm căn cứ

| Nhóm căn cứ | Ví dụ | Nội dung phải xác định |
|---|---|---|
| Yêu cầu của cơ quan có thẩm quyền | Quyết định phong tỏa, kê biên, yêu cầu bảo toàn tài sản hoặc văn bản theo quy định | Cơ quan ban hành, đối tượng, tài khoản/tài sản, số tiền, phạm vi, thời hạn và nghĩa vụ báo cáo |
| Thỏa thuận/hợp đồng bảo đảm | Tiền gửi cầm cố, ký quỹ, bảo đảm nghĩa vụ | Hợp đồng, nghĩa vụ được bảo đảm, số tiền, điều kiện giải tỏa và quyền xử lý tài sản |
| Yêu cầu của khách hàng | Khách hàng tự yêu cầu khóa/giữ một khoản tiền hoặc đặt cọc theo sản phẩm | Chủ thể yêu cầu, mục đích, phạm vi, thời hạn, khả năng hủy và phí nếu có |
| Kiểm soát rủi ro/gian lận | Tín hiệu giao dịch bất thường, nghi ngờ chiếm đoạt tài khoản hoặc yêu cầu xác minh | Chính sách cho phép, mức độ rủi ro, phạm vi tạm thời, thời hạn rà soát và cấp phê duyệt |
| Tranh chấp hoặc tra soát | Tranh chấp giao dịch, yêu cầu giữ tiền trong thời gian điều tra theo quy trình | Căn cứ hợp đồng/quy định, số tiền tranh chấp, thời hạn và điều kiện kết thúc |

Các nhóm này không có cùng hiệu lực. Một yêu cầu của khách hàng về khóa thẻ hoặc giữ tiền cho giao dịch không thay thế quyết định phong tỏa từ cơ quan có thẩm quyền. Một cảnh báo rủi ro nội bộ cũng không tự động cho phép ngân hàng phong tỏa tài sản vô thời hạn. Phải xác định chính sách, pháp luật và thẩm quyền cho từng loại biện pháp.

### 4.2. Nội dung tối thiểu của yêu cầu phong tỏa

Hồ sơ yêu cầu cần có:

1. Mã căn cứ/văn bản/hợp đồng và đơn vị phát hành hoặc người yêu cầu.
2. Khách hàng, CIF, tài khoản, loại tiền và tài sản thuộc phạm vi.
3. Số tiền phong tỏa hoặc nguyên tắc xác định số tiền.
4. Phạm vi: toàn bộ hay một phần; ghi Nợ, ghi Có hay cả hai; áp dụng cho tiền hiện có hay cả tiền ghi Có trong tương lai.
5. Ngày giờ bắt đầu, thời hạn hoặc điều kiện kết thúc.
6. Giao dịch ngoại lệ được phép và cách xử lý lãi, phí, khoản đến hạn hoặc giao dịch đang chờ.
7. Người tiếp nhận, người kiểm tra, người phê duyệt và đơn vị chịu trách nhiệm theo dõi.
8. Yêu cầu thông báo cho khách hàng/cơ quan liên quan và giới hạn tiết lộ nếu có.

Nếu văn bản không nêu rõ tài khoản hoặc số tiền, ngân hàng phải xử lý theo quy trình xác minh và xin hướng dẫn từ đơn vị có thẩm quyền. Không tự chọn tài khoản hoặc mở rộng sang tài sản khác dựa trên phỏng đoán.

### 4.3. Phân quyền và kiểm soát độc lập

Người tiếp nhận yêu cầu không mặc nhiên có quyền phê duyệt phong tỏa. Ma trận thẩm quyền cần phân biệt người nhập căn cứ, người kiểm tra tính hợp lệ, người phê duyệt, người thực hiện trên tài khoản và người rà soát định kỳ.

Biện pháp có tác động lớn như phong tỏa toàn bộ, phong tỏa nhiều tài khoản hoặc thay đổi phạm vi cần được phê duyệt theo cấp tương ứng. Việc thay đổi số tiền, thời hạn hoặc giải tỏa phải có căn cứ và cấp duyệt phù hợp. Nếu yêu cầu từ cơ quan có thẩm quyền cần thực hiện khẩn cấp, quy trình phải nêu rõ cách tiếp nhận, xác thực và phê duyệt sau theo quy định; không bỏ dấu vết người thực hiện.

## 5. Vòng đời phong tỏa và giữ tiền

### 5.1. Tạo mới và áp dụng

Khi tiếp nhận yêu cầu, ngân hàng xác minh căn cứ, đối tượng, tài khoản, số tiền, phạm vi và thẩm quyền. Sau khi được phê duyệt, ngân hàng tạo một hồ sơ hạn chế có mã duy nhất và liên kết tới tài khoản/tài sản tương ứng.

Trước khi áp dụng, cần kiểm tra các khoản đã bị phong tỏa hoặc giữ chỗ để tránh phong tỏa trùng số tiền. Nếu tài khoản có 20 triệu đồng khả dụng nhưng đã có một khoản giữ chỗ 5 triệu đồng, yêu cầu phong tỏa thêm 10 triệu đồng phải được tính trên cơ sở chính sách xác định phạm vi và số tiền còn có thể hạn chế; không tự coi 20 triệu đồng vẫn hoàn toàn chưa bị ràng buộc.

Sau khi áp dụng, ngân hàng phải cập nhật trạng thái và số dư khả dụng nhất quán trên các kênh, đồng thời lưu thời điểm hiệu lực. Nếu có độ trễ đồng bộ, cần xác định giao dịch nào đã được tiếp nhận trước thời điểm phong tỏa và cách xử lý giao dịch đang xử lý dở.

### 5.2. Theo dõi trong thời gian hiệu lực

Mỗi hồ sơ hạn chế cần theo dõi:

- Số tiền ban đầu, số tiền còn bị hạn chế và số tiền đã được xử lý.
- Tài khoản/tài sản bị áp dụng và phạm vi giao dịch.
- Căn cứ, trạng thái, ngày bắt đầu, ngày rà soát và ngày hết hạn.
- Các lần tăng/giảm số tiền, thay đổi phạm vi hoặc chuyển tài khoản.
- Giao dịch ghi Có, ghi Nợ, khoản giữ chỗ và giao dịch hoàn trả liên quan.
- Người xử lý, người phê duyệt và tài liệu chứng minh.

Phong tỏa có thời hạn phải được rà soát trước khi hết hạn. Không để một khoản giữ chỗ giao dịch tồn tại vô thời hạn do không có tác vụ giải phóng. Ngược lại, không tự hết hiệu lực một phong tỏa có căn cứ vẫn còn hiệu lực chỉ vì đến ngày rà soát nếu văn bản yêu cầu duy trì cho tới khi có quyết định mới.

### 5.3. Thay đổi số tiền hoặc phạm vi

Khi số tiền phong tỏa tăng, giảm hoặc chuyển từ một phần sang toàn bộ, phải có căn cứ thay đổi và lưu phiên bản trước/sau. Nếu một phần tiền được giải tỏa nhưng phần còn lại tiếp tục bị hạn chế, số dư khả dụng phải tăng đúng phần được giải tỏa.

Ví dụ: ban đầu phong tỏa 30 triệu đồng; sau khi có văn bản mới, ngân hàng được giải tỏa 10 triệu và tiếp tục giữ 20 triệu. Số dư khả dụng tăng 10 triệu đồng, không phải 30 triệu. Hồ sơ phải liên kết văn bản mới với hồ sơ ban đầu.

### 5.4. Giải tỏa hoặc kết thúc giữ tiền

Giải tỏa chỉ được thực hiện khi có điều kiện kết thúc hợp lệ: văn bản giải tỏa, hết hiệu lực theo căn cứ, hoàn thành nghĩa vụ bảo đảm, khách hàng hủy chỉ dẫn giữ tiền trong thời gian được phép, hoặc giao dịch bị từ chối/hủy theo quy tắc.

Trước khi giải tỏa, ngân hàng cần xác định không còn căn cứ độc lập khác trên cùng khoản tiền. Nếu tài khoản có hai yêu cầu phong tỏa độc lập, việc giải tỏa một yêu cầu không tự giải phóng khoản tiền vẫn bị yêu cầu còn lại hạn chế.

Đối với khoản giữ chỗ giao dịch:

- Thành công: chuyển khoản giữ thành ghi Nợ theo số tiền thực tế; giải phóng phần giữ thừa nếu có.
- Thất bại/hủy: giải phóng toàn bộ khoản giữ nếu không còn nghĩa vụ liên quan.
- Thành công một phần: ghi Nợ phần đã hoàn tất, giải phóng phần còn lại theo trạng thái đối tác.
- Chưa rõ kết quả: giữ nguyên trạng thái chờ và tra soát theo mã giao dịch; không tự giải phóng chỉ vì hết thời gian chờ.

## 6. Tác động tới giao dịch ghi Nợ và ghi Có

### 6.1. Giao dịch ghi Nợ

Trước khi chấp nhận ghi Nợ, ngân hàng phải kiểm tra tổng các hạn chế còn hiệu lực và phạm vi của từng hạn chế. Một tài khoản chỉ bị phong tỏa một phần vẫn có thể thực hiện giao dịch trong phần khả dụng nếu lệnh không vi phạm căn cứ nào khác.

Ví dụ: số dư ghi sổ 100 triệu đồng, phong tỏa 30 triệu đồng. Khách hàng yêu cầu chuyển 50 triệu đồng. Nếu không có giữ chỗ hoặc hạn chế khác, số dư khả dụng là 70 triệu đồng nên lệnh có thể tiếp tục qua các kiểm tra khác. Lệnh chuyển 80 triệu đồng phải bị từ chối hoặc xử lý theo thấu chi hợp lệ nếu sản phẩm và căn cứ cho phép; không được lấy 100 triệu số dư ghi sổ làm cơ sở duy nhất.

Nếu tài khoản bị phong tỏa toàn bộ ghi Nợ, lệnh chuyển tiền, rút tiền hoặc thanh toán thông thường phải bị từ chối/chờ theo đúng căn cứ, kể cả khi số dư ghi sổ lớn hơn 0.

### 6.2. Giao dịch ghi Có

Ngân hàng phải xác định căn cứ có cho phép nhận tiền đến không. Nếu được phép ghi Có, số dư ghi sổ tăng theo bút toán; số tiền mới ghi Có có thể tiếp tục bị hạn chế nếu căn cứ áp dụng cho tài sản phát sinh trong thời gian phong tỏa.

Nếu căn cứ cấm ghi Có, ngân hàng phải xử lý thông điệp tiền đến theo quy tắc: từ chối, hoàn trả, chuyển tài khoản chờ hoặc báo cáo. Không ghi Có vào tài khoản khách hàng rồi để số dư khả dụng tăng ngoài phạm vi hạn chế. Cũng không được tự hoàn trả tiền nếu văn bản yêu cầu giữ nguyên tài sản hoặc có quy trình riêng.

### 6.3. Giao dịch tự động và ngoại lệ

Các giao dịch như trả lãi, thu phí định kỳ, trả nợ tự động, hoàn tiền thẻ, hoàn trả chuyển khoản hoặc điều chỉnh sai sót cần được quy định rõ theo từng loại phong tỏa. Một lệnh cấm ghi Nợ có thể ảnh hưởng đến thu phí và trả nợ tự động; một yêu cầu bảo toàn tài sản có thể có cách xử lý khác.

Không tự động cho phép ghi Nợ phí vì phí đã được thiết lập định kỳ. Phải kiểm tra căn cứ có cho phép ngoại lệ hay không. Tương tự, không được bỏ qua giao dịch hoàn trả hợp lệ chỉ vì tài khoản đang bị hạn chế; cần xác định hoàn trả là ghi Có cho khách hàng, hoàn lại nguồn tiền hay chuyển sang tài khoản chờ theo yêu cầu.

## 7. Bút toán và ví dụ tác động tài chính

### 7.1. Tạo phong tỏa một phần

Tài khoản khách hàng có số dư ghi sổ 100 triệu đồng. Ngân hàng phong tỏa 30 triệu đồng theo căn cứ hợp lệ, không phát sinh thanh toán hoặc chuyển quyền sở hữu.

| Chỉ tiêu | Trước phong tỏa | Sau phong tỏa |
|---|---:|---:|
| Số dư ghi sổ | 100.000.000 | 100.000.000 |
| Số tiền phong tỏa | 0 | 30.000.000 |
| Số dư khả dụng (giả định không có khoản khác) | 100.000.000 | 70.000.000 |

Việc phong tỏa được ghi nhận trong hồ sơ quản lý hạn chế/chi tiết số dư bị ràng buộc theo cơ chế kế toán và sản phẩm của ngân hàng. Không ghi Nợ tiền gửi khách hàng 30 triệu đồng chỉ vì tạo phong tỏa, trừ khi có nghiệp vụ pháp lý/kế toán riêng yêu cầu chuyển tiền sang tài khoản khác.

### 7.2. Khách hàng chuyển tiền từ phần khả dụng

Sau phong tỏa, khách hàng chuyển 50 triệu đồng từ phần khả dụng. Khi giao dịch hoàn tất, bút toán minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 | |
| Tài khoản thanh toán/đối ứng chuyển tiền | | 50.000.000 |

Sau ghi Nợ, số dư ghi sổ còn 50 triệu đồng; 30 triệu đồng vẫn bị phong tỏa; số dư khả dụng còn 20 triệu đồng. Nếu lệnh bị từ chối, không phát sinh bút toán ghi Nợ và số dư khả dụng vẫn là 70 triệu đồng.

### 7.3. Giữ tiền rồi ghi Nợ

Tài khoản có 20 triệu đồng khả dụng. Lệnh chuyển 6 triệu được tiếp nhận và giữ tiền:

| Giai đoạn | Số dư ghi sổ | Khoản giữ chỗ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh | 20.000.000 | 0 | 20.000.000 |
| Đã giữ tiền | 20.000.000 | 6.000.000 | 14.000.000 |
| Thành công, đã ghi Nợ | 14.000.000 | 0 | 14.000.000 |
| Thất bại, đã giải phóng | 20.000.000 | 0 | 20.000.000 |

Khi ghi Nợ, ngân hàng hạch toán giảm nghĩa vụ tiền gửi và ghi Có tài khoản thanh toán/đối ứng phù hợp. Khi thất bại, giải phóng giữ chỗ không tạo bút toán ghi Có tiền gửi vì trước đó chưa ghi Nợ số tiền này.

### 7.4. Phong tỏa toàn bộ và tiền đến

Tài khoản bị phong tỏa toàn bộ ghi Nợ nhưng căn cứ vẫn cho phép nhận tiền đến. Một khoản 12 triệu đồng được chuyển vào tài khoản. Nếu được phép ghi Có, bút toán ghi Có tiền gửi khách hàng tăng 12 triệu đồng; số dư ghi sổ tăng nhưng số dư khả dụng vẫn bị hạn chế theo phạm vi phong tỏa. Nếu căn cứ yêu cầu cả ghi Có, ngân hàng xử lý khoản tiền đến theo chỉ dẫn và không tự ghi Có khả dụng cho khách hàng.

## 8. Nhiều phong tỏa và thứ tự xử lý

Một tài khoản có thể đồng thời có phong tỏa pháp lý, tiền gửi cầm cố, khoản giữ chỗ thanh toán và khoản hạn chế rủi ro. Ngân hàng phải lưu từng căn cứ độc lập và xác định cách cộng gộp số tiền bị hạn chế.

Ví dụ: số dư ghi sổ 100 triệu đồng; có 20 triệu đồng tiền gửi cầm cố, 10 triệu đồng giữ chỗ cho lệnh chuyển và 15 triệu đồng bị phong tỏa theo yêu cầu khác. Nếu ba khoản không trùng lặp và đều hạn chế ghi Nợ, số dư khả dụng là 55 triệu đồng. Nếu khoản phong tỏa 15 triệu thực tế bao gồm chính khoản cầm cố 20 triệu theo cùng tài sản, không được cộng cơ học thành 45 triệu; cần đối chiếu phạm vi và quan hệ giữa các căn cứ.

Quy tắc ưu tiên phải dựa trên pháp luật, nội dung văn bản, hợp đồng và hướng dẫn của đơn vị có thẩm quyền. Không tự đặt thứ tự ưu tiên chỉ theo thời điểm nhập hệ thống. Khi hai căn cứ mâu thuẫn hoặc không xác định được phần tài sản trùng nhau, chuyển cấp xử lý và giữ trạng thái thận trọng trong phạm vi được phép.

Các thay đổi cần xử lý theo thứ tự có kiểm soát:

1. Ghi nhận yêu cầu mới và xác định căn cứ có hiệu lực.
2. Đối chiếu các khoản phong tỏa/giữ chỗ hiện hữu trên tài khoản và tài sản liên quan.
3. Xác định phần tiền mới bị hạn chế, phần trùng và phần còn khả dụng.
4. Phê duyệt thay đổi theo đúng thẩm quyền.
5. Cập nhật trạng thái và số dư khả dụng trên các kênh.
6. Đối soát lại tổng số tiền bị hạn chế và lịch sử giao dịch.

## 9. Gửi lại lệnh, hai lệnh hợp lệ và giữ tiền trùng

### 9.1. Một lệnh được gửi lại

Khách hàng gửi lệnh chuyển 8 triệu đồng với mã yêu cầu `HOLD-1001`. Ngân hàng đã tiếp nhận lệnh và tạo khoản giữ chỗ 8 triệu đồng, nhưng phản hồi bị mất. Kênh gửi lại cùng mã `HOLD-1001` với cùng dữ liệu.

Đây là **một giao dịch nghiệp vụ**. Ngân hàng tra cứu lệnh gốc và trả trạng thái hiện tại; không tạo khoản giữ chỗ thứ hai và không ghi Nợ lần hai. Nếu cùng mã nhưng số tiền, tài khoản nguồn hoặc người thụ hưởng thay đổi, ngân hàng từ chối xung đột và yêu cầu mã mới.

### 9.2. Hai lệnh hợp lệ cùng số tiền

Khách hàng chủ động tạo hai lệnh riêng `HOLD-2001` và `HOLD-2002`, mỗi lệnh 8 triệu đồng. Đây là hai giao dịch độc lập nếu khách hàng xác nhận riêng từng lệnh. Mỗi lệnh có thể tạo một khoản giữ chỗ riêng; ngân hàng phải kiểm tra tổng số tiền còn khả dụng để không dành cùng một phần số dư hai lần.

Nếu tài khoản có 12 triệu đồng khả dụng, lệnh đầu giữ 8 triệu đồng thì chỉ còn 4 triệu đồng khả dụng. Lệnh thứ hai 8 triệu đồng phải bị từ chối/chờ theo quy tắc, trừ khi có nguồn khả dụng hoặc thấu chi hợp lệ. Không gộp hai lệnh chỉ vì số tiền và người thụ hưởng giống nhau.

| Tiêu chí | Gửi lại cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã yêu cầu | Cùng một mã | Hai mã riêng |
| Ý định khách hàng | Một lần chuyển, gửi lại do chưa nhận phản hồi | Hai lần chuyển được xác nhận riêng |
| Khoản giữ chỗ | Một khoản giữ cho lệnh gốc | Mỗi lệnh có khoản giữ riêng nếu được chấp nhận |
| Ghi Nợ | Tối đa một lần cho lệnh gốc | Mỗi lệnh một lần nếu hoàn tất |
| Xử lý khi cùng mã có dữ liệu khác | Từ chối xung đột | Tạo lệnh mới với mã mới |

Không dùng riêng tài khoản nguồn, số tiền, người thụ hưởng và thời gian gần nhau để nhận diện retry. Phải dùng mã yêu cầu và ý định giao dịch đã xác nhận.

## 10. Giao dịch đồng thời và tải cao

Khi nhiều lệnh đồng thời sử dụng cùng số dư khả dụng, ngân hàng phải bảo đảm kiểm tra và dành tiền nhất quán. Nếu hai lệnh 7 triệu đồng cùng kiểm tra một tài khoản có 10 triệu đồng khả dụng trước khi lệnh nào tạo giữ chỗ, cả hai có thể cùng thấy đủ tiền. Kết quả đúng là chỉ một lệnh được giữ tiền; lệnh còn lại phải đánh giá lại số dư sau khi khoản giữ đầu tiên có hiệu lực.

Các yêu cầu nghiệp vụ cần xác định:

- Thời gian phản hồi p95/p99 cho tạo, sửa, giải phóng phong tỏa và tạo/hoàn tất khoản giữ chỗ.
- Thời gian đồng bộ trạng thái hạn chế giữa quầy, ngân hàng số, thẻ và các kênh thanh toán.
- Mức tải đồng thời theo tài khoản và số lượng lệnh; không để nhiều lệnh cùng sử dụng một phần số dư.
- Cách xử lý khi dịch vụ nhận lệnh, hệ thống đối tác hoặc nguồn căn cứ phong tỏa không sẵn sàng.
- Thời gian tối đa khoản giữ chỗ được tồn tại theo từng sản phẩm và cơ chế cảnh báo khi quá hạn.
- Số lượng khoản phong tỏa/giữ chỗ chờ rà soát, tuổi khoản treo và thời gian xử lý.

Có thể dùng mục tiêu tham chiếu p95 không quá 2 giây cho thao tác giữ tiền nội bộ trực tuyến, nhưng đây chỉ là giả định để xây dựng SLA, không phải chuẩn chung. Thời gian phản hồi của đối tác thanh toán và thời gian xử lý căn cứ pháp lý phải được đo riêng.

Không được đánh đổi tính đúng của số dư để đạt độ trễ thấp. Khi chưa xác định được giao dịch đã thành công hay chưa, phải giữ trạng thái chưa rõ kết quả, không tạo giữ tiền hoặc ghi Nợ lần nữa và không giải phóng khoản đang có rủi ro bị thanh toán hai lần.

## 11. Giao dịch chưa rõ kết quả và đối soát

### 11.1. Trạng thái phải tách biệt

Một lệnh có thể ở các trạng thái nghiệp vụ và tài chính khác nhau:

- Đã tiếp nhận nhưng chưa kiểm tra đủ điều kiện.
- Đã được phê duyệt nhưng chưa giữ tiền.
- Đã giữ tiền, chưa gửi sang đối tác.
- Đã gửi đối tác, đang chờ phản hồi.
- Đối tác xác nhận thành công, chờ ghi Nợ/ghi Có cuối cùng.
- Đã hạch toán thành công.
- Đối tác xác nhận thất bại hoặc hoàn trả.
- Chưa rõ kết quả, đang tra soát.

Không dùng một trạng thái “pending” cho mọi trường hợp. Nhân viên cần biết số tiền đã bị giữ chưa, đã giảm số dư ghi sổ chưa, khoản tiền đang nằm ở tài khoản trung gian nào và giao dịch nào đang chờ đối tác.

### 11.2. Quy tắc xử lý khi chưa rõ kết quả

1. Giữ nguyên mã yêu cầu và mã tham chiếu của lệnh ban đầu.
2. Xác định khoản tiền đang được giữ, đã ghi Nợ hay chưa bị tác động.
3. Tra cứu kết quả với mạng thanh toán/đối tác bằng mã tham chiếu gốc.
4. Không gửi lại thành lệnh mới nếu đó chỉ là retry của cùng yêu cầu.
5. Không tự giải phóng khoản giữ hoặc đảo bút toán chỉ vì hết thời gian chờ.
6. Khi xác nhận thành công, hoàn tất đúng giao dịch gốc và giải phóng khoản giữ tương ứng.
7. Khi xác nhận thất bại/hoàn trả, giải phóng khoản giữ hoặc ghi nhận hoàn trả theo đúng trạng thái tiền.
8. Nếu vẫn chưa rõ, đưa vào danh sách tra soát có người phụ trách, thời hạn, số tiền và bằng chứng.

Đảo giao dịch quá sớm có thể khiến ngân hàng hoàn lại tiền cho khách hàng trong khi đối tác sau đó xác nhận giao dịch đã thành công. Giữ tiền vô thời hạn cũng không phù hợp; cần thời hạn xử lý, cảnh báo quá hạn và cấp giải quyết ngoại lệ.

### 11.3. Đối soát cuối ngày

Đối soát cần so sánh tối thiểu:

- Hồ sơ phong tỏa/giữ tiền và căn cứ đang hiệu lực.
- Số dư ghi sổ, số dư khả dụng, tổng số tiền bị phong tỏa và tổng khoản giữ chỗ.
- Sổ phụ tài khoản và bút toán sổ cái/tài khoản trung gian.
- Danh sách lệnh thanh toán, mã yêu cầu, mã tham chiếu đối tác và trạng thái cuối cùng.
- Các khoản giữ đã chuyển thành ghi Nợ, đã giải phóng, hết hạn hoặc còn treo.

Các sai lệch cần phát hiện gồm giữ tiền nhưng không có lệnh, lệnh có nhưng thiếu khoản giữ, cùng một lệnh tạo nhiều khoản giữ, giao dịch đã ghi Nợ nhưng khoản giữ chưa giải phóng, khoản phong tỏa hết hiệu lực nhưng chưa cập nhật số dư khả dụng, hoặc tổng hạn chế lớn hơn số tiền có thể bị ràng buộc.

Mỗi chênh lệch cần có mã tài khoản, mã lệnh/căn cứ, số tiền, thời điểm, tuổi khoản treo, người xử lý và kết luận. Bút toán điều chỉnh phải có căn cứ và tham chiếu tới giao dịch gốc; không dùng một bút toán tổng để che chênh lệch không rõ nguyên nhân.

## 12. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý | Dấu vết cần lưu |
|---|---|---|
| Số dư thấp hơn số tiền cần phong tỏa | Áp dụng quy tắc của căn cứ; theo dõi phần thiếu hoặc số tiền thực tế bị hạn chế | Số tiền yêu cầu, số tiền thực tế, phần thiếu và thời điểm rà soát |
| Có nhiều yêu cầu phong tỏa cùng tài khoản | Xác định phạm vi trùng lặp và cách cộng dồn; không trừ hai lần cùng tài sản | Mã từng căn cứ, quan hệ giữa các khoản và phép tính số dư khả dụng |
| Khách hàng yêu cầu giải tỏa nhưng căn cứ vẫn hiệu lực | Từ chối hoặc chuyển cấp; không giải tỏa theo yêu cầu đơn phương | Yêu cầu, căn cứ còn hiệu lực và lý do |
| Văn bản phong tỏa không rõ tài khoản hoặc số tiền | Xin xác minh/hướng dẫn từ đơn vị có thẩm quyền; giữ trạng thái theo quy trình | Văn bản, điểm chưa rõ, người liên hệ và phản hồi |
| Có tiền đến trong thời gian phong tỏa | Xử lý theo quy tắc ghi Có của căn cứ; không tự cho khả dụng | Thông điệp đến, quyết định ghi Có/từ chối/chờ và bút toán |
| Phí hoặc lãi đến hạn khi tài khoản bị hạn chế | Kiểm tra ngoại lệ được phép và điều kiện sản phẩm | Loại phí/lãi, căn cứ, người duyệt và kết quả |
| Lệnh chuyển bị hủy sau khi đã giữ tiền | Giải phóng khoản giữ nếu xác nhận hủy hợp lệ | Mã lệnh, mã giữ, thời điểm hủy và thời điểm giải phóng |
| Lệnh gửi đối tác nhưng chưa rõ kết quả | Tra cứu mã gốc; chưa giải phóng hoặc ghi Nợ lần nữa | Mã yêu cầu, mã đối tác, trạng thái tài chính và tuổi khoản treo |
| Một giao dịch thành công một phần | Ghi Nợ phần đã hoàn tất, giải phóng phần còn lại theo xác nhận | Số tiền yêu cầu, số tiền hoàn tất và phần giải phóng |
| Tài khoản bị phong tỏa toàn bộ nhưng có hoàn tiền | Xác định hoàn tiền có được ghi Có hay phải đưa vào tài khoản chờ theo căn cứ | Mã giao dịch gốc, số tiền hoàn, căn cứ và tài khoản nhận |
| Căn cứ hết hạn nhưng chưa có chỉ dẫn tiếp theo | Thực hiện theo điều khoản hiệu lực và quy trình rà soát; không để trạng thái treo không chủ sở hữu | Ngày hết hạn, thông báo, người duyệt và kết quả |
| Khách hàng khiếu nại số dư khả dụng không đúng | Đối chiếu từng khoản hạn chế và thời điểm cập nhật; điều chỉnh nếu có sai lệch | Số dư trước/sau, từng khoản phong tỏa/giữ và kết luận |

## 13. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Phong tỏa một phần nhưng vẫn cho chuyển tiền

Tài khoản Công ty A có số dư ghi sổ 200 triệu đồng. Ngân hàng nhận căn cứ hợp lệ phong tỏa 50 triệu đồng, chỉ hạn chế ghi Nợ. Không có khoản giữ chỗ khác.

Số dư khả dụng còn 150 triệu đồng. Công ty gửi lệnh chuyển 100 triệu đồng và lệnh đáp ứng đủ thẩm quyền, hạn mức, screening và các điều kiện khác. Ngân hàng có thể xử lý từ phần khả dụng. Sau ghi Nợ, số dư ghi sổ còn 100 triệu đồng, 50 triệu vẫn bị phong tỏa và số dư khả dụng còn 50 triệu đồng.

### Ví dụ 2: Phong tỏa toàn bộ ghi Nợ nhưng nhận tiền đến

Tài khoản B bị phong tỏa toàn bộ ghi Nợ theo căn cứ, nhưng vẫn cho phép ghi Có. Một khoản 15 triệu đồng được chuyển đến và đáp ứng điều kiện ghi Có. Ngân hàng ghi Có tài khoản khách hàng; số dư ghi sổ tăng 15 triệu đồng nhưng số dư khả dụng vẫn bằng 0 theo phạm vi hạn chế. Nếu căn cứ yêu cầu cả ghi Có, ngân hàng phải xử lý tiền đến theo chỉ dẫn khác và không tự ghi Có khả dụng.

### Ví dụ 3: Giữ tiền cho lệnh chuyển và giải phóng khi thất bại

Tài khoản có 40 triệu đồng khả dụng. Khách hàng tạo lệnh 12 triệu đồng. Ngân hàng giữ 12 triệu, số dư khả dụng còn 28 triệu trong khi số dư ghi sổ vẫn là 40 triệu. Đối tác xác nhận lệnh thất bại. Ngân hàng giải phóng khoản giữ; số dư ghi sổ vẫn 40 triệu và số dư khả dụng trở lại 40 triệu. Không ghi bút toán hoàn tiền vì chưa từng ghi Nợ khoản 12 triệu.

### Ví dụ 4: Một lần gửi lại và hai lệnh độc lập

Khách hàng gửi lệnh `HOLD-1001` trị giá 8 triệu đồng. Ngân hàng đã giữ 8 triệu nhưng phản hồi bị mất. Khi nhận lại cùng mã `HOLD-1001`, ngân hàng trả trạng thái lệnh gốc và không tạo khoản giữ thứ hai.

Nếu khách hàng lập hai lệnh `HOLD-2001` và `HOLD-2002`, mỗi lệnh 8 triệu đồng, đó là hai giao dịch độc lập. Với 12 triệu đồng khả dụng, chỉ một lệnh có thể được giữ đủ 8 triệu; lệnh còn lại không đủ số dư và phải được xử lý theo chính sách. Không được tự gộp hai lệnh hoặc coi lệnh thứ hai là retry.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng áp dụng đúng phạm vi, số tiền, thẩm quyền và trạng thái tài chính của phong tỏa/giữ tiền. Số tiền, thời hạn, ngoại lệ và SLA cụ thể phải theo căn cứ pháp lý, hợp đồng và chính sách sản phẩm.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FRZ-01 | Tạo phong tỏa toàn bộ ghi Nợ trên tài khoản đang có số dư | Ghi nhận đúng căn cứ/phạm vi; số dư ghi sổ giữ nguyên, số dư khả dụng phản ánh hạn chế |
| FRZ-02 | Phong tỏa toàn bộ cả ghi Nợ và ghi Có | Từ chối/chuyển xử lý cả hai chiều theo căn cứ; không tự ghi Có khả dụng |
| FRZ-03 | Phong tỏa toàn bộ nhưng căn cứ cho phép nhận tiền đến | Ghi Có nếu hợp lệ; số dư khả dụng vẫn bị hạn chế theo phạm vi |
| FRZ-04 | Phong tỏa một phần 30 triệu trên số dư 100 triệu | Số dư ghi sổ 100 triệu, số dư khả dụng 70 triệu nếu không có hạn chế khác |
| FRZ-05 | Số dư thấp hơn số tiền yêu cầu phong tỏa | Chỉ hạn chế số tiền thực tế theo căn cứ; theo dõi phần thiếu nếu cần; không tạo số dư giả |
| FRZ-06 | Có hai căn cứ phong tỏa độc lập và không trùng tài sản | Cộng dồn đúng số tiền bị hạn chế và tính số dư khả dụng chính xác |
| FRZ-07 | Hai căn cứ cùng tham chiếu một khoản tiền | Không tính trùng một khoản; lưu quan hệ và cách xác định phạm vi |
| FRZ-08 | Yêu cầu phong tỏa thiếu tài khoản hoặc số tiền | Chuyển xác minh; không tự suy đoán đối tượng/phạm vi |
| FRZ-09 | Nhân viên tiếp nhận yêu cầu nhưng không có quyền phê duyệt | Không áp dụng chính thức trước khi đủ phê duyệt, trừ quy trình khẩn cấp được quy định và lưu vết |
| FRZ-10 | Khách hàng yêu cầu giải tỏa khi căn cứ còn hiệu lực | Không giải tỏa nếu không có căn cứ; lưu lý do và người xử lý |
| FRZ-11 | Có văn bản giải tỏa một phần 10 triệu trên khoản phong tỏa 30 triệu | Số tiền còn phong tỏa 20 triệu; số dư khả dụng tăng đúng 10 triệu |
| FRZ-12 | Căn cứ hết hạn hoặc được thay thế | Rà soát và cập nhật đúng hiệu lực; lưu phiên bản cũ/mới |
| HLD-01 | Tạo giữ chỗ 6 triệu cho lệnh trên số dư 20 triệu | Số dư ghi sổ 20 triệu; số dư khả dụng 14 triệu |
| HLD-02 | Lệnh giữ chỗ thành công và ghi Nợ | Số dư ghi sổ giảm 6 triệu; khoản giữ được giải phóng; không trừ khả dụng hai lần |
| HLD-03 | Lệnh giữ chỗ thất bại/hủy hợp lệ trước ghi Nợ | Giải phóng khoản giữ; không tạo bút toán hoàn tiền giả |
| HLD-04 | Lệnh thành công một phần | Ghi Nợ phần thành công; giải phóng phần còn lại theo xác nhận |
| HLD-05 | Khoản giữ chỗ quá thời hạn quy định | Cảnh báo và chuyển xử lý theo SLA; không để treo không chủ sở hữu |
| HLD-06 | Cùng một mã lệnh được gửi lại | Chỉ có một khoản giữ và tối đa một lần ghi Nợ cho lệnh gốc |
| HLD-07 | Hai mã lệnh riêng cùng số tiền/người thụ hưởng | Xử lý độc lập; mỗi lệnh có khoản giữ riêng nếu đủ số dư; không gộp nhầm |
| HLD-08 | Cùng mã yêu cầu nhưng thay số tiền hoặc người thụ hưởng | Từ chối xung đột; không tạo thêm khoản giữ |
| BAL-01 | Số dư 80 triệu, phong tỏa 15 triệu, giữ chỗ 10 triệu | Số dư khả dụng 55 triệu nếu không có hạn chế khác |
| BAL-02 | Khoản giữ chuyển thành ghi Nợ khi còn phong tỏa khác | Tính lại số dư ghi sổ/khả dụng đúng; giữ nguyên hạn chế độc lập |
| BAL-03 | Có giao dịch ghi Có trong thời gian chỉ hạn chế ghi Nợ | Ghi Có theo căn cứ; số tiền khả dụng được tính theo phạm vi phong tỏa |
| BAL-04 | Có giao dịch ghi Có trong thời gian cấm cả ghi Có | Xử lý theo chỉ dẫn; không ghi Có sai phạm vi hoặc tự hoàn trả trái căn cứ |
| PAY-01 | Hai lệnh đồng thời cùng sử dụng số dư chỉ đủ cho một lệnh | Chỉ giữ/ghi Nợ trong giới hạn số dư khả dụng; lệnh còn lại bị từ chối/chờ theo chính sách |
| PAY-02 | Giao dịch đã gửi đối tác nhưng chưa rõ kết quả | Giữ mã gốc và trạng thái tiền; không tự giải phóng hoặc ghi Nợ lần nữa |
| REC-01 | Đối soát cuối ngày các khoản phong tỏa/giữ chỗ | Tổng hạn chế khớp hồ sơ căn cứ, sổ phụ và trạng thái giao dịch |
| REC-02 | Phát hiện giữ chỗ không có lệnh hoặc lệnh không có giữ chỗ | Đưa vào danh sách ngoại lệ có người xử lý và thời hạn |
| REC-03 | Phát hiện khoản đã ghi Nợ nhưng giữ chỗ chưa giải phóng | Sửa trạng thái giữ chỗ theo giao dịch gốc; khôi phục số dư khả dụng đúng |
| PERF-01 | Tải đồng thời tăng theo mức đã thống nhất | Đạt SLA p95/p99; không giữ trùng, ghi Nợ trùng hoặc vượt số dư |

Khi nghiệm thu, phải đối chiếu căn cứ phong tỏa, trạng thái tài khoản, tổng số tiền bị hạn chế, số dư ghi sổ/khả dụng, khoản giữ chỗ, bút toán, mã giao dịch và kết quả đối tác. Một biện pháp chỉ được xem là hoàn tất khi phạm vi trên hồ sơ, trạng thái tài khoản và số dư phản ánh đúng căn cứ; một khoản giữ chỉ được xem là kết thúc khi giao dịch đã có kết quả hoặc được giải phóng hợp lệ.

## 15. Những điểm cần nhớ

- Phong tỏa toàn bộ, phong tỏa một phần và giữ tiền theo giao dịch là ba phạm vi khác nhau.
- Phải xác định rõ hạn chế ghi Nợ, ghi Có hay cả hai; không suy diễn từ nhãn “phong tỏa”.
- Phong tỏa/giữ chỗ thường làm giảm số dư khả dụng, không tự động làm giảm số dư ghi sổ hoặc tạo bút toán tài chính.
- Mỗi khoản hạn chế cần căn cứ, số tiền, tài khoản, phạm vi, thời hạn, thẩm quyền và điều kiện giải tỏa.
- Nhiều căn cứ độc lập phải được quản lý riêng; không bỏ sót nhưng cũng không tính trùng cùng một khoản tiền.
- Khi khoản giữ được chuyển thành ghi Nợ, phải giải phóng phần giữ tương ứng để không giảm số dư khả dụng hai lần.
- Gửi lại cùng mã là một lệnh; hai mã riêng đã được xác nhận là hai lệnh độc lập. Không tạo khoản giữ hoặc ghi Nợ lặp cho retry.
- Khi tải cao hoặc kết quả chưa rõ, phải giữ trạng thái trung thực, tra cứu mã gốc và đối soát với sổ phụ, sổ cái và đối tác trước khi giải phóng hoặc hoàn tất.
