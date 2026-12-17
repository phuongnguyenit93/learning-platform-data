# Khoản thu không thuộc học phí và phạm vi hạch toán

> **Trọng tâm bài học:** Phân loại từng khoản ngoài học phí theo dịch vụ, đối tượng giáo dục, bên hưởng và nghĩa vụ hoàn trả, thay vì theo tên hiển thị trên cổng thanh toán. **Nguyên tắc cốt lõi:** Tách nghĩa vụ người học, tiền thực nhận và kết quả hạch toán; mọi quyết định phải truy được về đúng cơ sở, pháp nhân và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt dịch vụ của cơ sở, tiền nhận trước, thu hộ và bảo đảm phải hoàn trong cùng một giao dịch thanh toán.
- Xác định đối tượng làm phát sinh khoản thu: yêu cầu dịch vụ, lần đăng ký học hoặc lần thi, không thay thế bằng mã học phần chung.
- Kiểm chứng phạm vi bao gồm trong học phí và lựa chọn phiên bản biểu phí theo cơ sở, chương trình áp dụng cho khóa và mốc chính sách quy định.
- Tính được nghĩa vụ sau hủy, số dư phải hoàn, khoản phải trả đối tác và tiền còn giữ lại của một chuỗi nghiệp vụ.
- Thiết kế điều kiện nghiệm thu cho cấp dịch vụ một phần, hoàn đồng thời và gửi lặp sự kiện thanh toán hoặc chuyển sổ.

## 1. Bài toán nghiệp vụ

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, người học có thể nộp tiền làm thẻ, cấp bản sao kết quả học tập, dự thi một dịch vụ khảo thí, sử dụng ký túc xá hoặc đặt cọc thiết bị. Cổng thanh toán có thể thu tất cả trong một giao dịch, nhưng các dòng tiền này không nhất thiết cùng là học phí, cùng thuộc một đơn vị hay cùng được ghi nhận là doanh thu.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào ba quyết định:

1. Khoản thu phát sinh từ dịch vụ hoặc nghĩa vụ giáo dục nào, có thực sự nằm ngoài học phí không?
2. Ai có quyền thu, ai cung cấp dịch vụ, ai sở hữu khoản phải thu và ai chịu trách nhiệm hoàn trả?
3. Sau khi thu tiền, phần nào là tiền nhận trước, doanh thu dịch vụ, tiền thu hộ hoặc khoản bảo đảm phải hoàn?

Các tình huống và con số dưới đây là **dữ liệu học tập giả định**, không phải mức thu hay hướng dẫn hạch toán bắt buộc. Tên gọi “phí” được dùng theo nghĩa vận hành; không tự suy ra đó là phí, lệ phí theo một chế độ pháp lý cụ thể. Khi triển khai, cơ sở phải xác nhận phân loại pháp lý, thuế, chứng từ và chính sách kế toán áp dụng. Bài học mô tả yêu cầu nghiệp vụ cần chuyển cho bộ phận tài chính, không ấn định số hiệu tài khoản.

## 2. Không phân loại chỉ bằng tên khoản thu

### 2.1. Truy từ khoản thu về đối tượng cung cấp

Một tên như “phí thực hành” chưa đủ để kết luận nằm ngoài học phí. Nếu chi phí thực hành đã thuộc nghĩa vụ đào tạo mà học phí bao phủ, việc đổi tên không tạo ra một khoản thu độc lập. Ngược lại, một dịch vụ sử dụng thêm ngoài phạm vi được bao gồm có thể có biểu giá riêng nếu chính sách của đúng cơ sở cho phép.

Với mỗi khoản thu, cần trả lời:

- Người học nhận được kết quả gì: một dịch vụ, một quyền sử dụng, một lần dự thi hay chỉ bảo đảm cho tài sản?
- Kết quả đó đã được bao gồm trong học phí, gói đào tạo hoặc khoản thu khác chưa?
- Sự kiện nào làm phát sinh nghĩa vụ: yêu cầu được chấp nhận, đăng ký sử dụng, cung cấp xong dịch vụ hay quyết định khác?
- Khoản tiền thuộc cơ sở đào tạo hay phải chuyển cho bên khác?
- Có được hoàn không, theo điều kiện nào và ai phê duyệt?

**Ranh giới bao gồm/không bao gồm phải được lưu trong chính sách**, không để nhân viên tự diễn giải tại quầy. Nếu cùng một hoạt động đã được bao gồm trong học phí, hệ thống phải ngăn tạo thêm nghĩa vụ trùng, hoặc chuyển sang quy trình xem xét ngoại lệ có căn cứ.

### 2.2. Nhóm khoản thu thường gặp

| Nhóm | Đối tượng nghiệp vụ có thể làm căn cứ | Điều cần phân biệt |
|---|---|---|
| Dịch vụ hồ sơ | Yêu cầu cấp bản sao, xác nhận, bản dịch | Số yêu cầu khác số bản; kết quả được cấp khác yêu cầu bị từ chối |
| Thẻ và giấy tờ | Yêu cầu cấp lại thẻ do mất hoặc hỏng | Không mặc định thu cả lần cấp đầu nếu đã được bao gồm |
| Khảo thí ngoài phạm vi học phí | Đăng ký dịch vụ thi được chính sách cho phép thu riêng | Thu theo lần thi, không mặc định theo học phần hay lớp học phần |
| Chỗ ở, tiện ích | Hợp đồng hoặc kỳ sử dụng ký túc xá | Tiền ở, điện nước, tiền đặt cọc là các nghĩa vụ khác nhau |
| Sử dụng thêm tài nguyên | Lượt sử dụng thiết bị hoặc vật tư ngoài phần được bao gồm | Không đánh đồng với hoạt động thực hành bắt buộc đã nằm trong học phí |
| Thu hộ bên ngoài | Đăng ký bảo hiểm, chuyển phát, dịch vụ khảo thí bên ngoài | Người nhận cuối có thể là bên thứ ba; tổng tiền thu không phải doanh thu trường |
| Khoản bảo đảm hoàn trả | Biên bản giao tài sản, hợp đồng lưu trú | Có nghĩa vụ hoàn; không biến thành doanh thu chỉ vì đã thu tiền |
| Bồi hoàn, chế tài | Biên bản mất tài sản hoặc quyết định hợp lệ | Không tự động phát sinh từ phản ánh; cần căn cứ, quyền phê duyệt và khả năng khiếu nại |

Danh sách này là khung phân tích, không phải danh mục cơ sở nào cũng được phép thu. Đặc biệt, không dùng nhãn “tự nguyện” để che một điều kiện thực tế bắt buộc cho đăng ký học, thi hoặc tốt nghiệp.

## 3. Gắn khoản thu với đúng cấp đối tượng giáo dục

Các đối tượng dưới đây phải có định danh riêng:

| Đối tượng | Ý nghĩa | Ví dụ về liên kết khoản thu |
|---|---|---|
| Học phần | Đơn vị nội dung trong chương trình đào tạo | Dùng kiểm tra hoạt động đã được học phí bao phủ hay chưa |
| Lớp học phần | Một lần tổ chức giảng dạy học phần | Xác định nơi phát sinh dịch vụ, không mặc định là đơn vị tính tiền |
| Kỳ học | Khoảng thời gian tổ chức đào tạo | Là chiều báo cáo hoặc điều kiện chính sách, không thay cho ngày cung cấp dịch vụ |
| Lần đăng ký học | Một lần người học đăng ký vào lớp học phần | Học lại tạo lần đăng ký khác; không tái sử dụng nghĩa vụ cũ một cách ngầm định |
| Lần thi | Một lần đánh giá cụ thể của người học | Dùng khi chính sách thu theo lần thi; thi lại không nhất thiết là đăng ký học lại |
| Yêu cầu dịch vụ | Một yêu cầu cấp giấy tờ, thẻ hoặc tiện ích | Có số lượng, kết quả cung cấp và trạng thái hủy riêng |

