# Các bên tham gia một giao dịch và trách nhiệm với dòng tiền

Trong ngân hàng, một giao dịch có thể đi qua nhiều chủ thể nhưng chỉ được ghi nhận thành công khi trách nhiệm của từng bên, trạng thái lệnh và các bút toán liên quan khớp với nhau. Người gửi lệnh chịu trách nhiệm về tính hợp lệ của chỉ thị; ngân hàng phục vụ tài khoản kiểm tra quyền và khả năng chi trả; các tổ chức trung gian chuyển tiếp hoặc bù trừ; ngân hàng thụ hưởng ghi có cho người nhận theo quy tắc của kênh thanh toán. Mỗi bước có thể làm thay đổi số dư, khoản tiền đang bị giữ, hạn mức hoặc nghĩa vụ phải trả giữa các ngân hàng.

Bài này tập trung vào giao dịch chuyển tiền và dùng tiền gửi, tín dụng để làm rõ cách xác định ai đang giữ tiền, ai ghi nợ, ai ghi có và ai chịu trách nhiệm khi kết quả chưa rõ. Các vai trò có thể do một tổ chức đảm nhiệm đồng thời. Ví dụ, chuyển tiền giữa hai tài khoản cùng ngân hàng không cần ngân hàng trung gian hay bước thanh toán liên ngân hàng.

## 1. Phân biệt người tham gia, lệnh thanh toán và dòng tiền

Trước khi xác định trách nhiệm, cần tách bốn đối tượng thường bị gọi chung là “giao dịch”:

| Đối tượng | Ý nghĩa trong nghiệp vụ | Câu hỏi cần trả lời |
|---|---|---|
| Chỉ thị hoặc lệnh | Yêu cầu của khách hàng đề nghị ngân hàng thực hiện một việc, chẳng hạn chuyển 2.500.000 VND cho người thụ hưởng | Ai lập lệnh, ai có quyền duyệt, lệnh áp dụng cho tài khoản nào? |
| Giao dịch nghiệp vụ | Hồ sơ được ngân hàng tiếp nhận và quản lý xuyên suốt vòng đời xử lý | Đây là lần gửi lại của lệnh cũ hay một lệnh mới? Trạng thái hiện tại là gì? |
| Bút toán | Ghi nhận kế toán làm tăng hoặc giảm tài sản, nợ phải trả, thu nhập hay chi phí | Tài khoản nào bị ghi nợ, tài khoản nào được ghi có, bút toán đã được hạch toán chưa? |
| Thanh toán/quyết toán | Việc chuyển giao giá trị giữa các ngân hàng hoặc thành viên thanh toán để hoàn tất nghĩa vụ | Nghĩa vụ liên ngân hàng đã được quyết toán chưa, bằng chứng nào xác nhận? |

Một lệnh được tiếp nhận chưa chắc đã được quyết toán. Một giao dịch có thể đang chờ xử lý dù ngân hàng đã phong tỏa tiền của khách hàng. Ngược lại, bút toán ghi nợ trên tài khoản khách hàng có thể đã phát sinh trong khi xác nhận từ ngân hàng nhận chưa về. Vì vậy, không suy ra trạng thái thanh toán chỉ từ một dấu hiệu đơn lẻ như màn hình báo “đã gửi”, số dư khả dụng giảm hoặc có mã tham chiếu.

## 2. Các bên tham gia và trách nhiệm

### 2.1. Khách hàng ra lệnh và chủ tài khoản trả tiền

Người ra lệnh có thể là chủ tài khoản hoặc người được chủ tài khoản ủy quyền. Trong khách hàng doanh nghiệp, người lập lệnh và người phê duyệt thường là hai người khác nhau theo hạn mức và ma trận chữ ký đã đăng ký.

Trách nhiệm nghiệp vụ của bên ra lệnh gồm:

- Cung cấp đúng tài khoản nguồn, người thụ hưởng, số tài khoản hoặc định danh nhận tiền, ngân hàng nhận, số tiền, loại tiền và nội dung cần thiết.
- Sử dụng phương thức xác thực hợp lệ và có đủ quyền trên tài khoản tại thời điểm ra lệnh.
- Hoàn tất số lượng phê duyệt theo hồ sơ ủy quyền, hạn mức giao dịch và chính sách của ngân hàng.
- Chịu trách nhiệm về mục đích và thông tin giao dịch trong phạm vi nghĩa vụ của khách hàng.

Ngân hàng cần xác định người đang thao tác có quyền ra lệnh hay không; không được coi việc đăng nhập thành công là bằng chứng duy nhất cho quyền định đoạt tiền. Với tài khoản đồng chủ sở hữu, tài khoản doanh nghiệp hoặc tài khoản có người đại diện, quy tắc ký có thể yêu cầu một chữ ký, hai chữ ký hoặc phê duyệt theo cấp số tiền.

### 2.2. Người thụ hưởng

Người thụ hưởng là cá nhân hoặc tổ chức được chỉ định nhận tiền. Thông tin người thụ hưởng có thể được nhập trực tiếp, chọn từ danh sách đã lưu hoặc xác định qua mã định danh do ngân hàng/kênh thanh toán cung cấp.

Ngân hàng cần xác định dữ liệu nào được dùng để định tuyến và dữ liệu nào được dùng để hiển thị hoặc kiểm tra tên người nhận. Tên hiển thị gần giống không đồng nghĩa tài khoản đích giống nhau. Khi dịch vụ xác minh người thụ hưởng trả về kết quả không khớp, ngân hàng phải áp dụng quy tắc cảnh báo, yêu cầu xác nhận hoặc từ chối đã công bố; không tự ý thay tài khoản đích.

Người thụ hưởng có thể nhận tiền tại cùng ngân hàng, tại ngân hàng khác hoặc qua một tổ chức cung cấp dịch vụ thanh toán. Việc ngân hàng gửi đã chấp nhận lệnh không có nghĩa người thụ hưởng đã được ghi có.

### 2.3. Ngân hàng phục vụ tài khoản nguồn (ngân hàng khởi tạo)

Đây là ngân hàng quản lý tài khoản bị trừ tiền. Ngân hàng khởi tạo chịu trách nhiệm kiểm tra lệnh trước khi đưa vào xử lý và quản lý việc ghi nợ tài khoản khách hàng.

Các kiểm tra chính gồm:

- Tài khoản tồn tại, đang hoạt động và được phép thực hiện loại giao dịch này.
- Người ra lệnh và chuỗi phê duyệt có quyền tương ứng với tài khoản, số tiền, loại tiền, kênh và thời điểm giao dịch.
- Số dư khả dụng đáp ứng số tiền chuyển, phí và các khoản phải giữ theo quy tắc sản phẩm.
- Hạn mức giao dịch đơn lẻ, hạn mức ngày, hạn mức theo kênh và hạn mức riêng của khách hàng chưa bị vượt.
- Thông tin người thụ hưởng và ngân hàng nhận đáp ứng quy tắc của kênh thanh toán.
- Các điều kiện kiểm soát bắt buộc khác của ngân hàng và sản phẩm đã được xử lý.

Sau khi chấp nhận lệnh, ngân hàng khởi tạo phải bảo đảm một lệnh hợp lệ không bị trừ tiền hai lần do gửi lại, timeout hoặc xử lý đồng thời. Ngân hàng cũng phải cung cấp trạng thái có thể tra cứu và bằng chứng hạch toán tương ứng. Nếu đã ghi nợ nhưng chưa xác định được kết quả liên ngân hàng, ngân hàng phải theo dõi nghĩa vụ đang treo và đối soát trước khi quyết định hoàn tiền hoặc gửi lại.

### 2.4. Ngân hàng trung gian hoặc ngân hàng đại lý

Ngân hàng trung gian có thể tham gia khi hai ngân hàng không có quan hệ thanh toán trực tiếp hoặc khi tuyến thanh toán yêu cầu đi qua ngân hàng đại lý. Bên này tiếp nhận, định tuyến, xử lý thông tin và thực hiện nghĩa vụ thanh toán theo thỏa thuận giữa các tổ chức.

Ngân hàng trung gian không mặc nhiên là chủ tài khoản nguồn hoặc người thụ hưởng. Việc một ngân hàng trung gian đã nhận thông điệp không chứng minh ngân hàng thụ hưởng đã nhận tiền. Hồ sơ giao dịch cần lưu dấu vết từng chặng, mã tham chiếu tương ứng và trạng thái xác nhận của từng bên.

### 2.5. Tổ chức vận hành hệ thống thanh toán hoặc bù trừ

Đơn vị vận hành hệ thống thanh toán cung cấp quy tắc kết nối, định dạng thông điệp, thời gian xử lý, cửa sổ thanh toán, tiêu chuẩn đối soát và cơ chế xử lý giao dịch lỗi. Tùy hệ thống, đơn vị vận hành có thể tiếp nhận lệnh, chuyển tiếp lệnh, tính toán nghĩa vụ bù trừ hoặc cung cấp bằng chứng quyết toán.

Trong thanh toán bù trừ ròng, các thành viên có thể gửi nhiều giao dịch trong một kỳ; hệ thống tính vị thế ròng phải trả hoặc phải nhận. Vì vậy, một giao dịch khách hàng không nhất thiết tương ứng với một lần chuyển tiền độc lập trên tài khoản thanh toán của ngân hàng tại ngân hàng trung ương. Trong thanh toán tức thời từng món, nghĩa vụ có thể được quyết toán riêng cho từng giao dịch. Quy tắc cụ thể phụ thuộc kênh thanh toán.

### 2.6. Ngân hàng thụ hưởng

Ngân hàng thụ hưởng quản lý tài khoản nhận tiền. Ngân hàng này kiểm tra thông tin định tuyến và điều kiện ghi có, nhận thông tin thanh toán, hạch toán tiền vào tài khoản khách hàng và trả trạng thái cho hệ thống liên quan.

Trách nhiệm chính gồm:

- Xác định đúng tài khoản đích và trạng thái tài khoản tại thời điểm nhận.
- Kiểm tra các điều kiện ghi có theo sản phẩm, quy định và kênh thanh toán.
- Ghi có đúng số tiền, loại tiền, ngày giá trị và nội dung được phép hiển thị.
- Trả xác nhận ghi có, từ chối hoặc thông tin cần xử lý tiếp theo theo giao thức của kênh.
- Xử lý khoản tiền đến không xác định được người nhận hoặc không thể ghi có theo quy trình tài khoản chờ xử lý.

Nếu tiền đã được quyết toán tới ngân hàng thụ hưởng nhưng không thể ghi có tài khoản khách hàng, khoản tiền phải được theo dõi theo cơ chế kế toán phù hợp và xử lý trả lại hoặc tra soát. Không được coi việc nhận được thông điệp là đã ghi có cho khách hàng.

### 2.7. Bộ phận vận hành, kiểm soát và phê duyệt của ngân hàng

Ở phía ngân hàng, nhân viên vận hành, kiểm soát viên, bộ phận quản lý thanh khoản và bộ phận tra soát có thể tham gia theo ngưỡng giá trị, loại giao dịch hoặc tình huống ngoại lệ.

- Người lập hồ sơ tạo hoặc nhập lệnh theo quyền được cấp.
- Người kiểm soát xác minh dữ liệu và chứng từ theo phạm vi kiểm soát.
- Người phê duyệt chấp thuận giao dịch vượt ngưỡng hoặc thuộc nhóm cần phê duyệt bổ sung.
- Bộ phận thanh toán theo dõi tuyến chuyển tiền, quyết toán và các khoản treo.
- Bộ phận kế toán/đối soát kiểm tra sự khớp nhau giữa sổ phụ, tài khoản khách hàng, tài khoản thanh toán và dữ liệu của hệ thống thanh toán.

Không phải giao dịch nào cũng cần nhân viên ngân hàng duyệt thủ công. Quyền phê duyệt có thể được thực thi tự động theo chính sách đã cấu hình. Dù tự động hay thủ công, hồ sơ vẫn phải thể hiện ai hoặc quy tắc nào đã phê duyệt, phạm vi quyền, thời điểm và phiên bản dữ liệu được duyệt.

## 3. Dòng tiền và bút toán qua từng mô hình giao dịch

### 3.1. Chuyển tiền giữa hai tài khoản cùng ngân hàng

Ngân hàng vừa quản lý tài khoản nguồn vừa quản lý tài khoản đích. Không phát sinh nghĩa vụ thanh toán với một ngân hàng khác. Ở mức sổ khách hàng, ngân hàng giảm tiền gửi của người chuyển và tăng tiền gửi của người nhận.