Ví dụ: người học đăng ký học lại học phần X trong kỳ 2 và có một lần thi bổ sung được chính sách cho phép thu riêng. Khoản học phí của **lần đăng ký học lại** và khoản thu của **lần thi bổ sung** không được tạo từ cùng một quy tắc chỉ vì cùng liên quan học phần X. Trước khi thu khoản thi, vẫn phải kiểm tra lần thi đó có được bao gồm trong học phí của lần đăng ký hay không.

Một yêu cầu cấp bảng kết quả học tập có thể bao phủ nhiều kỳ và nhiều học phần. Không cần chia nó thành từng khoản thu theo học phần nếu đơn vị tính thực sự là “bản được cấp”. Ngược lại, không gom hai lần thi độc lập thành một khoản thu khó truy ngược chỉ vì chúng cùng kỳ.

## 4. Biểu phí là chính sách có phạm vi và phiên bản

### 4.1. Phạm vi áp dụng tối thiểu

Một dòng biểu phí ngoài học phí cần xác định:

- Mã khoản thu và mô tả dịch vụ; điều đã bao gồm và điều bị loại trừ.
- Pháp nhân có quyền thu, cơ sở áp dụng và đơn vị cung cấp.
- Nhóm người học, chương trình hoặc loại yêu cầu áp dụng nếu có.
- Đơn vị tính: bản, yêu cầu, lần thi, tháng sử dụng, lượt hay tài sản.
- Đơn giá, tiền tệ, cách làm tròn và cách xử lý thuế nếu áp dụng.
- Sự kiện xác định giá, sự kiện phát sinh nghĩa vụ và hạn thanh toán.
- Điều kiện miễn, giảm, hủy, hoàn và phương thức xử lý khoản bảo đảm.
- Ngày hiệu lực, ngày hết hiệu lực, phiên bản và căn cứ phê duyệt.
- Quy tắc phân loại tài chính: dịch vụ của cơ sở, thu hộ, tiền nhận trước hoặc bảo đảm hoàn trả.
- Quy tắc chuyển dữ liệu cho kế toán, với phiên bản ánh xạ riêng nếu cần.

**Cơ sở** là chiều vận hành; **pháp nhân** là chủ thể chịu trách nhiệm tài chính. Hai cơ sở cùng tên hệ thống không chứng minh cùng pháp nhân. Cũng không được suy doanh thu thuộc cơ sở thu tiền nếu dịch vụ thuộc cơ sở khác.

### 4.2. Chọn ngày nào để lấy giá?

Chính sách phải quy định rõ mốc lựa chọn phiên bản. Ví dụ giả định:

> Với cấp lại thẻ, dùng giá có hiệu lực tại ngày yêu cầu được chấp nhận. Yêu cầu đã được chấp nhận giữ nguyên giá khi thanh toán sau ngày thay đổi biểu phí.

Giả sử cơ sở CS-HN áp dụng bản v2 giá 80.000 đồng và chuyển sang v3 giá 90.000 đồng từ ngày 01/10 trong lịch giả định của bài tập. Yêu cầu được chấp nhận ngày 29/09, thanh toán ngày 03/10 vẫn là 80.000 đồng theo quy tắc trên. Nếu cơ sở CS-DN có chính sách khác, không được mượn v3 của CS-HN chỉ vì ngày thanh toán giống nhau.

Đây là **một lựa chọn chính sách trong ví dụ**, không phải quy tắc phổ quát. Hệ thống không tự thay ngày chấp nhận bằng ngày thu tiền.

### 4.3. Giữ dấu vết giá và cách hạch toán

Nghĩa vụ đã phát sinh cần giữ bản chụp các giá trị đã quyết định: phạm vi, phiên bản, đơn giá, số lượng, căn cứ miễn giảm và tổng tiền. Một báo cáo lịch sử không được đổi số tiền khi quản trị viên cập nhật biểu phí hiện hành.

Phiên bản biểu phí và phiên bản ánh xạ kế toán có thể khác nhau. Thay trung tâm doanh thu không có nghĩa được đổi giá đã báo cho người học. Khi phải điều chỉnh một nghĩa vụ đã ghi nhận, tạo nghiệp vụ điều chỉnh liên kết bản gốc, không xóa dấu vết cũ hoặc sửa lùi âm thầm.

## 5. Phạm vi hạch toán: tách quyền thu, cung cấp và hưởng

### 5.1. Các vai trò không nên nhập làm một

| Vai trò | Câu hỏi cần xác định |
|---|---|
| Chủ thể có quyền thu | Pháp nhân nào ban hành hoặc được giao thực hiện khoản thu? |
| Chủ sở hữu khoản phải thu | Đơn vị nào theo dõi nghĩa vụ và giải quyết tranh chấp? |
| Đơn vị cung cấp | Ai thực sự cấp hồ sơ, tổ chức thi hoặc giao chỗ ở? |
| Điểm tiếp nhận tiền | Quầy, cổng thanh toán hoặc tài khoản nào nhận tiền? |
| Bên hưởng cuối | Khoản tiền thuộc cơ sở đào tạo hay phải chuyển cho đối tác? |
| Bên chịu trách nhiệm hoàn | Ai duyệt hoàn, ai chuyển tiền và ai xử lý khi đối tác đã nhận tiền? |

Một cơ sở có thể thu hộ cơ sở khác trong cùng pháp nhân. Đó có thể là phân bổ nội bộ theo quy định tài chính của pháp nhân, không tự tạo một doanh thu mới tại nơi thu. Nếu hai bên thuộc hai pháp nhân khác nhau, cần cơ chế thu hộ hoặc thanh toán giữa các bên được phê duyệt; không tự cấn trừ bằng cách đổi mã cơ sở.

### 5.2. Tách ba lớp sổ

1. **Sổ nghĩa vụ người học:** người nào phải nộp bao nhiêu, cho dịch vụ nào; đã nộp, được miễn, hủy hay còn thiếu.
2. **Sổ giao dịch và phân bổ tiền:** tiền đến qua đâu, thuộc ai, được phân bổ vào nghĩa vụ nào, còn dư hay cần hoàn.
3. **Sổ kế toán và nghĩa vụ với bên khác:** tiền nhận trước, doanh thu đã đủ điều kiện, thu hộ phải trả, khoản bảo đảm và đối soát liên quan.

Số dư ở ba lớp cần đối chiếu được nhưng không phải cùng một chỉ tiêu. “Đã thanh toán đủ” trên cổng sinh viên không có nghĩa “đã ghi doanh thu đủ” trong sổ kế toán. Chuyển tiền cho đối tác không có nghĩa nghĩa vụ sinh viên chưa thanh toán.

### 5.3. Ma trận phân loại nghiệp vụ