Ví dụ, khách hàng A chuyển 1.000.000 VND cho khách hàng B cùng ngân hàng:

| Hồ sơ | Tác động |
|---|---|
| Lệnh chuyển | Ghi nhận A là người trả, B là người nhận, số tiền 1.000.000 VND và mã lệnh duy nhất |
| Tài khoản A | Ghi nợ tiền gửi của A 1.000.000 VND khi giao dịch được hạch toán |
| Tài khoản B | Ghi có tiền gửi của B 1.000.000 VND theo cùng giao dịch hạch toán |
| Sổ kế toán ngân hàng | Giảm nghĩa vụ tiền gửi với A và tăng nghĩa vụ tiền gửi với B; tổng nghĩa vụ tiền gửi không đổi nếu không có phí |

Hai bút toán khách hàng phải được xử lý nhất quán theo quy tắc sản phẩm. Không được để A bị trừ tiền nhưng B không được ghi có mà giao dịch vẫn được báo hoàn tất. Nếu một bên lỗi trước khi hạch toán, lệnh phải bị từ chối hoặc tiếp tục ở trạng thái chờ theo quy tắc rõ ràng; nếu đã hạch toán một phía do sự cố, phải có bút toán sửa sai/đảo phù hợp và dấu vết kiểm toán.

### 3.2. Chuyển tiền sang ngân hàng khác

Giao dịch liên ngân hàng có ít nhất hai lớp dòng tiền:

1. Dòng tiền trên tài khoản khách hàng: ngân hàng khởi tạo ghi nợ người trả; ngân hàng thụ hưởng ghi có người nhận.
2. Nghĩa vụ giữa các ngân hàng: ngân hàng khởi tạo phải thanh toán cho ngân hàng thụ hưởng qua tài khoản thanh toán, hệ thống bù trừ hoặc ngân hàng đại lý.

Sơ đồ khái quát:

```mermaid
flowchart LR
    A[Khách hàng trả tiền] -->|Lệnh chuyển| O[Ngân hàng khởi tạo]
    O -->|Thông điệp thanh toán| C[Hệ thống thanh toán / bù trừ]
    C -->|Thông điệp và nghĩa vụ| R[Ngân hàng thụ hưởng]
    R -->|Ghi có| B[Khách hàng nhận tiền]
    O -->|Quyết toán nghĩa vụ| S[Tài khoản thanh toán của ngân hàng]
    S --> R
```

Sơ đồ thể hiện trách nhiệm nghiệp vụ, không khẳng định mọi kênh đều đi qua cùng một tuyến kỹ thuật. Với thanh toán bù trừ, việc quyết toán giữa các ngân hàng có thể diễn ra theo kỳ và theo vị thế ròng. Với thanh toán từng món, việc quyết toán có thể gắn trực tiếp với từng lệnh.

Ví dụ bút toán minh họa ở mức khái niệm, giả định không có phí và ngân hàng khởi tạo đã ghi nợ khách hàng:

| Bên ghi sổ | Bút toán minh họa | Ý nghĩa |
|---|---|---|
| Ngân hàng khởi tạo | Nợ khoản tiền gửi phải trả khách hàng; Có khoản phải trả thanh toán liên ngân hàng | Nghĩa vụ với khách hàng giảm, nghĩa vụ thanh toán với ngân hàng nhận tăng |
| Khi quyết toán | Nợ khoản phải trả thanh toán liên ngân hàng; Có tài sản tại tài khoản thanh toán | Nghĩa vụ liên ngân hàng được thanh toán bằng nguồn tiền của ngân hàng |
| Ngân hàng thụ hưởng khi nhận quyết toán | Nợ tài sản tại tài khoản thanh toán; Có khoản tiền gửi phải trả khách hàng | Ngân hàng nhận giá trị thanh toán và ghi tăng nghĩa vụ tiền gửi với người thụ hưởng |

Tên tài khoản kế toán và thời điểm ghi nhận thực tế phụ thuộc chế độ kế toán, hợp đồng tham gia hệ thống và thiết kế sản phẩm. Bảng trên giúp nhận diện bản chất tăng/giảm của tài sản và nợ phải trả, không thay thế sơ đồ tài khoản kế toán đã được ngân hàng phê duyệt.

### 3.3. Gửi tiền và rút tiền

Khi khách hàng nộp tiền mặt vào tài khoản, ngân hàng tăng tiền mặt/tài sản nhận giữ và tăng nghĩa vụ tiền gửi phải trả khách hàng. Khi khách hàng rút tiền mặt, nghĩa vụ tiền gửi giảm và tiền mặt của ngân hàng giảm.

| Nghiệp vụ | Tác động phía ngân hàng | Tác động tài khoản khách hàng |
|---|---|---|
| Nộp tiền mặt 5.000.000 VND | Tăng tài sản tiền mặt; tăng nợ phải trả tiền gửi | Số dư tiền gửi tăng 5.000.000 VND sau khi giao dịch được chấp nhận và hạch toán |
| Rút tiền mặt 2.000.000 VND | Giảm nợ phải trả tiền gửi; giảm tài sản tiền mặt | Số dư tiền gửi giảm 2.000.000 VND sau khi giao dịch được thực hiện |

Giao dịch tại quầy còn cần đối chiếu chứng từ, người nộp/rút, quyền giao dịch, quỹ tiền mặt và chênh lệch kiểm đếm. Nếu tiền đã nhận nhưng chưa xác định được tài khoản ghi có, phải quản lý theo hồ sơ tiền chờ xử lý; không tự chọn một tài khoản gần giống để ghi có.

### 3.4. Giải ngân và thu nợ tín dụng

Giải ngân làm phát sinh hoặc tăng khoản phải thu cho vay của ngân hàng. Nếu giải ngân vào tài khoản tiền gửi của chính khách hàng, ngân hàng thường ghi tăng khoản cho vay và tăng nghĩa vụ tiền gửi. Nếu giải ngân thẳng cho bên thụ hưởng, dòng tiền có thể đi qua tài khoản thanh toán hoặc kênh chuyển tiền.

Khi thu nợ từ tài khoản tiền gửi, ngân hàng giảm tiền gửi phải trả khách hàng và giảm dư nợ tương ứng theo thứ tự thu nợ đã thỏa thuận, chẳng hạn gốc, lãi, phí và khoản quá hạn. Không được gộp các thành phần này thành một số tiền thu nợ mà thiếu chi tiết phân bổ, vì chúng có thể chịu quy tắc tính lãi, miễn giảm và tất toán khác nhau.