| Bản chất khoản tiền | Khi mới nhận tiền | Căn cứ để chuyển trạng thái tài chính | Không được suy diễn |
|---|---|---|---|
| Dịch vụ của cơ sở chưa cung cấp | Theo dõi tiền nhận trước theo chính sách áp dụng | Bằng chứng hoàn thành hoặc mốc ghi nhận được tài chính phê duyệt | Nhận tiền là tự động có doanh thu |
| Dịch vụ đã cung cấp đủ điều kiện | Chuyển theo ánh xạ doanh thu dịch vụ được duyệt | Bàn giao, phát hành hoặc xác nhận cung cấp | Ngày tạo yêu cầu luôn là ngày ghi nhận |
| Thu hộ đối tác | Theo dõi khoản phải trả cho bên hưởng | Đối soát, chuyển tiền và xác nhận theo thỏa thuận | Toàn bộ số thu hộ là doanh thu trường |
| Khoản bảo đảm hoàn trả | Theo dõi nghĩa vụ bảo đảm phải hoàn | Hoàn trả hoặc xử lý theo căn cứ được duyệt | Hết kỳ học là được tự động giữ toàn bộ |
| Tiền chưa xác định được nghĩa vụ | Theo dõi khoản chưa phân bổ | Xác minh người nộp, nghĩa vụ và quyền phân bổ | Gán vào khoản thu bất kỳ để làm đẹp số dư |

Nếu cơ sở hưởng hoa hồng từ dịch vụ thu hộ, hoa hồng là một cấu phần riêng có căn cứ thỏa thuận. Không lấy chênh lệch tiền chuyển đối tác làm hoa hồng mặc định. Phí cổng thanh toán cũng không được trừ khỏi nghĩa vụ đã thanh toán của sinh viên khi người học đã nộp đủ số phải nộp; ai chịu phí phải theo hợp đồng và chính sách được công bố.

Ma trận trên định hướng yêu cầu nghiệp vụ, không thay thế chính sách kế toán, thuế hoặc quy tắc lập hóa đơn/chứng từ của từng cơ sở.

## 6. Vòng đời: nghĩa vụ, tiền và dịch vụ chạy song song

Không nên dùng một trạng thái “đã thu” để điều khiển toàn bộ quy trình.

### 6.1. Ba chuỗi trạng thái

- **Nghĩa vụ:** dự kiến → được duyệt/phát sinh → còn phải nộp hoặc đã đủ → điều chỉnh/hủy nếu có căn cứ.
- **Dịch vụ:** yêu cầu → chấp nhận → đang thực hiện → hoàn thành; hoặc từ chối/hủy.
- **Tiền:** nhận thông báo → xác nhận đã nhận → phân bổ → hoàn hoặc chuyển đối tác khi có quyết định.

Khoản bảo đảm có chuỗi riêng: đã nhận → đang giữ → được giải tỏa toàn bộ/một phần → đã hoàn hoặc đã xử lý theo quyết định. Nó không đi qua nhánh “hoàn thành dịch vụ” chỉ vì sinh viên đã nộp tiền.

```mermaid
flowchart TD
    A["Yêu cầu và đối tượng gốc"] --> B["Kiểm tra cơ sở, pháp nhân, chính sách và phần đã bao gồm"]
    B -->|Không có căn cứ thu riêng| C["Không tạo nghĩa vụ; lưu lý do"]
    B -->|Có căn cứ| D["Tạo nghĩa vụ và chụp phiên bản giá"]
    D --> E["Xác nhận tiền đến và phân bổ một lần"]
    E --> F{"Bản chất khoản tiền"}
    F -->|Dịch vụ cơ sở| G["Tiền nhận trước; chờ bằng chứng cung cấp"]
    G --> H["Chuyển phần đủ điều kiện theo chính sách tài chính"]
    G -->|Hủy phần chưa làm| I["Đảo phân bổ phần hủy và xác định số dư hoàn"]
    F -->|Thu hộ| J["Phải trả đối tác; đối soát và chuyển tiền"]
    F -->|Bảo đảm| K["Giữ nghĩa vụ hoàn; chờ quyết định giải tỏa"]
    K --> I
    I --> L["Giữ chỗ số dư và xác nhận thực chi hoàn"]
    H --> M["Đối chiếu nghĩa vụ, tiền và kết quả chuyển sổ"]
    J --> M
    L --> M
```

Sơ đồ là các nhánh xử lý theo bản chất từng dòng, không phải ba cách ghi cùng một số tiền. Với bảo đảm có bồi hoàn, phải tạo nghĩa vụ bồi hoàn riêng trước khi dùng phần được duyệt để thanh toán; chỉ phần còn lại đi vào nhánh hoàn.

### 6.2. Các sự kiện cần giữ bằng chứng

| Sự kiện | Dữ liệu cần giữ | Tác động cần kiểm soát |
|---|---|---|
| Chấp nhận yêu cầu | Mã yêu cầu, phạm vi, thời điểm, phiên bản giá | Tạo đúng nghĩa vụ khi đạt điều kiện, không tạo hai lần |
| Xác nhận tiền đến | Mã giao dịch ngoài, số tiền gộp, phí, tiền tệ | Chỉ ghi nhận một lần dù nhận thông báo lặp |
| Phân bổ thanh toán | Giao dịch, nghĩa vụ, số tiền phân bổ | Không vượt số tiền khả dụng hoặc phần nghĩa vụ còn được thanh toán |
| Xác nhận cung cấp | Số bản đã cấp, lần thi, biên bản hoặc kết quả bàn giao | Chuyển đúng phần đủ điều kiện, không toàn bộ yêu cầu chưa xong |
| Phê duyệt hủy/miễn/giảm | Căn cứ, người duyệt, số tiền, nghĩa vụ gốc | Giảm nghĩa vụ; nếu đã thu thì tạo số dư phải xử lý |
| Phê duyệt hoàn | Số dư được hoàn, người nhận hợp lệ, lý do | Không hoàn vượt quyền; chưa báo “đã hoàn” trước xác nhận chi |
| Chuyển tiền thu hộ | Đối tác, đợt đối soát, giao dịch chuyển | Giảm khoản phải trả đối tác đúng phạm vi |
| Xử lý bảo đảm | Biên bản, quyết định, số tiền giữ lại/hoàn | Không chuyển thành khoản bồi hoàn thiếu căn cứ |

Đổi trạng thái yêu cầu dịch vụ không tự xóa tiền đã nhận. Hủy một khoản chưa thanh toán và hoàn một khoản đã thanh toán là hai nghiệp vụ khác nhau.

### 6.3. Miễn, giảm, hủy và hoàn không đồng nghĩa

- **Miễn/giảm:** điều chỉnh số tiền người học phải chịu theo chính sách hoặc quyết định.
- **Hủy:** loại bỏ nghĩa vụ khi căn cứ thu không còn, toàn phần hoặc một phần.
- **Hoàn:** chi lại tiền đang thuộc số dư được hoàn; có thể phát sinh sau hủy, sau thu thừa hoặc khi giải tỏa bảo đảm.
- **Cấn trừ/chuyển phân bổ:** dùng số dư được phép cho nghĩa vụ khác; không phải trả tiền ra và cần đúng quyền, đúng phạm vi pháp nhân.

Ví dụ: đã thu 80.000 đồng cho hai bản xác nhận, sau đó hủy một bản trị giá 40.000 đồng. Nghĩa vụ sau hủy còn 40.000 đồng; phần 40.000 đồng đã nộp vượt nghĩa vụ trở thành số dư cần hoàn hoặc xử lý theo quyết định. Khi thực chi hoàn 40.000 đồng, không giảm nghĩa vụ thêm lần nữa.

## 7. Sản phẩm mẫu: đối chiếu khoản thu tại một cơ sở

### 7.1. Dữ kiện

Cơ sở **CS-HN** thuộc pháp nhân **TR-A** áp dụng biểu phí giả định **PCF-HN, phiên bản v2** cho các sự kiện trong tình huống. Sinh viên **SV-035** có sáu dòng nghĩa vụ sau. Đơn vị tiền là đồng; các con số được dùng nguyên như bảng, không tính thêm thuế, phí giao dịch hay khoản ngoài đề.