Với cả giải ngân và thu nợ, hồ sơ phải liên kết khoản vay, lịch trả nợ, tài khoản thu/chi, quyết định phê duyệt, ngày giá trị và bút toán. Nếu thu nợ tự động được gửi lại sau timeout, phải xác định lần xử lý trước đã ghi nợ hay chưa trước khi phát sinh lần thu mới.

## 4. Số dư, khoản giữ tiền và hạn mức

### 4.1. Không đồng nhất số dư sổ cái với số dư khả dụng

Số dư sổ cái (book/ledger balance) là số tiền đã được ghi nhận trên sổ tài khoản theo quy tắc sản phẩm. Số dư khả dụng (available balance) là số tiền khách hàng được phép sử dụng tại thời điểm kiểm tra. Hai giá trị có thể khác nhau do khoản phong tỏa, tiền chờ xử lý, séc/ủy nhiệm thu chưa hoàn tất, hạn chế tài khoản hoặc hạn mức thấu chi được phép sử dụng.

Một cách diễn giải khái quát là:

```text
Số dư khả dụng
  = Số dư sổ cái
  - Khoản đang phong tỏa/đặt giữ
  - Khoản hạn chế sử dụng
  + Phần hạn mức tín dụng được phép sử dụng (nếu sản phẩm cho phép)
```

Đây là mô hình khái niệm; cách tính chính thức phải theo hợp đồng tài khoản và chính sách của từng sản phẩm. Không cộng hạn mức thấu chi nếu tài khoản không có quyền sử dụng hoặc hạn mức đã bị khóa.

Khi một lệnh chuyển tiền được chấp nhận nhưng chưa hạch toán, ngân hàng có thể đặt giữ số tiền để ngăn khách hàng sử dụng cùng một khoản tiền cho giao dịch khác. Khi lệnh hoàn tất, khoản giữ được chuyển thành bút toán ghi nợ. Khi lệnh bị từ chối hoặc hết hiệu lực theo quy tắc, khoản giữ phải được giải phóng. Tránh vừa giữ tiền vừa ghi nợ mà không giải phóng khoản giữ tương ứng, vì sẽ làm giảm số dư khả dụng hai lần.

### 4.2. Hạn mức gắn với chủ thể và loại giao dịch

Hạn mức có thể được xác định theo tài khoản, khách hàng, người dùng, nhóm người dùng, người thụ hưởng, kênh, loại tiền, loại giao dịch hoặc kỳ thời gian. Một lệnh có thể đồng thời chịu nhiều giới hạn; lệnh chỉ được chấp nhận nếu đáp ứng tất cả giới hạn áp dụng.

Ví dụ, lệnh 300.000.000 VND có thể nằm trong hạn mức ngày của doanh nghiệp nhưng vượt hạn mức của người lập lệnh. Khi đó, phải yêu cầu cấp phê duyệt phù hợp hoặc từ chối theo chính sách; không tự nâng hạn mức tài khoản để làm lệnh đi tiếp.

Hệ thống nghiệp vụ cần phân biệt:

- Hạn mức được kiểm tra nhưng chưa bị chiếm dụng: giao dịch chưa được chấp nhận.
- Hạn mức được đặt giữ: lệnh đã được tiếp nhận và đang chờ kết quả cuối cùng.
- Hạn mức đã tiêu thụ: giao dịch đã đạt trạng thái làm phát sinh tiêu thụ hạn mức theo chính sách.
- Hạn mức được hoàn lại: lệnh bị hủy, từ chối hoặc đảo theo trường hợp được quy định.

Một lệnh gửi lại không được tiêu thụ hạn mức lần thứ hai. Hai lệnh độc lập đã được chấp thuận là hai lần sử dụng hạn mức, kể cả khi có cùng người nhận và cùng số tiền.

### 4.3. Quyền phê duyệt phải gắn với dữ liệu được duyệt

Phê duyệt hợp lệ cần gắn với ít nhất mã lệnh, tài khoản nguồn, người thụ hưởng, số tiền, loại tiền, loại giao dịch, người phê duyệt và thời điểm. Nếu số tiền hoặc tài khoản thụ hưởng thay đổi sau khi duyệt, ngân hàng phải xác định phê duyệt cũ còn hiệu lực hay phải duyệt lại. Không dùng một phê duyệt chung để hợp thức hóa các lệnh khác nhau ngoài phạm vi được cấp.

Với giao dịch vượt ngưỡng, cần kiểm tra đủ số lượng và cấp người phê duyệt. Với giao dịch đã duyệt nhưng hết hiệu lực, thay đổi dữ liệu hoặc tài khoản bị khóa trước khi ghi nợ, ngân hàng phải áp dụng lại điều kiện chấp nhận tại thời điểm thực thi theo quy tắc đã công bố.

## 5. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Đây là điểm quan trọng khi xử lý chuyển tiền trực tuyến, giao dịch doanh nghiệp và các kênh có thể timeout. Hai yêu cầu có cùng tài khoản nguồn, tài khoản nhận và số tiền chưa đủ căn cứ để kết luận chúng là một lệnh trùng. Ngược lại, một lệnh được gửi lại do khách hàng không nhận được phản hồi vẫn phải được nhận diện là cùng một giao dịch.

### 5.1. Gửi lại cùng một lệnh

Một lần gửi lại được coi là cùng lệnh khi nó mang cùng định danh yêu cầu nghiệp vụ ổn định (ví dụ mã yêu cầu phía khách hàng hoặc khóa chống xử lý lặp) và cùng nội dung có ý nghĩa của lệnh. Ngân hàng cần tra cứu kết quả theo định danh này và trả lại trạng thái/kết quả của giao dịch đã tồn tại.

Ví dụ: doanh nghiệp gửi lệnh `PAY-20261215-0088` chuyển 2.500.000 VND từ tài khoản A sang tài khoản B. Kết nối bị timeout, ứng dụng gửi lại `PAY-20261215-0088` với cùng dữ liệu. Ngân hàng phải trả kết quả của lệnh cũ hoặc trạng thái đang xử lý. Không tạo thêm một giao dịch ghi nợ mới, không giữ thêm tiền và không tiêu thụ thêm hạn mức.

Nếu cùng định danh nhưng nội dung khác, chẳng hạn lần đầu chuyển 2.500.000 VND và lần sau chuyển 3.000.000 VND, ngân hàng phải từ chối yêu cầu xung đột hoặc đưa vào xử lý lỗi dữ liệu. Không được âm thầm sửa lệnh đã tiếp nhận thành số tiền mới.

### 5.2. Hai lệnh độc lập có nội dung giống nhau

Hai lệnh là độc lập khi chúng có hai định danh lệnh khác nhau, được lập như hai chỉ thị riêng, đáp ứng quyền và phê duyệt tương ứng. Cùng tài khoản nguồn, cùng người thụ hưởng, cùng số tiền và thời điểm gần nhau không tự biến chúng thành một lệnh.

Ví dụ: doanh nghiệp lập `PAY-0088` và `PAY-0089`, mỗi lệnh chuyển 2.500.000 VND từ tài khoản A sang tài khoản B. Cả hai có hồ sơ và phê duyệt hợp lệ. Nếu số dư khả dụng và hạn mức đáp ứng, ngân hàng phải xử lý hai lệnh và ghi nợ tổng cộng 5.000.000 VND. Tự động gộp hai lệnh chỉ vì thông tin giống nhau sẽ làm mất một chỉ thị hợp lệ.

### 5.3. Bảng quyết định nghiệp vụ

| Tình huống | Cách nhận diện | Tác động tiền và hạn mức |
|---|---|---|
| Cùng mã lệnh, cùng nội dung, gửi lại do timeout | Một giao dịch đã tồn tại; tra cứu theo mã lệnh/khóa chống lặp | Chỉ một lần giữ tiền, ghi nợ và tiêu thụ hạn mức |
| Cùng mã lệnh nhưng nội dung thay đổi | Yêu cầu xung đột với hồ sơ đã nhận | Từ chối hoặc báo lỗi xung đột; không ghi nợ theo nội dung mới |
| Hai mã lệnh khác nhau, mỗi lệnh có chỉ thị và phê duyệt riêng | Hai giao dịch độc lập | Mỗi lệnh kiểm tra số dư/hạn mức và được ghi nhận riêng nếu hợp lệ |
| Hai mã lệnh khác nhau nhưng khách hàng báo không chủ ý tạo lệnh thứ hai | Hai hồ sơ có vẻ độc lập; cần tra soát ý chí và bằng chứng phê duyệt | Không tự gộp sau khi đã xử lý; tra soát theo quy trình khiếu nại/hoàn trả |
| Không biết lệnh cũ đã ghi nợ hay chưa | Trạng thái chưa rõ, thiếu xác nhận có thẩm quyền | Tra cứu và đối soát lệnh cũ trước khi tạo lệnh mới hoặc hoàn tiền |

Khóa chống xử lý lặp phải ổn định qua các lần retry và được lưu đủ lâu để bao phủ khoảng thời gian khách hàng có thể gửi lại. Nếu hệ thống nhận được hai yêu cầu đồng thời cùng khóa, chỉ một yêu cầu được tạo giao dịch; yêu cầu còn lại phải nhận cùng mã giao dịch hoặc trạng thái đang xử lý. Việc kiểm tra phải được bảo vệ tại nơi ghi nhận giao dịch và bút toán, không chỉ ở giao diện.

Không dùng tổ hợp tài khoản, số tiền, người thụ hưởng và khoảng thời gian làm khóa duy nhất để tự động loại lệnh. Những thuộc tính đó hỗ trợ phát hiện dấu hiệu bất thường và cảnh báo tra soát, nhưng không thay thế định danh lệnh do khách hàng tạo.

## 6. Ngoại lệ và cách xử lý trách nhiệm

| Ngoại lệ | Bên cần xử lý trước | Quy tắc với dòng tiền |
|---|---|---|
| Tài khoản nguồn bị khóa hoặc không đủ số dư khả dụng | Ngân hàng khởi tạo | Từ chối trước khi ghi nợ; nếu đã đặt giữ thì giải phóng theo quy tắc |
| Vượt hạn mức hoặc thiếu phê duyệt | Ngân hàng khởi tạo và người có thẩm quyền của khách hàng | Không thực hiện ghi nợ; yêu cầu bổ sung phê duyệt hoặc từ chối |
| Sai thông tin ngân hàng nhận/tài khoản thụ hưởng | Ngân hàng khởi tạo, sau đó là ngân hàng nhận nếu đã chuyển đi | Dừng trước khi gửi nếu phát hiện; nếu đã gửi, tra soát hoặc xử lý trả lại theo trạng thái thực tế |
| Ngân hàng nhận từ chối ghi có | Ngân hàng thụ hưởng phản hồi; ngân hàng khởi tạo theo dõi hoàn trả | Theo dõi khoản phải thu hồi/hoàn trả; chỉ ghi có lại tài khoản nguồn khi có căn cứ và bút toán tương ứng |
| Timeout sau khi gửi thông điệp | Ngân hàng khởi tạo và đơn vị thanh toán liên quan | Đánh dấu chưa rõ kết quả; tra cứu theo mã tham chiếu, không tạo lệnh mới một cách mù quáng |
| Đã ghi nợ nhưng chưa có xác nhận quyết toán | Ngân hàng khởi tạo và bộ phận thanh toán/đối soát | Theo dõi khoản treo hoặc nghĩa vụ thanh toán; không tự động ghi nợ lần nữa hay hoàn tiền khi chưa xác định trạng thái |
| Đã quyết toán nhưng chưa ghi có người nhận | Ngân hàng thụ hưởng | Đối chiếu tài khoản đích; ghi có hoặc quản lý khoản tiền chờ xử lý/trả lại theo quy tắc |
| Ghi nợ/ghi có sai số tiền hoặc sai tài khoản | Ngân hàng gây ra sai lệch và các bên liên quan | Lập bút toán điều chỉnh/đảo có tham chiếu giao dịch gốc; giữ dấu vết kiểm toán |

Đảo giao dịch, hoàn tiền và trả lại tiền là các nghiệp vụ khác nhau. Đảo bút toán sửa một ghi nhận sai hoặc hủy hiệu lực kế toán của giao dịch gốc theo quy tắc. Hoàn tiền là một giao dịch mới đưa tiền trở lại người trả sau khi xác định đủ căn cứ. Trả lại tiền liên ngân hàng là quy trình phản hồi/hoàn trả theo quy tắc của kênh. Hồ sơ phải thể hiện loại nghiệp vụ, lý do, giao dịch gốc, số tiền, người phê duyệt và thời điểm; không xóa giao dịch gốc để che mất lịch sử.