| Mã nghĩa vụ | Nội dung | Căn cứ tính | Phải nộp | Bản chất |
|---|---|---|---:|---|
| NV-01 | Cấp lại thẻ do mất | Một yêu cầu đã chấp nhận × 80.000 | 80.000 | Dịch vụ của TR-A |
| NV-02 | Cấp hai bản xác nhận kết quả | Hai bản × 40.000 | 80.000 | Dịch vụ của TR-A |
| NV-03 | Dịch vụ thi bổ sung được phép thu riêng | Lần thi LT-07 × 150.000 | 150.000 | Dịch vụ của TR-A |
| NV-04 | Bảo đảm mượn thiết bị | Một biên bản giao thiết bị | 300.000 | Phải hoàn khi giải tỏa |
| NV-05 | Thu hộ bảo hiểm | Một đăng ký đã chấp nhận | 240.000 | Phải trả đối tác BH-A |
| NV-06 | Thu hộ chuyển phát | Một yêu cầu chuyển phát | 30.000 | Phải trả đối tác VC-A |
| **Tổng** | | | **880.000** | |

Giả định bổ sung để tự giải:

- PCF-HN v2 xác nhận dịch vụ LT-07 nằm ngoài phần học phí đã thu của lần đăng ký học liên quan. Đây không phải kết luận áp dụng cho mọi lần thi bổ sung.
- Hồ sơ học vụ liên quan dùng chương trình **CT-K24 v3** của khóa **K24**, học phần **HP-X**, lớp học phần **LHP-X-02**, kỳ **HK2**, lần đăng ký **DKH-035-02** và lần thi **LT-07** riêng biệt. Căn cứ bao gồm/không bao gồm được đối chiếu bằng CT-K24 v3 cùng PCF-HN v2 của CS-HN, không lấy chương trình hiện hành của khóa khác; việc thanh toán LT-07 không tự xác nhận đủ điều kiện dự thi.
- Cơ sở nhận đủ 880.000 đồng và phân bổ chính xác cho sáu nghĩa vụ; chưa có tiền dư ban đầu.
- Theo chính sách tài chính giả định, ba dịch vụ NV-01 đến NV-03 chỉ chuyển khỏi nhóm tiền nhận trước khi phần dịch vụ tương ứng đã được cung cấp.
- Thẻ được cấp; sinh viên dự LT-07 và dịch vụ thi được xác nhận hoàn thành.
- Chỉ một bản xác nhận được cấp. Bản còn lại bị hủy hợp lệ trước khi thực hiện, được hoàn đủ 40.000 đồng.
- Khi trả thiết bị, có quyết định bồi hoàn hợp lệ 20.000 đồng. Chính sách cho phép tạo nghĩa vụ bồi hoàn riêng và dùng 20.000 đồng từ khoản bảo đảm để thanh toán. Cơ sở hoàn lại 280.000 đồng.
- Hai đối tác nhận đủ lần lượt 240.000 và 30.000 đồng. TR-A không có hoa hồng trong tình huống này.
- Mọi khoản hoàn và chuyển đối tác đều đã được xác nhận thực chi, không chỉ mới được phê duyệt.

### 7.2. Tiêu chí hoàn tất sản phẩm

1. Bảng đối chiếu phải phân loại đủ 880.000 đồng ngay lúc nhận, khi dịch vụ chưa được cung cấp.
2. Nghĩa vụ dịch vụ sau hủy và số dư phải hoàn phải tách riêng cho một bản xác nhận đã cấp và một bản bị hủy.
3. Quyết định xử lý bảo đảm phải giải thích được 300.000 đồng được dùng và hoàn ra sao, không mặc định là doanh thu.
4. Số tiền giữ lại cuối chuỗi phải tách dịch vụ của cơ sở với bồi hoàn, không gọi là lợi nhuận.
5. Khi nhận lặp thông báo thành công, tổng thu, phân bổ và số dư hoàn phải không tăng.

### 7.3. Sổ đối chiếu đầu ra hoàn chỉnh

**Tại thời điểm vừa thu tiền:**

- Dịch vụ chưa cung cấp: 80.000 + 80.000 + 150.000 = **310.000 đồng tiền nhận trước** theo giả định.
- Bảo đảm phải hoàn: **300.000 đồng**.
- Thu hộ phải trả: 240.000 + 30.000 = **270.000 đồng**.
- Tổng ba nhóm: 310.000 + 300.000 + 270.000 = **880.000 đồng**. Không ghi toàn bộ thành doanh thu dịch vụ.

**Sau cung cấp và hủy một bản xác nhận:**

- Dịch vụ thực tế của cơ sở: 80.000 + 40.000 + 150.000 = **270.000 đồng**.
- Phần dịch vụ đã thu nhưng bị hủy: **40.000 đồng**, được chuyển thành số dư phải hoàn rồi thực chi hoàn.
- Hủy phải giữ liên kết đến NV-02 và số lượng một bản bị hủy. Không hủy cả yêu cầu làm mất dấu một bản đã cấp.

**Khi trả thiết bị:**

- Tạo nghĩa vụ bồi hoàn riêng **20.000 đồng**, liên kết biên bản và quyết định.
- Giải tỏa **20.000 đồng** bảo đảm để thanh toán nghĩa vụ đó theo quyền được duyệt.
- **280.000 đồng** còn lại được hoàn. Khoản bảo đảm phải hoàn cuối cùng bằng 0.
- Phần bồi hoàn 20.000 đồng đi vào nhóm tài chính được chính sách của TR-A quy định cho bồi hoàn, không tự gộp vào doanh thu cấp thẻ hay doanh thu học phí.

**Đối chiếu tiền của toàn chuỗi:**

```text
Thu từ sinh viên                              880.000
Trừ hoàn phần xác nhận bị hủy                  40.000
Trừ hoàn bảo đảm                              280.000
Trừ chuyển đối tác bảo hiểm                   240.000
Trừ chuyển đối tác chuyển phát                 30.000
Tiền còn giữ lại                              290.000

Phân tích phần giữ lại:
Dịch vụ đã cung cấp                           270.000
Bồi hoàn theo quyết định                       20.000
Tổng                                         290.000
```

Đây là đối chiếu dòng tiền của riêng tình huống, không phải lợi nhuận: chưa có dữ kiện chi phí vận hành. Tiền thu hộ đã tất toán và bảo đảm đã xử lý hết; chúng không trở thành doanh thu chỉ vì được nhận qua tài khoản của cơ sở.

Thông báo thanh toán gửi lặp không tạo thêm giao dịch thu, không tăng phân bổ và không làm tăng số dư hoàn. Hệ thống cần nhận diện bằng mã giao dịch ngoài gắn với bên cung cấp và pháp nhân nhận tiền; không chỉ dựa vào tên sinh viên.

### 7.4. Bộ điều kiện nghiệm thu và lý do thiết kế

| Mã | Given — Dữ kiện đã có | When — Sự kiện | Then — Kết quả phải đạt |
|---|---|---|---|
| AC-01 | Sáu nghĩa vụ được duyệt theo PCF-HN v2 | Xác nhận thu 880.000 đồng lần đầu | Phân bổ đúng sáu dòng; theo dõi 310.000 nhận trước, 300.000 bảo đảm và 270.000 thu hộ |
| AC-02 | NV-02 đã thu 80.000 đồng, chỉ một bản được cấp | Hủy hợp lệ bản chưa cấp | Nghĩa vụ NV-02 còn 40.000; tạo số dư hoàn 40.000; giữ bằng chứng bản đã cấp |
| AC-03 | Có quyết định bồi hoàn 20.000 từ bảo đảm 300.000 | Xử lý trả thiết bị | Tạo nghĩa vụ bồi hoàn riêng 20.000, phân bổ phần bảo đảm được phép và giải tỏa 280.000 còn lại |
| AC-04 | Các khoản hoàn và chuyển đối tác đã xác nhận thực chi | Chốt đối chiếu chuỗi | Tiền giữ lại 290.000; trong đó dịch vụ 270.000, bồi hoàn 20.000; bảo đảm và phải trả đối tác đều bằng 0 |
| AC-05 | Giao dịch thu ban đầu đã xử lý | Nhận lại cùng mã giao dịch ngoài của cùng bên cung cấp và pháp nhân | Không thêm tiền thu hoặc phân bổ; lưu dấu lần tiếp nhận lặp để tra soát |
| AC-06 | NV-02 có số dư hoàn 40.000 đang được giữ chỗ cho yêu cầu thứ nhất | Yêu cầu thứ hai xin hoàn cùng số tiền | Chặn giữ chỗ lần hai; trạng thái chưa thực chi không được báo là đã hoàn |

Các quyết định thiết kế cần bảo vệ khi bàn giao:

1. **Tách dòng theo bản chất:** một giao dịch 880.000 đồng không đủ làm đơn vị hạch toán. Sáu dòng nghĩa vụ cho phép xác định riêng bên hưởng, chứng cứ cung cấp và số dư phải hoàn.
2. **Tách phần thực hiện khỏi phần hủy:** NV-02 vẫn có một bản đã cấp. Hủy cả yêu cầu sẽ làm sai sản lượng và giảm quá 40.000 đồng; vì vậy điều chỉnh theo số lượng và liên kết nghĩa vụ gốc.
3. **Tách chứng cứ nghiệp vụ khỏi trạng thái tiền:** hoàn được duyệt chưa phải đã chi, dịch vụ đã làm chưa chứng minh tiền đã vào ngân hàng. Các trạng thái riêng cho phép tìm đúng khâu có chênh lệch.
4. **Đóng dấu chính sách và chống lặp:** lưu PCF-HN v2, CT-K24 v3 và định danh sự kiện giúp giải thích quyết định lịch sử. Không chọn lại giá khi gửi lại sự kiện hoặc tự coi lần thi mới là học lại.

Nhánh hủy một bản và nhánh hoàn đồng thời là các ngoại lệ của cùng mẫu. Nếu đối tác đã nhận tiền rồi mới có yêu cầu hủy thu hộ, mẫu này không cho phép xóa khoản đã chuyển; phải mở quy trình thu hồi/hoàn theo thỏa thuận riêng và chỉ xác nhận hoàn khi có thực chi.

## 8. Dữ liệu cần giữ để truy ngược một khoản thu

Không cần thiết kế toàn bộ hệ thống tài chính trong phân hệ đào tạo, nhưng mỗi nghĩa vụ phải đủ dữ liệu để giải thích được nguồn gốc:

| Cụm dữ liệu | Trường nghiệp vụ tiêu biểu |
|---|---|
| Định danh và bên liên quan | Mã nghĩa vụ, sinh viên, người nộp, pháp nhân sở hữu, cơ sở áp dụng, đơn vị cung cấp |
| Đối tượng gốc | Loại đối tượng, mã yêu cầu, lần thi, lần đăng ký hoặc hợp đồng; không dùng một trường “mã lớp” thay tất cả |
| Căn cứ chính sách | Mã và phiên bản biểu phí, phạm vi, mốc chọn giá, căn cứ phê duyệt |
| Cấu thành tiền | Số lượng, đơn giá, tiền tệ, miễn giảm, tổng nghĩa vụ sau điều chỉnh |
| Phân loại tài chính | Dịch vụ/thu hộ/bảo đảm, bên hưởng, trung tâm quản trị, phiên bản ánh xạ kế toán |
| Thanh toán | Mã giao dịch, tổng tiền, phân bổ, số tiền chưa phân bổ, trạng thái đối soát |
| Cung cấp | Kết quả bàn giao, số lượng hoàn thành, thời điểm và người xác nhận |
| Điều chỉnh và hoàn | Nghĩa vụ gốc, lý do, quyết định, số tiền, người duyệt và giao dịch thực chi |
| Kiểm toán | Ai thực hiện, lúc nào, thay đổi nào, liên kết sự kiện và trạng thái tích hợp |

Người nộp có thể là phụ huynh hoặc tổ chức tài trợ, khác người học. Quyền nhận hoàn phải xác định theo chính sách và bằng chứng thanh toán, không tự suy rằng người học luôn là tài khoản nhận tiền.

Nếu nghĩa vụ bị khiếu nại, giữ trạng thái tranh chấp và căn cứ giải quyết. Không dùng xóa dữ liệu để làm mất khoản phải thu đang chờ xem xét.

## 9. Quy tắc kiểm soát và tích hợp

### 9.1. Những bất biến cần giữ

1. Một sự kiện phát sinh chỉ tạo một nghĩa vụ cho cùng khoản thu, đối tượng và phạm vi. Có thể bổ sung lần điều chỉnh, nhưng phải có liên kết bản gốc.
2. Không thu riêng phần đã được bao gồm trong học phí hoặc gói dịch vụ nếu không có căn cứ ngoại lệ hợp lệ.
3. Mỗi phân bổ phải biết đang thanh toán nghĩa vụ nào; không dùng tổng tiền theo sinh viên để che nhầm khoản.
4. Không tự động cấn trừ khoản thu hộ hoặc bảo đảm sang học phí đang thiếu.
5. Tổng tiền thực hoàn không vượt số dư được hoàn đã phê duyệt; yêu cầu hoàn đang xử lý phải giữ chỗ số dư để tránh hoàn hai lần.
6. Dịch vụ chưa hoàn thành không được báo là đã hoàn thành chỉ vì nhận tiền. Tiền thu hộ chưa chuyển không được báo là đã tất toán với đối tác.
7. Điều chỉnh một phần phải giữ số lượng, giá trị và lịch sử phần đã thực hiện.
8. Mọi giao dịch khác pháp nhân hoặc khác tiền tệ phải đi theo quy trình riêng được duyệt, không cộng hoặc cấn trừ trực tiếp.

Một kiểm tra tổng quát ở lớp thanh toán, trong phạm vi cùng tiền tệ, là:

```text
Tiền thu đã xác nhận - tiền thực hoàn cho người nộp
= tiền đang phân bổ ròng vào các nghĩa vụ + tiền chưa phân bổ
```

Ở đây, “phân bổ ròng” đã loại các phần phân bổ được đảo khi hủy hoặc hoàn; không phải tổng phân bổ lịch sử. Chuyển tiền thu hộ cho đối tác không phải hoàn cho người nộp và được đối chiếu ở sổ phải trả đối tác riêng. Không đưa nó vào công thức này rồi kết luận sinh viên nợ lại.

### 9.2. Ranh giới với hệ thống kế toán

Phân hệ đào tạo cung cấp căn cứ nghiệp vụ: ai yêu cầu, chính sách nào, dịch vụ nào đã thực hiện và quyết định điều chỉnh nào có hiệu lực. Bộ phận tài chính sở hữu ánh xạ kế toán, điều kiện ghi nhận, chứng từ và quy trình khóa kỳ.

Mỗi sự kiện chuyển sang kế toán cần có mã định danh ổn định, số thứ tự hoặc phiên bản, pháp nhân, tiền tệ, ngày nghiệp vụ, thời điểm xử lý và liên kết đến nghĩa vụ gốc. Nhận cùng sự kiện hai lần phải cho cùng kết quả, không tạo hai khoản hạch toán.

Nếu kế toán từ chối vì thiếu mã đối tác hoặc trung tâm quản trị:

- Giao dịch thu tiền đã xác nhận vẫn phải được giữ nguyên.
- Đánh dấu lỗi chuyển sổ và đưa vào hàng chờ xử lý, không tự thu lại từ người học.
- Khi gửi lại phải dùng định danh sự kiện cũ hoặc cơ chế được thống nhất để tránh ghi trùng.
- Nếu kỳ liên quan đã khóa, thực hiện điều chỉnh theo quy trình tài chính; không đổi ngày dịch vụ để lách khóa kỳ.

Trạng thái “đã chuyển dữ liệu” khác “kế toán đã chấp nhận”. Cả hai cũng khác “tiền đã vào tài khoản ngân hàng”.

### 9.3. Quyền vận hành

Người ban hành biểu phí, người miễn giảm, người xác nhận cung cấp và người phê duyệt hoàn cần có phạm vi quyền rõ theo cơ sở/pháp nhân. Khi một người kiêm nhiệm, vẫn phải lưu hành động và căn cứ, đồng thời áp dụng kiểm soát được cơ sở phê duyệt.

Không để nhân viên thu tiền tự đổi nhãn “thu hộ” thành “dịch vụ của trường” chỉ để vượt qua lỗi ánh xạ. Đó là thay đổi bản chất tài chính, không phải chỉnh mô tả.

## 10. Báo cáo đúng câu hỏi

| Báo cáo | Chỉ tiêu chính | Sai lệch cần tránh |
|---|---|---|
| Nghĩa vụ ngoài học phí | Phát sinh, điều chỉnh, đã phân bổ, còn phải nộp theo loại và cơ sở | Gộp thu hộ, bảo đảm vào nợ học phí |
| Tiền thu và hoàn | Tiền đến, hoàn thực chi, tiền chưa phân bổ, giao dịch chưa đối soát | Chỉ đếm thông báo thanh toán thành công |
| Dịch vụ | Số yêu cầu/bản/lần thi đã hoàn thành, phần hủy | Suy sản lượng từ số giao dịch thu |
| Thu hộ | Phát sinh phải trả, đã chuyển, còn phải trả theo đối tác | Báo tiền đã chuyển đối tác thành chi phí dịch vụ của trường một cách mặc định |
| Bảo đảm | Đang giữ, đến hạn giải tỏa, đã hoàn, đã xử lý theo quyết định | Coi số bảo đảm đang giữ là doanh thu chưa phân bổ |
| Doanh thu và đối chiếu tài chính | Phần đủ điều kiện theo chính sách, lỗi tích hợp, chênh lệch | Đồng nhất tổng thu tiền với doanh thu hoặc lợi nhuận |

Báo cáo theo kỳ học chỉ là một góc nhìn. Dịch vụ cấp giấy xác nhận có thể xảy ra sau tốt nghiệp, còn hoàn bảo đảm có thể xảy ra sau kỳ sử dụng. Vì vậy phải giữ đồng thời kỳ liên quan, ngày cung cấp, ngày thu và ngày hoàn, thay vì ép tất cả về một kỳ.

Không tự chặn đăng ký học, dự thi hoặc xét tốt nghiệp vì “còn nợ” một khoản ngoài học phí. Mỗi loại khoản thu cần quy tắc riêng về ảnh hưởng học vụ, phạm vi áp dụng và cách xử lý tranh chấp. Trạng thái nợ tài chính không tự tạo quyền áp dụng mọi biện pháp học vụ.

## 11. Các ca kiểm chứng nghiệp vụ trọng yếu

- **Đổi biểu phí giữa yêu cầu và thanh toán:** chọn đúng phiên bản theo mốc đã quy định, không theo ngày thuận tiện.
- **Hai cơ sở có giá khác nhau:** cùng dịch vụ nhưng áp dụng đúng cơ sở, nhóm người học và pháp nhân.
- **Một lần thi có thông báo đăng ký lặp:** chỉ một nghĩa vụ; lần thi khác không bị gộp nhầm.
- **Học lại nhưng không thi lại, hoặc thi lại nhưng không học lại:** không suy nghĩa vụ từ đối tượng sai.
- **Thu trước, cấp một phần:** chỉ phần đủ điều kiện được chuyển nhóm tài chính; phần còn lại vẫn truy được.
- **Hủy trước khi thu và hủy sau khi thu:** ca đầu không tạo hoàn tiền; ca sau xử lý số dư đã nhận.
- **Hoàn một phần khi có hai yêu cầu hoàn đồng thời:** tổng số dư được giữ chỗ và thực hoàn không vượt quyền.
- **Thu hộ đã chuyển đối tác rồi mới hủy:** không xóa khoản phải trả lịch sử; mở quy trình thu hồi/hoàn theo thỏa thuận.
- **Bảo đảm có bồi hoàn:** tạo căn cứ riêng, xử lý đúng số tiền được duyệt và hoàn phần còn lại.
- **Tích hợp kế toán lỗi sau thanh toán:** không thu lại, không mất nghĩa vụ, gửi lại không ghi trùng.
- **Khoản nợ đang tranh chấp:** không áp dụng chặn học vụ ngoài chính sách có hiệu lực.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi toàn bộ 880.000 đồng vào doanh thu dịch vụ | Nhìn tổng giao dịch thay vì bên hưởng; doanh thu bị cộng cả thu hộ và bảo đảm | Phân bổ sáu nghĩa vụ; tại lúc thu tách 310.000 nhận trước, 300.000 bảo đảm, 270.000 thu hộ |
| Dùng mã HP-X làm khóa duy nhất cho mọi khoản khảo thí | Nhầm học phần với lần thi; có thể thu trùng lần LT-07 hoặc bỏ sót lần thi khác | Gắn khoản khảo thí với lần thi và lần đăng ký liên quan; kiểm tra phần đã bao gồm bằng chương trình đúng khóa và biểu phí đúng cơ sở |
| Đổi giá nghĩa vụ cũ khi cập nhật biểu phí | Tra giá hiện tại ở mọi lần hiển thị; số tiền lịch sử đổi dù yêu cầu đã được chấp nhận | Giữ bản chụp giá và mốc chọn phiên bản; chỉ điều chỉnh bằng nghiệp vụ có căn cứ liên kết bản gốc |
| Hủy hai bản xác nhận dù đã cấp một bản | Chỉ lưu trạng thái cấp ở cấp yêu cầu; mất dấu sản lượng và tạo hoàn quá mức | Lưu số lượng đã cấp, số lượng bị hủy; trong NV-02 chỉ hủy 40.000, giữ nghĩa vụ 40.000 của bản đã cấp |
| Giữ toàn bộ bảo đảm vì có hư hỏng | Không tách quyền giữ lại khỏi số tiền đã nhận; người học mất quyền hoàn phần không liên quan | Tạo nghĩa vụ bồi hoàn 20.000 theo quyết định, dùng đúng phần được phép và hoàn 280.000, không chuyển cả 300.000 sang doanh thu |
| Hai yêu cầu hoàn đều thấy cùng số dư khả dụng | Chỉ trừ số dư khi ngân hàng báo đã chi; hai yêu cầu cùng được duyệt làm hoàn vượt quyền | Giữ chỗ số dư khi chấp nhận xử lý; kiểm tra khả dụng và giữ chỗ trong cùng thao tác, giải phóng khi yêu cầu thất bại hoặc bị hủy hợp lệ |
| Thu lại tiền khi chuyển sổ kế toán báo lỗi | Gộp trạng thái thanh toán với trạng thái tích hợp; tạo lần thu thứ hai dù tiền đã nhận | Giữ giao dịch đã xác nhận, đánh dấu lỗi chuyển sổ và gửi lại cùng định danh sự kiện; không sửa loại khoản thu để vượt lỗi ánh xạ |