## 7. Giao dịch chưa rõ kết quả và đối soát

### 7.1. Trạng thái “chưa rõ” là một trạng thái nghiệp vụ riêng

Timeout chỉ cho biết bên gửi chưa nhận được phản hồi trong thời gian chờ. Nó không chứng minh lệnh đã thất bại, cũng không chứng minh lệnh đã thành công. Thông điệp có thể đã đến hệ thống thanh toán nhưng phản hồi bị chậm hoặc thất lạc; ngân hàng nhận có thể đã ghi có dù ngân hàng gửi chưa nhận được xác nhận.

Vì vậy, cần phân biệt ít nhất các trạng thái nghiệp vụ sau (tên trạng thái có thể khác theo ngân hàng):

| Trạng thái | Ý nghĩa | Hành động nghiệp vụ |
|---|---|---|
| Khởi tạo | Khách hàng đang lập lệnh, chưa được ngân hàng chấp nhận | Chưa phát sinh bút toán chuyển tiền |
| Chờ phê duyệt | Thiếu một hoặc nhiều phê duyệt cần thiết | Chưa gửi thanh toán; giữ hiệu lực lệnh theo thời hạn đã quy định |
| Đã tiếp nhận | Ngân hàng xác nhận đã nhận lệnh hợp lệ về mặt đầu vào | Ghi nhận mã giao dịch; kiểm tra việc giữ tiền/tiêu thụ hạn mức theo chính sách |
| Đang xử lý/đã gửi | Lệnh đang được chuyển qua kênh thanh toán | Theo dõi mã tham chiếu và chờ phản hồi |
| Chưa rõ kết quả | Không đủ bằng chứng để kết luận thành công hay thất bại | Tra cứu, đối soát; không gửi lại như một lệnh mới |
| Đã quyết toán/hoàn tất | Có bằng chứng đủ thẩm quyền về kết quả thanh toán và các bút toán cần thiết | Đối chiếu số tiền, ngày giá trị và trạng thái ghi có |
| Bị từ chối | Có phản hồi từ chối hoặc kết luận thất bại theo quy tắc | Giải phóng khoản giữ; hoàn lại hạn mức nếu chính sách yêu cầu |
| Đã trả lại/đã đảo | Tiền được trả lại hoặc bút toán gốc được đảo theo nghiệp vụ riêng | Ghi nhận bút toán đối ứng, tham chiếu giao dịch gốc và lý do |

Một giao dịch có thể có trạng thái ở nhiều lớp: trạng thái lệnh khách hàng, trạng thái thông điệp thanh toán, trạng thái quyết toán liên ngân hàng và trạng thái bút toán tài khoản. Khi các lớp chưa đồng nhất, hồ sơ phải chỉ rõ trạng thái nào đang được hiển thị cho khách hàng và căn cứ của trạng thái đó.

### 7.2. Bằng chứng dùng để đối soát

Đối soát cần liên kết được cùng một giao dịch giữa hồ sơ khách hàng, sổ tài khoản, sổ kế toán ngân hàng, dữ liệu của hệ thống thanh toán và xác nhận từ ngân hàng nhận. Các trường thường cần gồm:

- Mã lệnh phía khách hàng và mã giao dịch nội bộ của ngân hàng.
- Mã tham chiếu xuyên suốt hoặc mã tham chiếu của từng chặng thanh toán.
- Tài khoản nguồn, tài khoản đích/định danh thụ hưởng, ngân hàng gửi và ngân hàng nhận.
- Số tiền, loại tiền, phí, ngày giao dịch và ngày giá trị.
- Thời điểm tiếp nhận, gửi, nhận phản hồi, quyết toán và ghi có.
- Trạng thái cùng mã phản hồi/lý do từ chối hoặc trả lại.
- Số bút toán, tài khoản kế toán liên quan, mã lô và dữ liệu sao kê/biên nhận đối tác.

Không dùng riêng tên người nhận hoặc số tiền để ghép giao dịch. Nếu thiếu mã tham chiếu chung, cần kết hợp nhiều thuộc tính và quy trình xác minh; các trường hợp không đủ căn cứ phải vào danh sách chờ tra soát thay vì tự động kết luận.

### 7.3. Các kết quả đối soát thường gặp

| Kết quả | Dấu hiệu | Cách xử lý |
|---|---|---|
| Khớp đầy đủ | Lệnh, bút toán và xác nhận thanh toán trùng mã, số tiền, loại tiền và ngày giá trị theo quy tắc | Chốt trạng thái hoàn tất và đóng mục đối soát |
| Ngân hàng gửi đã ghi nợ, chưa thấy quyết toán | Có bút toán khách hàng nhưng thiếu bằng chứng quyết toán | Tra cứu hệ thống thanh toán/ngân hàng trung gian; theo dõi khoản phải trả hoặc khoản treo |
| Đã quyết toán, thiếu bút toán ghi có người nhận | Có bằng chứng ngân hàng nhận đã nhận giá trị nhưng tài khoản thụ hưởng chưa được ghi có | Ngân hàng thụ hưởng điều tra và ghi có hoặc trả lại; duy trì liên kết giao dịch gốc |
| Có bút toán ghi nợ nhưng lệnh bị từ chối | Trạng thái lệnh và sổ khách hàng mâu thuẫn | Kiểm tra thời điểm, lập bút toán điều chỉnh/hoàn tiền có phê duyệt và lưu nguyên nhân |
| Trùng giao dịch | Hai bút toán hoặc hai thông điệp có cùng định danh lệnh | Xác định bút toán nào là hợp lệ; xử lý phần trùng bằng nghiệp vụ đảo/hoàn có tham chiếu |
| Sai số tiền, loại tiền hoặc người thụ hưởng | Các nguồn dữ liệu không khớp thuộc tính trọng yếu | Đưa vào tra soát; không tự động sửa dữ liệu gốc hoặc ghi có bù khi chưa có căn cứ |
| Không tìm thấy giao dịch tương ứng | Có bản ghi ở một bên nhưng không tìm được ở bên còn lại | Yêu cầu tra cứu theo mã tham chiếu, lưu thời hạn phản hồi và người chịu trách nhiệm |