## Bài thực hành

Các bài dưới đây **độc lập với nhau và với sản phẩm mẫu**. Mọi chính sách, mã và mức tiền là giả định cho đúng cơ sở nêu trong từng bài; không cộng các khoản giữa các bài. Đơn vị là đồng, không có khoản thuế, phí giao dịch hoặc số dư nào khác ngoài dữ kiện.

### Bài 1 — Phân loại tiền nhận

CS-DN thuộc TR-B áp dụng PCF-DN v1: cấp lại thẻ 60.000 là dịch vụ của cơ sở, 180.000 thu hộ đối tác BH-B, 200.000 là bảo đảm mượn thiết bị phải hoàn. Người học nộp đủ 440.000; lúc nhận chưa cấp thẻ. Chính sách tài chính của TR-B theo dõi tiền thẻ nhận trước đến khi bàn giao, còn hai khoản kia chưa được giải tỏa hay chuyển đối tác.

**Đầu ra:** Lập bảng ba dòng phân loại ngay khi nhận tiền và sau khi cấp thẻ; đối chiếu tổng tiền và chỉ ra khoản nào chưa thuộc dịch vụ đã cung cấp. Chưa có nghiệp vụ hoàn hoặc chuyển đối tác.

### Bài 2 — Phiên bản và phần đã bao gồm

CS-CT thuộc TR-C dùng BF-CT v4, giá cấp lại thẻ 70.000; v5 giá 85.000 hiệu lực từ 01/10 của lịch giả định. Chính sách chọn giá tại ngày yêu cầu được chấp nhận. Yêu cầu TH-21 được chấp nhận 28/09, trả tiền 02/10. Người học khóa K26 theo CT-K26 v1 có lần đăng ký DKH-21 vào lớp LHP-21 của học phần HP-21, kỳ HK1. Hồ sơ này có hai lần thi: LT-21 đã được học phí bao gồm; LT-22 là dịch vụ thi thêm được chấp nhận 02/10, được BF-CT v5 cho phép thu riêng 120.000 theo đúng phạm vi CT-K26 v1. Không có miễn giảm.

**Đầu ra:** Lập ba dòng quyết định thu cho TH-21, LT-21 và LT-22, ghi số tiền, phiên bản và đối tượng gốc. Tính tổng nghĩa vụ ngoài học phí; giải thích vì sao không dùng giá thẻ tại ngày thanh toán và không gộp hai lần thi theo HP-21.

### Bài 3 — Cấp một phần, hủy và thông báo lặp

CS-HP thuộc TR-D áp dụng HS-HP v1: yêu cầu YC-31 có ba bản xác nhận, mỗi bản 50.000. Đã thu đủ 150.000 qua giao dịch TX-31, đã cấp hai bản; bản thứ ba được hủy hợp lệ trước khi cấp và được duyệt hoàn đủ. Tiền nhận trước chỉ chuyển phần đã cấp theo chính sách; yêu cầu hoàn chưa thực chi. Bên cung cấp gửi lại cùng thông báo thành công của TX-31.

**Đầu ra:** Tính nghĩa vụ còn lại, dịch vụ đủ điều kiện, số dư phải hoàn và tiền đang giữ trước khi chi hoàn. Sau đó tính tiền giữ lại khi hoàn thành; viết điều kiện nghiệm thu khi nhận lặp TX-31.

### Bài 4 — Giữ chỗ hoàn và lỗi chuyển sổ

CS-HUE thuộc TR-E áp dụng BD-HUE v2: có 400.000 bảo đảm đã thu. Quyết định hợp lệ tạo nghĩa vụ bồi hoàn 70.000 và cho phép thanh toán từ bảo đảm; phần còn lại được duyệt hoàn cho đúng người nộp đã xác minh. Yêu cầu hoàn R1 xin 250.000 đã được giữ chỗ, chưa thực chi. R2 xin 150.000 tiếp theo. Chính sách chỉ nhận đủ số tiền của từng yêu cầu, không tự giảm yêu cầu; số dư giữ chỗ không thể dùng cho yêu cầu khác. Sự kiện bồi hoàn E-41 gửi kế toán bị từ chối vì thiếu trung tâm quản trị; chưa có chi hoàn hoặc giao dịch tiền nào khác.