Đối soát cuối ngày cần xác định các khoản chưa khớp, giá trị tiền, tuổi khoản treo, chủ sở hữu xử lý và hạn chót. Các khoản chưa rõ kết quả không được biến mất khỏi báo cáo chỉ vì hết ngày làm việc. Chúng phải được chuyển tiếp sang kỳ sau cho đến khi có kết luận và bút toán xử lý.

## 8. Yêu cầu khi tải giao dịch cao

Tải cao làm tăng khả năng nhiều lệnh cùng lúc cạnh tranh một số dư, nhiều lần retry, phản hồi chậm và chênh lệch thời điểm giữa các hệ thống. Yêu cầu nghiệp vụ cần đo được trên toàn hành trình, đặc biệt ở thời điểm nhận lệnh, giữ tiền, ghi sổ và xác nhận kết quả.

### 8.1. Độ trễ phải gắn với từng mốc nghiệp vụ

Không dùng một chỉ tiêu “thời gian xử lý giao dịch” duy nhất cho mọi giai đoạn. Cần thống nhất tối thiểu:

- Thời gian từ khi khách hàng gửi lệnh đến khi ngân hàng trả xác nhận tiếp nhận hoặc từ chối.
- Thời gian từ khi tiếp nhận đến khi hoàn tất kiểm tra quyền, số dư, hạn mức và phê duyệt.
- Thời gian từ khi gửi lệnh đến khi nhận phản hồi từ kênh thanh toán.
- Thời gian từ khi quyết toán đến khi tài khoản người nhận được ghi có.
- Thời gian tối đa một giao dịch được ở trạng thái chưa rõ trước khi chuyển sang tra soát hoặc quy trình xử lý tiếp.

Chỉ tiêu cần được xác định theo kênh và loại giao dịch, ví dụ thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout và thời gian khôi phục trạng thái. Không đặt một con số chung khi chưa có cam kết sản phẩm và năng lực của kênh thanh toán. Phản hồi “đã tiếp nhận” phải được phân biệt rõ với “đã hoàn tất” để khách hàng không hiểu nhầm.

### 8.2. Số dư phải đúng khi có giao dịch đồng thời

Giả sử tài khoản A có 5.000.000 VND khả dụng và đồng thời nhận hai lệnh độc lập, mỗi lệnh 4.000.000 VND. Nếu cả hai cùng đọc số dư cũ trước khi ghi nhận, ngân hàng có thể chấp nhận tổng số tiền 8.000.000 VND dù tài khoản chỉ có 5.000.000 VND. Quy tắc nghiệp vụ phải bảo đảm kiểm tra và giữ tiền/ghi nợ có hiệu lực như một quyết định nhất quán trên tài khoản.

Tiêu chí cần đạt:

- Tổng tiền được giữ và ghi nợ cho các lệnh đã chấp nhận không vượt số dư khả dụng cộng phần hạn mức được phép sử dụng.
- Hai yêu cầu đồng thời trên cùng một tài khoản được xét theo một thứ tự xác định hoặc cơ chế bảo đảm tương đương; không cùng sử dụng một phần số dư.
- Một mã lệnh chỉ tạo một giao dịch và một lần tác động số dư, kể cả khi yêu cầu được gửi đồng thời từ nhiều phiên.
- Hai mã lệnh độc lập vẫn được xét riêng; nếu cả hai hợp lệ và đủ tiền thì cả hai được xử lý.
- Bút toán tài khoản khách hàng, khoản giữ tiền, hạn mức và sổ kế toán liên quan phải khớp sau khi giao dịch hoàn tất hoặc được điều chỉnh.

### 8.3. Không hy sinh tính đúng để trả kết quả nhanh

Khi ngân hàng chưa có kết quả cuối cùng từ kênh thanh toán, có thể trả trạng thái đang xử lý trong thời hạn phản hồi của kênh. Hệ thống phải giữ nguyên mã giao dịch để khách hàng tra cứu, tránh khuyến khích tạo lệnh mới. Nếu chính sách giữ tiền có thời hạn, việc hết hạn giữ phải đi kèm kiểm tra trạng thái từ nguồn có thẩm quyền; không giải phóng tiền chỉ vì bộ đếm thời gian đã hết trong khi lệnh có thể đã được quyết toán.

Khi lượng giao dịch tăng đột biến, ngân hàng cần theo dõi tỷ lệ lệnh chờ, tỷ lệ timeout, số dư tài khoản thanh toán, số khoản treo và tuổi khoản chưa đối soát. Các ngưỡng cảnh báo phải gắn với người/bộ phận chịu trách nhiệm xử lý và hành động cụ thể, chẳng hạn tăng cường tra cứu, chuyển lô sang xử lý thủ công hoặc tạm dừng nhận lệnh theo chính sách.

## 9. Hồ sơ giao dịch cần đủ để truy vết trách nhiệm

Một hồ sơ chuyển tiền cần giúp trả lời được ai đã yêu cầu, ai đã phê duyệt, ngân hàng đã kiểm tra gì, tiền thay đổi ở đâu và bằng chứng nào xác nhận kết quả. Các nhóm dữ liệu cốt lõi gồm:

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Định danh | Mã lệnh khách hàng, mã giao dịch ngân hàng, mã tham chiếu thanh toán, mã giao dịch gốc nếu là hoàn/đảo |
| Chủ thể | Chủ tài khoản, người lập lệnh, người phê duyệt, người thụ hưởng, ngân hàng khởi tạo, trung gian và ngân hàng thụ hưởng |
| Chỉ thị | Tài khoản nguồn/đích, số tiền, loại tiền, nội dung, phí, ngày yêu cầu và ngày giá trị |
| Quyền và kiểm soát | Phương thức xác thực, quyền tài khoản, cấp phê duyệt, hạn mức áp dụng, kết quả kiểm tra và phiên bản dữ liệu được duyệt |
| Dòng tiền | Số dư trước/sau, số tiền giữ, thời điểm giữ/giải phóng, số tiền ghi nợ/ghi có và số dư sau hạch toán |
| Kế toán | Mã bút toán, tài khoản nợ/có, ngày hạch toán, tài khoản trung gian/treo và mã lô |
| Xử lý liên ngân hàng | Tuyến thanh toán, mã thông điệp, phản hồi, trạng thái quyết toán và chứng từ/sao kê liên quan |
| Ngoại lệ | Mã lỗi, lý do, người xử lý, phê duyệt điều chỉnh, bút toán đảo/hoàn và kết quả tra soát |

Hồ sơ phải giữ được lịch sử thay đổi trạng thái. Không ghi đè trạng thái cũ khiến không thể biết giao dịch từng ở trạng thái nào. Mỗi lần sửa, hủy, hoàn hoặc đảo cần có thời điểm, người thực hiện hoặc quy tắc tự động, lý do và liên kết tới giao dịch gốc.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để xác nhận quy tắc dòng tiền và trách nhiệm giữa các bên. Giá trị ngưỡng thời gian, hạn mức và thời gian lưu khóa chống lặp cần được điền theo cam kết của sản phẩm/kênh thanh toán.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-TXN-01 | Người không có quyền lập lệnh cố chuyển tiền từ tài khoản doanh nghiệp | Lệnh bị từ chối; không ghi nợ, không giữ tiền và lưu lý do kiểm soát |
| BANK-TXN-02 | Lệnh cần hai cấp phê duyệt nhưng mới có một cấp | Lệnh ở trạng thái chờ phê duyệt hoặc bị từ chối theo chính sách; chưa gửi thanh toán và chưa ghi nợ |
| BANK-TXN-03 | Lệnh hợp lệ chuyển tiền nội bộ cùng ngân hàng | Tài khoản nguồn bị ghi nợ và tài khoản đích được ghi có đúng số tiền; trạng thái hoàn tất chỉ trả khi bút toán cần thiết đã được xác nhận |
| BANK-TXN-04 | Lệnh chuyển liên ngân hàng đã gửi nhưng chưa nhận xác nhận | Giao dịch hiển thị trạng thái đang xử lý/chưa rõ; có mã tham chiếu tra cứu; không tạo lệnh mới khi khách hàng retry cùng mã |
| BANK-TXN-05 | Khách hàng gửi lại cùng mã lệnh và cùng nội dung sau timeout | Trả về cùng giao dịch hoặc trạng thái hiện tại; số tiền giữ, ghi nợ và hạn mức chỉ bị tác động một lần |
| BANK-TXN-06 | Cùng mã lệnh nhưng số tiền hoặc người thụ hưởng thay đổi | Báo xung đột định danh; không thay đổi hồ sơ cũ và không ghi nợ theo dữ liệu mới |
| BANK-TXN-07 | Hai mã lệnh khác nhau, cùng tài khoản nguồn, người nhận và số tiền, đều được phê duyệt | Xử lý như hai lệnh riêng; nếu đủ số dư/hạn mức thì ghi nợ hai lần đúng tổng số tiền |
| BANK-TXN-08 | Hai lệnh độc lập đồng thời cạnh tranh số dư không đủ cho cả hai | Chỉ chấp nhận số lệnh mà tổng tiền giữ/ghi nợ nằm trong số dư khả dụng và hạn mức; không để số dư khả dụng âm trái quy tắc |
| BANK-TXN-09 | Lệnh bị từ chối sau khi đã đặt giữ tiền | Khoản giữ được giải phóng đúng một lần; số dư khả dụng và hạn mức được cập nhật theo chính sách |
| BANK-TXN-10 | Ngân hàng nhận từ chối sau khi ngân hàng gửi đã ghi nợ | Có hồ sơ từ chối và tham chiếu giao dịch gốc; khoản tiền được hoàn/đảo bằng bút toán hợp lệ, không xóa lịch sử |
| BANK-TXN-11 | Đã quyết toán nhưng thiếu bút toán ghi có người thụ hưởng | Giao dịch được đưa vào danh sách đối soát; ngân hàng thụ hưởng ghi có hoặc trả lại theo quy tắc; không tạo khoản ghi có trùng |
| BANK-TXN-12 | Đối soát cuối ngày có khoản chưa rõ kết quả | Khoản treo được liệt kê với số tiền, tuổi khoản, mã tham chiếu, đơn vị phụ trách và trạng thái xử lý tiếp theo |
| BANK-TXN-13 | Giao dịch chạy ở tải đỉnh đã thống nhất | Độ trễ theo các mốc tiếp nhận/xử lý/hoàn tất nằm trong ngưỡng đã phê duyệt; tỷ lệ lỗi và timeout được đo riêng |
| BANK-TXN-14 | Tra cứu một giao dịch đã hoàn tất, bị từ chối, hoàn hoặc đảo | Trả đúng trạng thái và lịch sử; số dư, bút toán, hạn mức và tham chiếu giao dịch gốc khớp |

### Ví dụ kiểm tra tổng hợp

Tài khoản A có số dư sổ cái 7.000.000 VND, không có khoản hạn chế và không có thấu chi. Khách hàng gửi lệnh `PAY-01` chuyển 2.500.000 VND cho B. Sau đó ứng dụng gửi lại `PAY-01` vì chưa nhận được phản hồi. Cuối cùng, người dùng chủ động lập thêm lệnh mới `PAY-02`, cùng chuyển 2.500.000 VND cho B và hoàn tất phê duyệt.

Kết quả cần quan sát:

1. `PAY-01` chỉ được giữ/ghi nợ 2.500.000 VND một lần dù được gửi hai lần.
2. `PAY-02` là lệnh độc lập nên được kiểm tra số dư và hạn mức như một giao dịch mới.
3. Nếu cả hai lệnh hợp lệ, tổng tiền bị ghi nợ là 5.000.000 VND; số dư sổ cái còn 2.000.000 VND sau khi cả hai hoàn tất, giả định không có phí.
4. Nếu `PAY-01` còn chưa rõ kết quả, lần gửi lại cùng mã phải trả trạng thái của `PAY-01`; không được tạo lần ghi nợ thứ hai. `PAY-02` vẫn phải được xét như lệnh độc lập theo số dư khả dụng thực tế và chính sách giữ tiền.
5. Nếu chỉ một lệnh đã quyết toán, báo cáo đối soát phải thể hiện rõ lệnh còn lại đang chờ ở chặng nào và ai chịu trách nhiệm xác minh.

Khi nghiệm thu, cần đối chiếu đồng thời hồ sơ hai lệnh, lịch sử phê duyệt, số dư trước/sau, khoản giữ tiền, hạn mức đã dùng, bút toán và xác nhận từ kênh thanh toán. Chỉ kiểm tra thông báo trên giao diện là chưa đủ để kết luận dòng tiền đúng.