**Đầu ra:** Tính bảo đảm còn phải hoàn, số khả dụng sau R1, quyết định đối với R2 và số tiền cơ sở còn giữ ở thời điểm đó. Viết cách khôi phục E-41 mà không thu lại và ba điều kiện nghiệm thu bảo vệ số dư cùng lịch sử giao dịch.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Lúc nhận: tiền dịch vụ nhận trước 60.000, phải trả BH-B 180.000, bảo đảm phải hoàn 200.000; tổng 440.000. Sau bàn giao thẻ: 60.000 được chuyển sang phần dịch vụ đủ điều kiện theo PCF-DN v1/chính sách tài chính đã nêu; thu hộ và bảo đảm vẫn lần lượt 180.000, 200.000. Tiền thực giữ vẫn 440.000 vì chưa có chi; 380.000 không trở thành doanh thu cơ sở chỉ vì thẻ đã cấp.
2. **Bài 2:** TH-21 = 70.000 theo BF-CT v4 vì mốc chọn giá là 28/09; không áp 85.000 tại 02/10. LT-21 không tạo nghĩa vụ thu riêng vì đã bao gồm trong học phí DKH-21 theo CT-K26 v1. LT-22 = 120.000 theo BF-CT v5 có hiệu lực khi dịch vụ được chấp nhận 02/10 và đúng phạm vi CT-K26 v1; tổng ngoài học phí **190.000**. TH-21 gắn yêu cầu, hai quyết định khảo thí gắn hai lần thi riêng liên kết DKH-21, không dùng HP-21 thay định danh lần thi. Cùng ngày thanh toán không có nghĩa mọi dòng dùng cùng phiên bản vì ngày chấp nhận có thể khác nhau.
3. **Bài 3:** Sau hủy, nghĩa vụ YC-31 còn **100.000**, cũng là phần dịch vụ hai bản đã cấp đủ điều kiện theo giả định. **50.000** là số dư phải hoàn, chưa phải tiền đã chi; trước khi hoàn vẫn giữ **150.000**. Khi xác nhận hoàn đủ 50.000, tiền giữ lại còn **100.000**, số dư hoàn bằng 0. Given TX-31 đã ghi nhận, When nhận lại cùng mã/bên cung cấp/pháp nhân, Then tổng thu vẫn 150.000, nghĩa vụ vẫn 100.000, không tạo phân bổ hay hoàn mới. Lý do là thông báo lặp không phải giao dịch tiền mới.
4. **Bài 4:** Sau phân bổ bồi hoàn 70.000, bảo đảm còn phải hoàn **330.000**. R1 giữ chỗ 250.000 nên khả dụng **80.000**; từ chối nhận R2 với 150.000, không âm thầm sửa thành 80.000. Tiền thực giữ vẫn **400.000**, gồm 70.000 đã dùng cho nghĩa vụ bồi hoàn và 330.000 chưa thực chi hoàn; giữ chỗ không phải chi tiền. Bổ sung trung tâm quản trị được duyệt rồi gửi lại E-41 với định danh ổn định/cơ chế chống lặp đã thống nhất, giữ nguyên giao dịch thu và quyết định bồi hoàn. Ba điều kiện nghiệm thu: (a) R2 không làm thay đổi giữ chỗ 250.000 hay khả dụng 80.000; (b) chỉ xác nhận thực chi R1 mới giảm tiền giữ 250.000, còn 80.000 bảo đảm phải hoàn và 70.000 bồi hoàn; (c) E-41 được kế toán chấp nhận tối đa một lần, lỗi chuyển sổ không tạo thu tiền hoặc nghĩa vụ bồi hoàn thứ hai. Phân loại tài chính cuối cùng của bồi hoàn do TR-E phê duyệt, không mặc định là doanh thu học phí.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một giao dịch đã thanh toán đủ không đủ bằng chứng để ghi toàn bộ là doanh thu dịch vụ?
2. Lần đăng ký học lại khác lần thi lại thế nào khi xác định nghĩa vụ thu ngoài học phí?
3. Vì sao cần lưu cả phiên bản biểu phí và phiên bản ánh xạ kế toán?
4. Hủy nghĩa vụ sau khi đã thu tiền khác thực chi hoàn ở điểm nào?
5. Tiền thu hộ đã chuyển đối tác có làm sinh viên trở lại trạng thái chưa thanh toán không? Vì sao?
6. Khoản nợ ngoài học phí đang tranh chấp có tự động cho phép chặn xét tốt nghiệp không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Thanh toán chỉ xác nhận tiền và phân bổ.** Dịch vụ có thể chưa cung cấp, tiền có thể thuộc đối tác hoặc phải hoàn như bảo đảm; cần bản chất và chứng cứ đủ điều kiện theo chính sách tài chính để phân loại đúng.
2. **Học lại gắn với lần đăng ký học mới, thi lại gắn với lần đánh giá cụ thể.** Thi lại không tự tạo lần đăng ký học mới; khoản thu cần kiểm tra chương trình áp dụng cho khóa và phạm vi học phí của lần đăng ký, tránh vừa thu theo đăng ký vừa thu lại phần đã bao gồm.
3. **Hai phiên bản trả lời hai câu hỏi khác nhau.** Biểu phí xác định nghĩa vụ và giá; ánh xạ kế toán xác định nơi chuyển sổ. Đổi cách chuyển sổ không tự cho phép đổi giá đã quyết định cho người học.
4. **Hủy làm giảm hoặc loại bỏ nghĩa vụ; thực chi hoàn làm giảm tiền đang giữ.** Sau hủy có thể tồn tại số dư chờ hoàn, nhưng chưa được báo đã trả; khi hoàn không giảm nghĩa vụ thêm lần nữa.
5. **Không.** Phân bổ thanh toán của sinh viên đã hoàn tất; chuyển đối tác làm giảm khoản phải trả đối tác, không đảo tiền người học đã nộp. Chỉ điều chỉnh có căn cứ mới được thay đổi nghĩa vụ hoặc phân bổ.
6. **Không tự động.** Phải có quy tắc học vụ áp dụng đúng cơ sở, khóa/chương trình và phiên bản, đồng thời xử lý trạng thái tranh chấp theo quy trình. Một nhãn nợ tài chính không phải quyền áp dụng mọi biện pháp học vụ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng khoản thu xác định được dịch vụ, đơn vị tính, bên hưởng và việc đã/không được bao gồm trong học phí.
- [ ] Nghĩa vụ giữ đúng cơ sở, pháp nhân và phiên bản biểu phí tại mốc chọn giá; đổi biểu phí không đổi nghĩa vụ lịch sử.
- [ ] Khoản khảo thí truy được lần thi, lần đăng ký liên quan và chương trình áp dụng cho khóa, không chỉ mã học phần.
- [ ] Một giao dịch gộp phân bổ được về từng nghĩa vụ và tách rõ nhận trước, dịch vụ, thu hộ, bảo đảm.
- [ ] Cấp dịch vụ một phần và hủy phần còn lại giữ đủ số lượng, giá trị, bằng chứng và liên kết nghĩa vụ gốc.
- [ ] Quyết định bồi hoàn có căn cứ riêng; chỉ dùng phần bảo đảm được phép và giải tỏa đúng phần còn lại.
- [ ] Hoàn đang xử lý giữ chỗ số dư; hai yêu cầu đồng thời không thể hoàn vượt phần được duyệt.
- [ ] Chỉ có xác nhận thực chi mới báo đã hoàn; người nhận được kiểm tra theo quyền nhận hoàn và bằng chứng thanh toán.
- [ ] Gửi lặp thông báo tiền hoặc sự kiện chuyển sổ không tăng tiền, phân bổ, số dư hoàn hay kết quả hạch toán.
- [ ] Khoản thu hộ chuyển đối tác được đối soát riêng, không làm sinh viên nợ lại và không mặc định thành doanh thu trường.
- [ ] Lỗi chuyển sổ giữ nguyên giao dịch thu; có cách sửa dữ liệu và gửi lại không ghi trùng, không lách kỳ khóa.
- [ ] Ảnh hưởng đến đăng ký học, dự thi hoặc tốt nghiệp có căn cứ học vụ riêng và xử lý được khoản đang tranh chấp.

## 12. Kết luận

Khoản thu không thuộc học phí cần được phân tích từ **bản chất dịch vụ và nghĩa vụ**, không từ tên hiển thị trên cổng thanh toán. Một khoản phải gắn với đúng cơ sở, pháp nhân, đối tượng giáo dục và phiên bản chính sách; đồng thời tách bạch nghĩa vụ người học, tiền thực nhận và kết quả hạch toán.

Ba câu hỏi cuối cùng cho mỗi dòng biểu phí là: **thu vì điều gì, tiền cuối cùng thuộc ai, và bằng chứng nào cho phép chuyển trạng thái tài chính?** Trả lời được ba câu đó mới tránh được thu trùng, nhận nhầm doanh thu và hoàn sai đối tượng.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ tra cứu khái niệm và căn cứ khi thiết kế nghiệp vụ. Trước khi triển khai, bộ phận phụ trách phải xác nhận văn bản, sửa đổi và chế độ kế toán áp dụng cho loại cơ sở; bài không khẳng định mọi cơ sở dùng cùng chế độ hay IFRS. Dẫn cổng chính thức khi không xác nhận đường dẫn trang văn bản riêng.

1. **Bộ Giáo dục và Đào tạo — Thông tư 09/2024/TT-BGDĐT về công khai trong hoạt động của các cơ sở giáo dục thuộc hệ thống giáo dục quốc dân.** Tra cứu yêu cầu công khai thu, chi tài chính, học phí và khoản thu khác để xác định thông tin biểu phí cần cung cấp cho người học. Cổng chính thức: https://moet.gov.vn/ ; đối chiếu văn bản và phiên bản trên https://vbpl.vn/ .
2. **Bộ Tài chính — Chuẩn mực kế toán Việt Nam số 14 “Doanh thu và thu nhập khác”, ban hành kèm Quyết định 149/2001/QĐ-BTC.** Tra cứu phạm vi doanh thu, điều kiện ghi nhận dịch vụ và phân biệt khoản thu hộ; dùng làm đầu vào trao đổi với tài chính theo chế độ cơ sở thực tế áp dụng, không suy tài khoản từ tên phí. Cổng chính thức: https://mof.gov.vn/ ; tra cứu bản văn tại https://vbpl.vn/ .
3. **IFRS Foundation — IFRS 15, Revenue from Contracts with Customers.** Tra cứu nghĩa vụ thực hiện, thời điểm ghi nhận doanh thu dịch vụ và hướng dẫn principal–agent để đối chiếu quan hệ cung cấp dịch vụ/thu hộ. Đây là nguồn so sánh khái niệm, không phải yêu cầu tự áp IFRS cho mọi trường tại Việt Nam. Nguồn chính thức: https://www.ifrs.org/ .

