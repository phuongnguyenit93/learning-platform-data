# Tách lượt khám tạo nhầm mà đã có chỉ định hoặc khoản thu

> **Trọng tâm bài học:** Sau khi tách, phải trả lời được từng dịch vụ thuộc lần tiếp nhận nào, do ai xác nhận, chứng từ nào đã thu, bên nào còn phải chịu và hệ thống nguồn nào đã ghi nhận. **Nguyên tắc cốt lõi:** Xác minh và duyệt ranh giới lượt trước khi điều chỉnh; bảo toàn bản nguồn, phiên bản kết quả và chứng từ gốc, rồi đối soát từng dịch vụ và từng bên chi trả thay vì chỉ nhìn tổng tiền.

## Mục tiêu học tập

- Phân biệt tách lượt ghi gộp hai lần tiếp nhận với xử lý lịch hẹn trùng, lượt trùng và hồ sơ người bệnh trùng qua bằng chứng vận hành.
- Lập bảng quyết định theo mã chỉ định, kết quả, dòng phí và khoản thu, kèm nguồn xác nhận, trạng thái và người có quyền duyệt.
- Kiểm chứng phương án tham chiếu kết quả đã phát hành mà không sao chép, ghi đè hoặc làm tăng số lần thực hiện.
- Tính phí ròng, phần từng bên chịu, tiền thực giữ và số phải/đã hoàn ở hai mốc đối soát riêng biệt.
- Thiết kế điều kiện nghiệm thu cho trạng thái thay đổi, xác nhận nguồn chưa đủ, gửi lại thông báo và truy cập bị từ chối theo vai trò.

## 1. Bài toán cần giải quyết

Một nhân viên phát hiện lượt `LK-A` đang chứa chỉ định và khoản thu của hai lần tiếp nhận thực sự khác nhau. Cách xử lý vội là tạo `LK-B`, chuyển vài dòng dịch vụ sang đó rồi xóa dấu vết cũ. Sau thao tác ấy, màn hình có thể trông đúng nhưng hệ thống thực hiện dịch vụ vẫn nhận mã cũ, phiếu thu không còn khớp, kết quả bị hiển thị hai lần hoặc hồ sơ bảo hiểm bị gửi trùng.

**Tách lượt có kiểm soát** là xác lập lại ranh giới nghiệp vụ của các lần tiếp nhận trên cơ sở bằng chứng, quyết định có thẩm quyền và bảng ánh xạ trước–sau. Việc này phải bảo toàn lịch sử chỉ định, chứng từ và nguồn gốc kết quả; đồng thời đối soát riêng dịch vụ, công nợ và tiền đã nhận. Tạo lượt mới chỉ là một bước trong quy trình.

Bài chỉ phân tích vận hành với dữ liệu giả lập; không quyết định chẩn đoán, điều trị, sửa/xóa nội dung kết quả lâm sàng hay chuyển tiền thật.

Kiến thức phân tích nghiệp vụ nền tảng không được lặp lại ở đây. Người học tập trung vào những ràng buộc riêng của lượt khám đã phát sinh chỉ định, kết quả hoặc viện phí.

## 2. Phân biệt đúng đối tượng trước khi đề nghị tách

| Đối tượng | Câu hỏi nghiệp vụ | Khi xử lý lượt tạo nhầm |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào? | Giữ nguyên định danh đã xác minh; không tạo thêm hồ sơ người bệnh chỉ để có lượt mới |
| Lịch hẹn | Đã dự kiến tiếp nhận khi nào, ở đâu? | Là bằng chứng dự kiến; không tự chứng minh người bệnh đã đến hoặc đã sử dụng dịch vụ |
| Lượt khám/lượt tiếp nhận | Tương tác thực tế nào đang được ghi nhận? | Là ranh giới đang cần xác lập lại theo chính sách của cơ sở |
| Chỉ định dịch vụ | Ai yêu cầu dịch vụ nào, trong ngữ cảnh nào? | Có mã, trạng thái và đơn vị chịu trách nhiệm riêng; không sao chép để tạo thêm yêu cầu thực hiện |
| Kết quả | Sản phẩm do đơn vị nào phát hành, dựa trên yêu cầu nào? | Giữ mã, phiên bản và nguồn; xem qua tham chiếu được phép, không chép sang một kết quả mới |
| Dòng tính phí | Dịch vụ nào làm phát sinh nghĩa vụ thanh toán? | Phải ánh xạ tới đúng nguồn; không suy ra đã thu tiền chỉ vì đã có phí |
| Phiếu thu, khoản thanh toán | Đã thực nhận bao nhiêu, từ ai, qua kênh nào? | Giữ chứng từ gốc và lịch sử phân bổ; tách lượt không tạo thêm tiền thu |
| Hồ sơ yêu cầu bên chi trả thanh toán | Đã gửi những dòng nào, bên chi trả xác nhận đến đâu? | Theo dõi phiên bản và xác nhận; không coi tổng dự kiến là tiền đã nhận |

Hai lịch hẹn cùng giờ có thể là đặt trùng cho **một** lần đến. Ngược lại, một hồ sơ người bệnh có thể có nhiều lượt hợp lệ. Không lấy số lịch hẹn, số phòng khám hay số hóa đơn làm công thức xác định số lượt cần tách.

### 2.1. Phân loại yêu cầu để không xử lý sai bài toán

| Phát hiện | Hướng xử lý ban đầu |
|---|---|
| Hai lịch hẹn nhưng chỉ có một lần tiếp nhận | Xác minh lịch hẹn trùng; chưa đủ căn cứ tách lượt |
| Một lượt đang ghi gộp hai lần tiếp nhận khác nhau | Xem xét tách sau khi xác minh ranh giới và toàn bộ đối tượng phụ thuộc |
| Một lần tiếp nhận bị tạo hai lượt độc lập | Là bài toán lượt trùng, cần xác định lượt duy trì và xử lý dữ liệu trùng; không tạo lượt thứ ba |
| Chỉ sai đơn vị phụ trách hoặc thuộc một chuỗi bàn giao hợp lệ | Xem quy tắc chuyển đơn vị/quan hệ lượt, không mặc định tách |
| Hai người bị ghi chung dưới một định danh | Dừng quy trình tách thông thường, chuyển quy trình xác minh danh tính và an toàn dữ liệu; không kéo kết quả từ người này sang người khác |
| Hai hồ sơ có vẻ thuộc cùng một người | Là bài toán hồ sơ trùng; gộp định danh cần phê duyệt riêng, không được ngầm thực hiện trong yêu cầu tách lượt |

Ranh giới lượt phụ thuộc mô hình vận hành đã được cơ sở phê duyệt. Khác ngày là dấu hiệu cần kiểm tra, không phải quy tắc phổ quát; cùng ngày cũng không chứng minh chỉ có một lượt.

## 3. Những nguyên tắc không được phá vỡ

1. **Không xóa lượt gốc để làm sạch màn hình.** Giữ mã và lịch sử; trạng thái sau xử lý phải phản ánh lượt thật hay bản ghi tạo sai. Nếu một phần `LK-A` là lượt hợp lệ thì không đánh dấu toàn bộ lượt ấy là tạo nhầm.
2. **Mỗi đối tượng phụ thuộc phải có một quyết định rõ ràng.** Giữ, phân loại lại, tham chiếu, đề nghị hủy hay chờ xác minh đều cần người chịu trách nhiệm. Không có nhóm “chuyển tất cả phần còn lại”.
3. **Tách hành chính không sinh thêm dịch vụ.** Một dịch vụ đã thực hiện không trở thành hai lần thực hiện khi xuất hiện ở hai màn hình.
4. **Không sửa/xóa kết quả lâm sàng trong thao tác tách.** Mã kết quả, phiên bản, người phát hành và thời điểm phát hành được bảo toàn. Nếu phát hiện sai nội dung hoặc nghi sai người, mở quy trình chuyên trách; không tự đính chính bằng thao tác đổi lượt.
5. **Không coi điều chỉnh phân bổ là hoàn tiền.** Phân bổ lại khoản đã thu giữa các lượt không làm thay đổi tiền mặt/ngân hàng. Hoàn tiền là nghiệp vụ độc lập, có phê duyệt và chứng từ riêng.
6. **Quyền lợi bên chi trả phải được xác nhận lại khi cần.** Tách không tự động làm tăng hạn mức, sinh thêm phí theo lượt hoặc chuyển phần bị từ chối cho người bệnh.
7. **Bằng chứng và quyền phê duyệt đi trước thao tác.** Nhân viên đề xuất không được tự xác nhận toàn bộ dịch vụ và tài chính nếu vai trò không cho phép.
8. **Chỉ đóng hồ sơ tách khi các nguồn liên quan đã đối soát.** Một màn hình báo thành công không chứng minh hệ thống thực hiện dịch vụ, kế toán, cổng người bệnh và hồ sơ bên chi trả đều đã cập nhật đúng.

Các nguyên tắc này là thiết kế kiểm soát của bài học. Khi áp dụng thực tế, phải cụ thể hóa bằng chính sách cơ sở, khả năng hệ thống nguồn và quy trình chứng từ hiện hành.

## 4. Hồ sơ đề nghị tách và điểm dừng ban đầu

Một hồ sơ đề nghị, ví dụ `TACH-010`, cần đủ thông tin để người khác kiểm tra lại mà không dựa vào trí nhớ của người thao tác:

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Căn cứ | Lý do, người phát hiện, thời điểm phát hiện; mã bằng chứng tiếp nhận và lịch hẹn liên quan |
| Nhận diện | Mã người bệnh đã xác minh; mã lượt gốc, lượt đích nếu đã tồn tại; cơ sở và đơn vị phụ trách |
| Ranh giới đề xuất | Phần nào của lượt gốc được giữ, phần nào thuộc lần tiếp nhận khác; thời điểm thực tế và thời điểm nhập bổ sung được ghi riêng |
| Đối tượng ảnh hưởng | Từng chỉ định, kết quả, dòng phí, khoản phân bổ, phiếu thu, khoản hoàn và hồ sơ bên chi trả |
| Nguồn và trạng thái | Hệ thống sở hữu, mã tại nguồn, phiên bản/trạng thái chụp lúc rà soát; có đối tượng đang được thực hiện hay không |
| Quyết định | Hành động đề xuất, căn cứ xác định, người có quyền duyệt từng nhóm và điều kiện cần bổ sung |
| Theo dõi | Mã thông báo tích hợp, xác nhận tiếp nhận/xử lý, chênh lệch và người xử lý chênh lệch |

Cần dừng đề xuất hoặc giữ ở trạng thái chờ xác minh khi có một trong các dấu hiệu:

- Chưa chắc danh tính hoặc chưa chứng minh có hai lần tiếp nhận thực sự.
- Không xác định được chỉ định nào tạo ra kết quả hoặc dòng phí nào đã được thu.
- Một hệ thống nguồn không cho biết dịch vụ đã bắt đầu hay chưa.
- Kết quả được gán nghi sai người, có nội dung cần chuyên môn xem xét, hoặc đã phát hành ra ngoài nhưng chưa kiểm kê được nơi nhận.
- Hồ sơ bên chi trả đã gửi nhưng thiếu mã giao dịch, phiên bản hoặc phản hồi.
- Cùng một lượt đang được một hồ sơ tách khác xử lý.

Không tự điền dữ liệu còn thiếu bằng giờ hẹn, tên gần giống hay tổng tiền khớp nhau. Đủ tiền không chứng minh đúng người hoặc đúng lần tiếp nhận.

## 5. Phân công theo nguồn nghiệp vụ

| Vai trò | Có thể thực hiện trong phạm vi được giao | Không được tự quyết |
|---|---|---|
| Nhân viên tiếp nhận | Mở đề nghị, xác minh bằng chứng đến, lập ranh giới lượt dự kiến | Tự hủy chỉ định, sửa kết quả, thay đổi quyền lợi hoặc hoàn tiền |
| Người quản lý vận hành có thẩm quyền | Duyệt ranh giới lượt và việc tạo/duy trì lượt đích | Quyết định thay chủ sở hữu chuyên môn hay kế toán |
| Chủ sở hữu chỉ định/đơn vị thực hiện | Xác nhận trạng thái thật, nguồn gốc và xử lý hành chính được phép của từng yêu cầu | Phát sinh lần thực hiện mới chỉ để thuận tiện tách dữ liệu |
| Đơn vị quản lý/phát hành kết quả | Xác nhận chuỗi chỉ định–kết quả và cách tham chiếu an toàn | Dùng hồ sơ tách để bỏ qua quy trình đính chính chuyên trách |
| Thu ngân/kế toán theo phân quyền | Đối soát chứng từ, đề xuất/ghi nhận điều chỉnh phân bổ, hoàn hoặc công nợ theo quy trình | Xóa phiếu thu, ghi giảm tiền đã thu bằng cách sửa trực tiếp số tiền gốc |
| Bộ phận quyền lợi/bên chi trả | Xác minh phân chia nghĩa vụ và trạng thái hồ sơ thanh toán | Mặc định phần từ chối là người bệnh phải trả |
| Quản trị dữ liệu/tích hợp | Thực hiện phương án đã duyệt, theo dõi lỗi và phản hồi từng nguồn | Dùng quyền kỹ thuật thay quyền phê duyệt nghiệp vụ |
| Kiểm soát độc lập | Kiểm tra đối chiếu trước–sau và quyết định đóng theo thẩm quyền | Bỏ qua chênh lệch vì giao diện đã hiển thị đủ hai lượt |

Cơ sở nhỏ có thể kiêm nhiệm nhưng vẫn phải ghi rõ người đề xuất, người duyệt và biện pháp kiểm tra độc lập phù hợp. Không thiết kế nút “quản trị viên sửa tất cả” như một giải pháp nghiệp vụ.

Quyền đọc cũng cần giới hạn. Tiếp nhận cần biết mã và trạng thái đủ để xử lý, không mặc định được mở toàn bộ nội dung kết quả. Thu ngân cần phí, người chi trả và chứng từ, không cần diễn giải lâm sàng. Lượt đích cùng người bệnh không tự tạo quyền cho mọi nhân viên ở đơn vị đích đọc dữ liệu nguồn.

## 6. Quy trình tách có kiểm soát

```mermaid
flowchart TD
    A[Phát hiện lượt có dữ liệu lẫn] --> B[Mở hồ sơ đề nghị và kiểm kê nguồn]
    B --> C{Đủ căn cứ danh tính và ranh giới lượt?}
    C -- Không --> D[Chờ xác minh hoặc chuyển quy trình phù hợp]
    C -- Có --> E[Chốt phạm vi kiểm soát và lập bảng trước sau]
    E --> F[Chủ nguồn xác nhận dịch vụ kết quả tài chính]
    F --> G{Đủ phê duyệt và trạng thái còn phù hợp?}
    G -- Không --> H[Bổ sung hoặc lập lại phương án]
    G -- Có --> I[Tạo hoặc xác nhận lượt đích]
    I --> J[Thực hiện điều chỉnh hành chính đã duyệt]
    J --> K[Đối soát từng nguồn và quyền truy cập]
    K --> L{Không còn chênh lệch?}
    L -- Không --> M[Giữ hồ sơ mở và xử lý ngoại lệ]
    M --> K
    L -- Có --> N[Kiểm tra độc lập và đóng hồ sơ tách]
```

### Bước 1. Xác minh và giới hạn phạm vi tác động

Đối chiếu bằng chứng tiếp nhận, đơn vị và thời điểm thực tế. Xác minh lượt đích có tồn tại hợp lệ hay chưa để tránh tạo thêm lượt trùng. Việc tạo lượt hồi cứu phải giữ ngày nhập thực tế, lý do và bằng chứng; không sửa thời điểm nhập thành ngày người bệnh đến.

Sau đó xác định những thao tác dễ làm sai thêm dữ liệu, chẳng hạn thu tiếp một dòng đang tranh chấp hoặc gửi hồ sơ bên chi trả lần nữa. Có thể tạm giữ các thao tác này trong phạm vi đối tượng liên quan theo chính sách. Không dùng khóa hành chính để chặn việc cung cấp dịch vụ cần thiết; đơn vị phụ trách phải có cách bàn giao an toàn khi vận hành vẫn tiếp diễn.

### Bước 2. Kiểm kê theo mã nguồn, không chỉ theo màn hình tổng hợp

Lấy danh sách đối tượng tại từng nguồn sở hữu: tiếp nhận, yêu cầu dịch vụ, đơn vị thực hiện, quản lý kết quả, viện phí và bên chi trả. Với mỗi mã phải ghi trạng thái tại thời điểm đối chiếu.

Ví dụ màn hình lượt ghi “chưa thực hiện” nhưng đơn vị thực hiện xác nhận “đã bắt đầu” thì không áp dụng phương án dành cho chỉ định còn chờ. Hồ sơ chuyển sang xác minh chênh lệch trạng thái, không chọn trạng thái thuận tiện hơn.

### Bước 3. Lập phương án cho từng đối tượng

Bảng điều chỉnh phải chỉ rõ `mã nguồn → liên kết đang ghi → ngữ cảnh đúng → hành động → người duyệt`. Có thể cùng lúc giữ một dịch vụ ở lượt gốc, phân loại một dịch vụ về lượt đích và đề nghị hủy một dòng tạo nhầm. Không cần mọi dòng có cùng cách xử lý.

Tách biệt **ngữ cảnh hành chính được xác nhận** với **bản ghi gốc đang lưu ở nguồn**. Nếu nguồn không hỗ trợ thay đổi liên kết an toàn, giữ bản gốc và dùng bảng ánh xạ được duyệt để truy xuất/đối soát. Không giả vờ nguồn đã đổi chỉ vì báo cáo trung tâm đã phân loại lại.

### Bước 4. Duyệt trước khi thực hiện

Người duyệt xem cả ảnh hưởng tài chính và các đối tượng đã phát hành. Phê duyệt phải gắn với đúng phiên bản phương án. Nếu có chỉ định mới, khoản thu mới hoặc kết quả mới sau khi duyệt, đánh giá lại phần bị ảnh hưởng; không lấy chữ ký cũ áp cho dữ liệu mới.

### Bước 5. Thực hiện và ghi nhận xác nhận của nguồn

Tạo hoặc xác nhận lượt đích theo phương án. Thực hiện các thay đổi hành chính được phép tại hệ thống sở hữu. Giữ tham chiếu tới hồ sơ đề nghị, người thao tác và giá trị trước–sau. Các thông báo sang hệ thống khác cần mã để nhận diện lần gửi và tránh xử lý hai lần.

Không tạo bản sao chỉ định ở lượt đích trong khi chỉ định nguồn còn có thể được thực hiện. Nếu nguồn chỉ hỗ trợ hủy–lập lại đối với yêu cầu chưa bắt đầu, cần quy trình riêng do chủ nguồn duyệt, xác nhận yêu cầu cũ không còn khả năng thực hiện và giữ quan hệ thay thế. Không áp dụng cách này cho một dịch vụ đã hoàn thành chỉ nhằm chuyển dữ liệu.

### Bước 6. Đối soát và đóng

Đối chiếu danh sách đối tượng, giá trị tiền, trạng thái hồ sơ bên chi trả và quyền xem ở các hệ thống tiêu thụ. Kiểm tra kết quả vẫn truy được từ mã cũ và không xuất hiện như một kết quả mới. Chỉ đóng sau khi người kiểm tra độc lập chấp nhận bằng chứng.

“Đã gửi thông báo”, “đã nhận thông báo” và “đã xử lý đúng ở nguồn đích” là ba trạng thái khác nhau. Nếu một nguồn chưa xác nhận thì hồ sơ tách vẫn mở; phải nêu rõ nguồn nào, đối tượng nào và ai tiếp tục xử lý.

## 7. Quyết định theo trạng thái chỉ định và kết quả

| Tình trạng | Phương án cần phân tích | Bằng chứng cần giữ |
|---|---|---|
| Chỉ định chưa bắt đầu, không thu tiền | Chỉnh ngữ cảnh hành chính nếu nguồn hỗ trợ và được duyệt; nếu không, quy trình thay thế có kiểm soát | Mã cũ/mới nếu có, xác nhận không thực hiện trùng, người duyệt |
| Chỉ định chưa bắt đầu nhưng đã thu | Xử lý ngữ cảnh và phân bổ khoản thu cùng nhau; chỉ hoàn nếu có căn cứ hủy/giảm nghĩa vụ riêng | Dòng phí, phân bổ gốc, điều chỉnh, trạng thái hủy và chứng từ hoàn nếu có |
| Đang thực hiện | Giữ định danh phục vụ công việc đang diễn ra; chủ nguồn đánh giá cách bàn giao an toàn | Trạng thái tại nguồn, đơn vị đang giữ việc, mốc xác nhận và ngoại lệ |
| Đã hoàn thành, chưa phát hành kết quả | Xác nhận nguồn gốc trước khi định tuyến phát hành; không tạo lần thực hiện thứ hai | Mã chỉ định, mã thực hiện, ngữ cảnh được xác nhận, người duyệt phát hành |
| Đã phát hành kết quả | Bảo toàn bản gốc, phiên bản và chuỗi nguồn; cho phép tham chiếu có nhãn từ lượt đúng theo quyền | Mã và phiên bản kết quả, liên kết nguồn, căn cứ ánh xạ, nơi đã nhận |
| Nghi sai người hoặc sai nội dung kết quả | Tách khỏi luồng chỉnh hành chính thông thường, chuyển chủ sở hữu xử lý theo quy trình chuyên trách | Hồ sơ ngoại lệ, người nhận xử lý và biện pháp kiểm soát truy cập/phát hành |
| Đã có chứng từ/hồ sơ bên chi trả được chốt | Phê duyệt riêng phương án điều chỉnh/phiên bản chứng từ hoặc hồ sơ, theo chính sách áp dụng | Số gốc, số điều chỉnh/thay thế, trạng thái phản hồi và đối soát |

Một kết quả được tham chiếu từ `LK-B` vẫn có thể giữ bản gốc ghi nhận `LK-A`. Giao diện phải ghi rõ quan hệ điều chỉnh hành chính và đường dẫn nguồn, không hiển thị như hai lần phát hành. Bài không thực hiện việc sửa trường lượt trong bản kết quả gốc. Nếu cơ sở cần điều chỉnh siêu dữ liệu tại nguồn, đó là quy trình riêng có thẩm quyền, phiên bản và kiểm chứng; không suy từ quyền tách lượt ra quyền sửa kết quả.

Ngày kết quả phát hành có thể muộn hơn ngày thực hiện. Không chuyển kết quả sang lượt có ngày gần ngày phát hành nhất. Quan hệ với chỉ định và bằng chứng nguồn mới là căn cứ đối chiếu.

## 8. Tách dòng phí, phân bổ tiền và hoàn tiền

Có ba sổ nhìn khác nhau cần đối chiếu:

- **Nghĩa vụ:** dịch vụ nào được tính phí, bao nhiêu và bên nào chịu.
- **Chứng từ tiền:** khoản đã thực nhận, khoản đã thực hoàn, bên trả/nhận và kênh tiền.
- **Phân bổ:** khoản tiền nào đang được dùng để thanh toán nghĩa vụ nào.

Tách lượt thường làm thay đổi cách phân loại hoặc phân bổ, không nhất thiết đổi tổng nghĩa vụ hay tiền thu. Không tạo phiếu thu mới cho `LK-B` chỉ vì khoản thu gốc mang mã `LK-A`.

### 8.1. Các trường hợp phải tách riêng

| Tình huống | Hướng đối soát |
|---|---|
| Dịch vụ giữ nguyên, chỉ khác lượt đúng | Đối chiếu phân bổ hành chính, giữ chứng từ thu gốc và tổng tiền thực nhận |
| Dịch vụ tạo nhầm, chưa thực hiện, đã thu | Xác nhận hủy/giảm nghĩa vụ tại nguồn; xác định có số phải hoàn, duyệt và ghi chứng từ hoàn riêng |
| Đã hủy dịch vụ nhưng chưa hoàn | Phân biệt số phải hoàn với số đã hoàn; không giảm tiền thực giữ trước xác nhận hoàn |
| Một khoản thu trả cho nhiều dịch vụ | Phân bổ theo dòng đã xác minh; không dời cả khoản thu nếu chỉ một số dòng thuộc lượt đích |
| Có tiền đặt trước chưa phân bổ | Giữ thành số dư chưa phân bổ, không đưa vào doanh thu từng lượt chỉ để khớp tổng |
| Đổi ngữ cảnh làm thay đổi quyền lợi | Tách phần đã xác nhận, phần chờ và phần tranh chấp; không tự đẩy chênh lệch sang người bệnh |
| Hóa đơn/chứng từ cần điều chỉnh | Giữ số gốc, quan hệ điều chỉnh và trạng thái phát hành; bộ phận có thẩm quyền áp dụng quy trình chứng từ phù hợp |

Các phép kiểm tra nên bắt đầu từ từng mã dịch vụ và chứng từ, rồi mới tổng hợp:

```text
Phí ròng = tổng phí còn hiệu lực sau các điều chỉnh đã duyệt
Phí ròng = phần người bệnh chịu + phần bên chi trả chịu
           (chỉ dùng đẳng thức phân chia khi hai phần đã được xác nhận đủ)
Tiền thực giữ = tiền đã nhận - tiền đã hoàn thực tế
Tiền thực giữ = tiền phân bổ cho nghĩa vụ còn hiệu lực
                + tiền đang phải hoàn + tiền dư/chưa phân bổ
```

Các phương trình trên dùng phạm vi khoản thu đang xét, không thay thế toàn bộ sổ kế toán của cơ sở. Nếu còn quyền lợi chờ xác minh, bảng đối soát phải có cột riêng, không ép vào hai phần đã xác nhận. Không bù chênh lệch giữa hai người hoặc hai bên chi trả chỉ vì tổng cộng bằng nhau.

## 9. Ví dụ hoàn chỉnh: hai lần tiếp nhận bị ghi chung

### 9.1. Dữ kiện và giả định

Tất cả mã, số tiền và trạng thái trong ca đều là dữ liệu học tập. Người bệnh giả lập `NB-F010` có hai lần tiếp nhận thực tế ở ngày `D` và `D+1`, được xác nhận bằng hai bản ghi tiếp nhận `TN-A`, `TN-B` và hai lịch hẹn `LH-A`, `LH-B`. Cơ sở giả lập quy định đây là hai lượt độc lập. Nhân viên đã dùng lại `LK-A` của ngày `D` cho lần đến ngày `D+1`.

Đã xác minh đây là cùng một người; không gộp hồ sơ người bệnh. Hồ sơ đề nghị là `TACH-010`. `LK-B` chưa tồn tại và chỉ được tạo sau khi duyệt ranh giới. Bảng giá không đổi giữa hai ngày; việc tách không tự sinh thêm phí tiếp nhận. Các phần người bệnh/bên chi trả trong bảng đã được bộ phận quyền lợi xác nhận theo thỏa thuận **giả lập** của ca, không phải tỷ lệ bảo hiểm áp dụng ngoài đời.

Đơn vị: **đồng**, không có giảm giá/thuế bổ sung trong bài.

| Dòng nguồn | Lần tiếp nhận đúng | Trạng thái đã xác minh | Phí trước điều chỉnh | Người bệnh chịu | Bên chi trả chịu |
|---|---|---|---:|---:|---:|
| `CD-A` | Ngày D, `LK-A` | Đã hoàn thành; kết quả `KQ-A/v1` đã phát hành | 300.000 | 100.000 | 200.000 |
| `CD-B` | Ngày D+1, dự kiến `LK-B` | Đã hoàn thành; kết quả `KQ-B/v1` đã phát hành, bản nguồn đang ghi `LK-A` | 500.000 | 100.000 | 400.000 |
| `CD-C` | Tạo nhầm trong lần nhập ngày D+1 | Chưa bắt đầu; chủ nguồn đã xác nhận là dòng tạo nhầm và chấp thuận hủy theo quy trình | 200.000 | 200.000 | 0 |
| `CD-D` | Ngày D+1, dự kiến `LK-B` | Chưa bắt đầu, yêu cầu hợp lệ còn hiệu lực | 400.000 | 400.000 | 0 |
| **Tổng trước điều chỉnh** | | | **1.400.000** | **800.000** | **600.000** |

`PT-01` là phiếu thu gốc người bệnh trả **800.000**, đã đối chiếu thực nhận. Phân bổ gốc lần lượt là `CD-A: 100.000`, `CD-B: 100.000`, `CD-C: 200.000`, `CD-D: 400.000`. Bên chi trả chưa chuyển tiền, chưa gửi hồ sơ yêu cầu thanh toán; **600.000** là khoản phải thu đã được xác nhận trong giả định. Không có tiền đặt trước khác, không có chứng từ điều chỉnh trước đó.

### 9.2. Phương án được duyệt

| Đối tượng | Quyết định hành chính | Dấu vết không được mất |
|---|---|---|
| `NB-F010` | Giữ định danh hiện có | Bằng chứng đã xác minh cùng một người |
| `LK-A` | Giữ là lượt hợp lệ ngày D; loại các dòng không thuộc ngày D khỏi phạm vi tính gộp hiện hành | Mã lượt và lịch sử trước khi điều chỉnh |
| `LK-B` | Tạo là lượt ngày D+1 theo bằng chứng, ghi riêng ngày tạo hồi cứu | `TN-B`, `LH-B`, người duyệt và `TACH-010` |
| `CD-A`, `KQ-A/v1` | Giữ nguyên tại nguồn và ngữ cảnh ngày D | Chuỗi chỉ định–kết quả và mã nguồn |
| `CD-B`, `KQ-B/v1` | Ghi bảng ánh xạ ngữ cảnh hành chính đúng sang `LK-B`; không sao chép hay sửa bản kết quả nguồn | Bản gốc vẫn truy được; từ `LK-B` xem tham chiếu có nhãn, theo quyền; một lần thực hiện |
| `CD-C` | Hủy tại nguồn sau phê duyệt; điều chỉnh giảm nghĩa vụ 200.000; mở nghiệp vụ phải hoàn riêng | Mã dòng cũ, xác nhận chưa thực hiện, quyết định hủy và điều chỉnh tài chính |
| `CD-D` | Phân loại về `LK-B` theo liên kết điều chỉnh được nguồn hỗ trợ; giữ một yêu cầu hiệu lực | Xác nhận đơn vị thực hiện thấy đúng ngữ cảnh, không nhận thêm bản sao |
| `PT-01` | Giữ phiếu thu gốc 800.000 và phân bổ gốc; bổ sung lịch sử điều chỉnh phân bổ | Không đổi số phiếu, không tạo thu lần hai cho `LK-B` |
| Nghĩa vụ bên chi trả | Phân loại 200.000 cho `LK-A`, 400.000 cho `LK-B`; xác nhận chưa có hồ sơ gửi trùng | Nguồn xác nhận quyền lợi và trạng thái chưa nhận tiền |

Đây là phương án của ca vì hệ thống giả lập hỗ trợ bảng ánh xạ hành chính mà không sửa kết quả nguồn. Nếu hệ thống không phân biệt được ngữ cảnh nguồn với ngữ cảnh điều chỉnh, phải giữ hồ sơ mở để thiết kế phương án được duyệt; không ghi rằng đã tách hoàn tất.

### 9.3. Đối soát tiền qua hai mốc

Sau khi nguồn xác nhận hủy `CD-C`, phí còn hiệu lực là:

| Lượt đúng | Dòng còn hiệu lực | Phí ròng | Người bệnh chịu | Bên chi trả chịu |
|---|---|---:|---:|---:|
| `LK-A` | `CD-A` | 300.000 | 100.000 | 200.000 |
| `LK-B` | `CD-B`, `CD-D` | 900.000 | 500.000 | 400.000 |
| **Tổng** | | **1.200.000** | **600.000** | **600.000** |

**Mốc 1, đã hủy nhưng chưa hoàn:** tiền thực giữ vẫn là **800.000**, trong đó **600.000** phân bổ cho nghĩa vụ còn hiệu lực và **200.000** phải hoàn. Không ghi tiền thực giữ thành 600.000 chỉ vì đã có yêu cầu hoàn.

**Mốc 2, giả định sổ mô phỏng đã có xác nhận hoàn:** chứng từ hoàn giả lập `HT-01` tham chiếu `PT-01`, `CD-C` và `TACH-010`, số tiền **200.000**. Không có giao dịch tiền thật được thực hiện trong bài.

```text
Phí ròng                     = 1.400.000 - 200.000 = 1.200.000
Phần người bệnh chịu         =   800.000 - 200.000 =   600.000
Phần bên chi trả chịu        =   600.000 -       0 =   600.000
Tiền đã nhận từ người bệnh   =   800.000
Tiền đã hoàn trong sổ mô phỏng=   200.000
Tiền thực giữ sau hoàn       =   600.000
Phân bổ còn hiệu lực         =   100.000 cho LK-A + 500.000 cho LK-B
Công nợ người bệnh           =         0
Công nợ bên chi trả          =   600.000, chưa nhận tiền
Kiểm tra                     =   600.000 thực giữ + 600.000 phải thu
                              = 1.200.000 phí ròng
```

Giảm 200.000 ở ca này đến từ **hủy dòng tạo nhầm**, không phải bản thân việc tách lượt. Nếu không có dòng bị hủy và không có điều chỉnh quyền lợi, tổng phí và tiền thực nhận phải được bảo toàn khi phân loại lại.

### 9.4. Các điểm cần kiểm chứng trước khi chấp nhận ca

- `LK-A` và `LK-B` mỗi lượt có đúng bằng chứng tiếp nhận; không tạo thêm một hồ sơ người bệnh hoặc một lượt thứ ba.
- `CD-A`, `CD-B`, `CD-D` mỗi mã chỉ có một nghĩa vụ đang tính trong phạm vi ca; `CD-C` không còn khả năng được thực hiện hoặc bị thu tiếp.
- `KQ-A/v1`, `KQ-B/v1` vẫn là hai bản kết quả nguồn ban đầu; không phát sinh `KQ-B` mới do sao chép. Người có quyền từ lượt đích truy được nguồn và lý do ánh xạ.
- Phiếu `PT-01` vẫn là 800.000; mốc đã hoàn chỉ được dùng khi có `HT-01` xác nhận trong sổ mô phỏng.
- Tổng phí 1.200.000 không bị cộng thêm 500.000 do `CD-B` còn hiển thị trong lịch sử `LK-A`.
- Bên chi trả chưa được báo là đã thanh toán. Nếu sau này gửi hồ sơ, các dòng nguồn không xuất hiện trong hai yêu cầu cùng hiệu lực.
- Các kiểm tra quyền đọc bị từ chối đúng đối với vai trò không được xem kết quả; màn hình thu ngân không tự mở thêm nội dung lâm sàng.

### 9.5. Vì sao chọn thiết kế này?

1. **Tách bảng ánh xạ khỏi bản kết quả nguồn:** `KQ-B/v1` không bị đổi thành một kết quả mới của `LK-B`. Cách này giữ được bằng chứng nguồn từng ghi `LK-A`, đồng thời giúp người có quyền tìm đúng ngữ cảnh hiện hành qua `TACH-010`; chỉ sửa màn hình mà thiếu bảng ánh xạ sẽ không đủ cho kiểm toán.
2. **Duyệt theo đối tượng và phiên bản:** chủ nguồn xác nhận `CD-C` chưa bắt đầu mới có thể hủy, trong khi `CD-B` đã hoàn thành cần bảo toàn chuỗi nguồn. Một quyền “chuyển lượt” chung không thể thay hai quyết định có hậu quả khác nhau này.
3. **Tách nghĩa vụ, phân bổ và dòng tiền:** hủy `CD-C` làm phí giảm 200.000, nhưng chỉ `HT-01` đã xác nhận mới làm tiền thực giữ giảm. Giữ `PT-01` 800.000 cùng lịch sử điều chỉnh giúp giải thích được cả trước lẫn sau hoàn mà không ghi đè chứng từ.
4. **Đóng theo bằng chứng liên nguồn và quyền đọc:** xác nhận của tiếp nhận không chứng minh đơn vị thực hiện đã nhận `CD-D`; cùng người bệnh không chứng minh thu ngân được xem `KQ-B/v1`. Vì vậy kiểm tra hoàn tất phải bao gồm cả phản hồi nghiệp vụ của nguồn và thử truy cập được phép/bị từ chối.

### 9.6. Bộ tiêu chí nghiệm thu của sản phẩm mẫu

Các dòng sau là đầu ra BA cho đúng ca `TACH-010`, không phải lệnh thao tác trên hệ thống thật.

| Mã | Given — điều kiện đầu vào | When — sự kiện kiểm chứng | Then — kết quả chấp nhận được |
|---|---|---|---|
| AC-01 | Cùng `NB-F010`; `TN-A`, `TN-B` và ranh giới hai lượt đã được duyệt; chưa có `LK-B` | Tạo lượt đích theo `TACH-010` | Có đúng một `LK-B`, giữ `LK-A` hợp lệ; ghi ngày tiếp nhận và ngày nhập hồi cứu riêng, không tạo hồ sơ người bệnh mới |
| AC-02 | Nguồn xác nhận `CD-B` tạo ra `KQ-B/v1`; ánh xạ sang `LK-B` đã được duyệt | Vai trò có quyền xem kết quả mở tham chiếu từ `LK-B` | Truy được đúng `KQ-B/v1`, nguồn và lý do ánh xạ; bản gốc vẫn truy được từ lịch sử `LK-A`; không có lần thực hiện hoặc bản phát hành thứ hai |
| AC-03 | Thu ngân chỉ có quyền tài chính, không có quyền nội dung kết quả | Thu ngân thử mở nội dung `KQ-B/v1` qua lượt mới | Bị từ chối ở nơi cung cấp dữ liệu, không lộ nội dung qua màn hình hoặc bản xuất; sự kiện được lưu theo chính sách; vẫn xem được phần tài chính được cấp |
| AC-04 | Chủ nguồn đã xác nhận hủy `CD-C`; chưa có xác nhận `HT-01` | Đối soát ở mốc 1 | Phí 1.200.000 = người bệnh 600.000 + bên chi trả 600.000; `PT-01` vẫn 800.000; thực giữ 800.000 = phân bổ 600.000 + phải hoàn 200.000 |
| AC-05 | `HT-01` 200.000 đã được xác nhận trong sổ mô phỏng, tham chiếu đúng `PT-01` và `CD-C` | Đối soát ở mốc 2 | Thực giữ 600.000; phân bổ 100.000 cho `LK-A`, 500.000 cho `LK-B`; người bệnh không còn nợ; bên chi trả còn phải trả 600.000 và chưa trả; không sửa phiếu gốc |
| AC-06 | Phương án dựa trên `CD-D` chưa bắt đầu nhưng nguồn vừa báo đang thực hiện | Thực hiện kiểm tra trước khi áp phương án | Dừng áp phần phương án đã hết điều kiện; ghi trạng thái mới và xin đánh giá lại từ chủ nguồn, không hủy–tạo bản sao để ép khớp |
| AC-07 | Tiếp nhận đã có `LK-B`, tài chính đã đúng; đơn vị thực hiện chưa xác nhận xử lý ánh xạ `CD-D` | Người kiểm tra yêu cầu đóng `TACH-010` | Giữ hồ sơ mở và nêu đúng đối tượng/nguồn còn chờ; đối chiếu mã thông báo cũ trước khi xử lý lại phần chưa xong, không tạo thêm lượt hoặc khoản thu |

**Đầu ra kết thúc nhánh thành công:** giả định ca đã qua mốc 2, tất cả chủ nguồn đã xác nhận phương án ở mục 9.2, kiểm tra quyền đạt AC-02/03 và kiểm soát độc lập xác nhận không còn chênh lệch. Biên bản `TACH-010` ghi hai lượt hợp lệ, ánh xạ theo mã nguồn, hai bản kết quả gốc `KQ-A/v1` và `KQ-B/v1`, `PT-01` 800.000, `HT-01` 200.000, phí ròng 1.200.000 và phải thu bên chi trả 600.000; kèm người duyệt, người kiểm tra và tham chiếu xác nhận nguồn. Khi đó mới đóng **hồ sơ điều chỉnh**. `CD-D` vẫn là yêu cầu hợp lệ chưa bắt đầu trong nhánh này; đóng hồ sơ tách không có nghĩa đã thực hiện `CD-D` hoặc đóng lượt `LK-B`.

**Nhánh ngoại lệ:** nếu nguồn không hỗ trợ ánh xạ an toàn hoặc chưa xác nhận xử lý, không tạo biên bản đóng như trên. Giữ nguyên bản nguồn, ghi phần đã hoàn tất và phần còn chờ cùng người phụ trách; quay lại duyệt phương án thích hợp. Tổng tiền khớp không được dùng để bỏ qua điều kiện này.

## 10. Ngoại lệ thường gặp và cách giữ quy trình an toàn

### 10.1. Trạng thái thay đổi sau lúc duyệt

Trong lúc chờ tách, `CD-D` chuyển từ chờ sang đang thực hiện. Phương án đã duyệt cho yêu cầu chưa bắt đầu không còn đủ điều kiện. Ghi nhận phiên bản mới, mời chủ nguồn đánh giá lại phần `CD-D`, giữ các phần chưa được phép ở trạng thái chờ. Không tự hủy rồi tạo lại để khớp phương án cũ.

### 10.2. Chỉ một số hệ thống ghi nhận thành công

Tiếp nhận đã có `LK-B`, kế toán đã phân bổ đúng nhưng đơn vị thực hiện chưa nhận ánh xạ `CD-D`. Hồ sơ phải ghi rõ “đã điều chỉnh tiếp nhận và tài chính, chưa xác nhận ở nguồn thực hiện”. Không gửi lại toàn bộ quy trình một cách mù quáng vì có thể tạo lượt hoặc chứng từ lần hai. Kiểm tra kết quả lần gửi trước bằng mã hồ sơ/mã thông báo, chỉ xử lý lại phần chưa hoàn tất.

### 10.3. Kết quả đến bằng mã lượt cũ

Một thông báo kết quả muộn tham chiếu `LK-A`. Không bỏ thông báo, không tự chuyển theo ngày phát hành và không nhân bản kết quả. Đối chiếu mã chỉ định nguồn với bảng ánh xạ đã duyệt. Nếu khớp thì hiển thị ngữ cảnh điều chỉnh theo quyền; nếu không khớp thì đưa vào hàng chờ xác minh với đơn vị nguồn.

### 10.4. Hồ sơ bên chi trả đã gửi

Không áp dụng giả định “chưa gửi” của ca mẫu. Lập danh sách mã dòng đã gửi, phiên bản hồ sơ và phản hồi. Bộ phận quyền lợi quyết định có cần điều chỉnh, rút hoặc thay thế theo kênh được phép; chờ xác nhận trước khi coi bản cũ hết hiệu lực. Không gửi thêm cả bộ dưới `LK-B` khi bản `LK-A` vẫn có thể được xử lý.

### 10.5. Người bệnh đã được cấp chứng từ hoặc xem kết quả

Kiểm kê nơi đã phát hành/công bố, trạng thái và phiên bản. Nếu cần thông báo thay đổi hành chính, nội dung và người nhận phải được duyệt, dùng kênh được phép, không kèm thừa thông tin lâm sàng. Hồ sơ tách phải theo dõi việc sửa hiển thị tại cổng và quyền truy cập; không coi bản đã tải trước đó là tự biến mất.

### 10.6. Phát hiện quyết định tách sai sau khi đã thực hiện

Mở hồ sơ sửa sai tham chiếu hồ sơ cũ, kiểm kê trạng thái hiện tại và lấy phê duyệt mới. Đối với khoản phân bổ/chứng từ đã ghi nhận, dùng điều chỉnh tiếp theo có liên kết; không xóa lịch sử để “quay về trước”. Với kết quả, tiếp tục bảo toàn bản nguồn và chuyển chủ sở hữu nếu cần xử lý chuyên trách. Tên nút “hoàn tác” không có nghĩa mọi nghiệp vụ có thể đảo ngược tự động.

## 11. Lưu vết và báo cáo sau tách

### 11.1. Hai chiều truy vết bắt buộc

**Từ lượt cũ:** `LK-A → TACH-010 → từng quyết định theo mã nguồn → LK-B/ngữ cảnh đúng → người duyệt và xác nhận nguồn`.

**Từ lượt mới:** `LK-B → bằng chứng tiếp nhận → bảng ánh xạ → chỉ định/kết quả/chứng từ gốc → lịch sử phân bổ và ngoại lệ`.

Nhật ký tối thiểu cần có người/ứng dụng thực hiện, vai trò, thời điểm, mục đích, đối tượng và phiên bản, giá trị hành chính trước–sau, quyết định phê duyệt, kết quả thao tác, xác nhận từng nguồn. Bảo vệ nhật ký khỏi sửa/xóa bởi người đang xử lý vụ việc; quyền đọc nhật ký cũng phải giới hạn.

Không chép nội dung lâm sàng hoặc dữ liệu thanh toán nhạy cảm vào nhật ký chung chỉ để chứng minh có thao tác. Mã nguồn, tham chiếu phiên bản và quyền truy xuất phù hợp thường hữu ích hơn bản sao không kiểm soát.

### 11.2. Báo cáo phải nói rõ đang đếm gì

- Báo cáo lượt: phân biệt hai lần tiếp nhận hợp lệ với một hồ sơ điều chỉnh; `TACH-010` không phải lượt khám.
- Báo cáo dịch vụ: đếm mã thực hiện nguồn, không đếm số lần một kết quả được mở qua tham chiếu.
- Báo cáo viện phí hiện hành: dùng phân loại và điều chỉnh có hiệu lực, không cộng dòng nguồn lịch sử lần thứ hai.
- Báo cáo thu tiền theo ngày: phản ánh ngày nhận/hoàn thực tế, không dời ngày thu của `PT-01` sang ngày tạo `LK-B`.
- Báo cáo theo lịch sử: phân biệt “hệ thống biết gì tại thời điểm đó” với “ngữ cảnh đã được xác nhận lại hiện nay”. Không âm thầm làm báo cáo quá khứ đổi số mà thiếu lý do.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chuyển tất cả đối tượng con bằng một thao tác | Bỏ qua trạng thái, nguồn và quyền duyệt khác nhau; có thể xử lý chỉ định đang thực hiện như chỉ định chờ | Lập bảng quyết định từng mã và chủ sở hữu; ví dụ `CD-B` tham chiếu, `CD-C` chỉ hủy sau xác nhận nguồn |
| Dùng ngày phát hành kết quả để chọn lượt | Không phản ánh chắc chắn lần tiếp nhận liên quan, làm gán sai ngữ cảnh kết quả đến muộn | Đối chiếu chuỗi chỉ định–thực hiện–kết quả và bằng chứng nguồn; không chuyển `KQ-B/v1` chỉ vì ngày phát hành gần một lượt khác |
| Sửa số tiền phiếu thu gốc sau hoàn | Mất chứng cứ đã nhận bao nhiêu, lẫn giảm nghĩa vụ với tiền đã ra | Giữ `PT-01` 800.000; ghi hoàn 200.000 bằng `HT-01` đã xác nhận và lịch sử phân bổ, không sửa phiếu thành 600.000 |
| Tạo phiếu thu thứ hai ở lượt đích | Làm tăng tiền nhận trên sổ dù không có tiền mới | Tham chiếu khoản thu nguồn và điều chỉnh phân bổ có duyệt; `LK-B` nhận phân bổ 500.000, không ghi một lần thu 500.000 mới |
| Đánh dấu toàn bộ lượt gốc là tạo nhầm | Làm mất hiệu lực phần tiếp nhận có thật, kéo sai báo cáo lượt và dịch vụ | Giữ `LK-A` hợp lệ cho ngày D; chỉ điều chỉnh những mã thuộc ngày D+1, chọn trạng thái theo bản chất từng lượt |
| Sao chép chỉ định hoặc kết quả sang lượt mới | Có thể tạo thực hiện, phát hành hoặc tính phí trùng và mở rộng quyền xem ngoài ý định | Giữ định danh nguồn, dùng tham chiếu/ánh xạ có nhãn; thử quyền từ lượt đích và xác minh chỉ một yêu cầu còn khả năng thực hiện |
| Tổng tiền khớp nên bỏ qua từng dòng | Sai người chi trả vẫn có thể bù trừ thành tổng đúng, làm phát sinh đòi tiền sai bên | Đối soát từng dịch vụ, chứng từ và bên chi trả rồi mới cộng; kiểm cả 100.000/200.000 ở `LK-A` và 500.000/400.000 ở `LK-B` |
| Kết thúc ngay khi gửi thông báo | Chưa biết nguồn đích đã xử lý đúng; gửi lại toàn bộ có thể nhân đôi dữ liệu | Phân biệt gửi/nhận/xử lý; tra mã thông báo và dữ liệu nguồn, giữ hồ sơ mở cho tới khi đủ xác nhận, chỉ xử lý lại phần chưa hoàn tất |
| Tách lượt để hưởng thêm quyền lợi | Thay ranh giới vận hành bằng mục tiêu thanh toán, có thể gửi cùng dịch vụ trong hai hồ sơ đang hiệu lực | Căn cứ tiếp nhận độc lập, thẩm định quyền lợi riêng, lưu phê duyệt và kiểm mã dòng đã gửi; không thêm phí hoặc quyền lợi chỉ vì có `LK-B` |

## 13. Gợi ý đối chiếu với chuẩn trao đổi dữ liệu

Phần này giúp đọc tài liệu tích hợp, không phải hướng dẫn dùng một trường dữ liệu để tự động tách lượt:

- **HL7 FHIR R4 Encounter** mô tả tương tác của người bệnh với đơn vị cung cấp dịch vụ. Trạng thái hiện tại và lịch sử trạng thái có vai trò riêng; `partOf` biểu diễn quan hệ một lượt là phần của lượt khác. Không coi `partOf` là trường chuẩn dành cho “tách do tạo nhầm”, cũng không tự gán mọi lượt nguồn thành `cancelled` hoặc `entered-in-error`. Quyết định phải đúng ý nghĩa bản ghi. [Encounter R4: định nghĩa](https://hl7.org/fhir/R4/encounter-definitions.html)
- **ServiceRequest.encounter** cung cấp ngữ cảnh của yêu cầu dịch vụ. Vì đây là liên kết ngữ cảnh, không được suy rằng đổi nó sẽ đồng thời sửa kết quả, dòng phí hoặc chứng từ tại hệ thống khác. Đây là hệ quả thiết kế cần kiểm chứng trong từng tích hợp. [ServiceRequest R4: định nghĩa](https://www.hl7.org/fhir/R4/servicerequest-definitions.html)
- **DiagnosticReport** có liên kết `basedOn` tới yêu cầu và `encounter` tới ngữ cảnh liên quan; ngữ cảnh có thể không trùng thời điểm phát hành. Bài sử dụng điều này để phân biệt quan hệ nguồn với cách nhóm theo ngày, không dùng nó làm quyền sửa bản kết quả. [DiagnosticReport R4: định nghĩa](https://hl7.org/fhir/R4/diagnosticreport-definitions.html)
- **Provenance** giúp diễn tả hoạt động và tác nhân tạo hoặc thay đổi phiên bản tài nguyên. **AuditEvent** phục vụ lưu sự kiện kiểm toán, trong đó có hoạt động truy cập. Hai loại bằng chứng bổ trợ nhau; không thay thế bảng đối soát viện phí và quyết định phê duyệt. [Provenance R4](https://hl7.org/fhir/R4/provenance.html), [AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html)

Các tài liệu trên được kiểm tra khi biên soạn. Bài cố định ví dụ tham chiếu ở **FHIR R4**, không trộn trường của các phiên bản khác. Chuẩn trao đổi dữ liệu không tự quy định toàn bộ quy trình phê duyệt tách, chính sách bảo hiểm hoặc cách điều chỉnh chứng từ của một cơ sở.

## Bài thực hành

Năm bài dưới đây độc lập, dùng dữ liệu giả lập riêng, không cộng số tiền hoặc nối mã giữa các bài với ca `TACH-010`.

### Bài 1 — Chọn đúng loại hồ sơ xử lý

**Đầu vào:** `NB-T1` đã xác minh có hai lịch hẹn `H-11`, `H-12` cùng buổi, nhưng bằng chứng tại quầy chỉ ghi một lần đến `TN-11`. Hệ thống có hai lượt `L-11`, `L-12` cùng tham chiếu `TN-11`; cả hai chưa có chỉ định, kết quả hoặc khoản thu. Quy định giả lập coi một lần đến này là một lượt; chưa duyệt lượt nào được duy trì.

**Đầu ra:** viết bảng ba dòng phân loại vấn đề ở lịch hẹn, lượt và định danh người bệnh; đề xuất hướng xử lý, chủ thể cần xác nhận và điều kiện ngăn tạo lượt thứ ba. Không tự chọn bản ghi để xóa.

### Bài 2 — Bảng quyết định khi nguồn thay đổi trạng thái

**Đầu vào:** `NB-T2` có hai lần tiếp nhận độc lập được xác nhận, đã duyệt ranh giới `L-X` ngày D và `L-Y` ngày D+1. `C-X` thực hiện ngày D, kết quả nguồn `R-X/v1` đã phát hành ngày D+2 và đang ghi đúng `L-X`. `C-Y` thuộc ngày D+1, đang gắn nhầm `L-X`; phương án dự kiến chỉnh ngữ cảnh sang `L-Y` dựa trên trạng thái chưa bắt đầu. Ngay trước thao tác, chủ nguồn báo `C-Y` đã bắt đầu; chưa có phương án cho trạng thái mới. Cùng một người đã được xác minh; bài này không có điều chỉnh tiền.

**Đầu ra:** lập hai dòng quyết định cho `C-X/R-X/v1` và `C-Y`, mỗi dòng có giữ/chờ hành động nào, căn cứ, người xác nhận và bằng chứng nghiệm thu. Nêu vì sao không hủy–lập lại `C-Y` hoặc chuyển `R-X/v1` theo ngày phát hành.

### Bài 3 — Đối soát hai mốc hoàn tiền

**Đầu vào:** một lượt giả lập đang ghi gộp hai lần đến đã xác minh. Bảng phí đã được xác nhận, đơn vị đồng:

| Dòng | Ngữ cảnh đúng và trạng thái | Phí ban đầu | Người bệnh chịu | Bên chi trả chịu |
|---|---|---:|---:|---:|
| `DV-31` | Lượt cũ, đã hoàn thành, giữ nguyên | 300.000 | 100.000 | 200.000 |
| `DV-32` | Lượt mới, dịch vụ hợp lệ, giữ nguyên | 400.000 | 200.000 | 200.000 |
| `DV-33` | Dòng tạo nhầm, chưa bắt đầu, nguồn đã xác nhận hủy | 200.000 | 200.000 | 0 |

Phiếu gốc `P-03` đã thu người bệnh 500.000, phân bổ đúng ba phần 100.000, 200.000, 200.000; bên chi trả chưa trả khoản nào. Không có thu, giảm giá, tiền dư hoặc công nợ khác. Mốc A: hủy đã hiệu lực nhưng hoàn chưa xác nhận. Mốc B: sổ mô phỏng xác nhận `H-03` hoàn 200.000 cho người bệnh, tham chiếu `P-03` và `DV-33`.

**Đầu ra:** lập bảng hai mốc gồm phí ròng, phần mỗi bên, thực giữ, phân bổ còn hiệu lực theo lượt, số phải hoàn chưa chi và công nợ từng bên. Viết hai phép đối soát, nêu số tiền giữ nguyên trên `P-03` và nguyên nhân giảm phí.

### Bài 4 — Không nhân đôi khi một nguồn chưa phản hồi

**Đầu vào:** hồ sơ giả lập `T-04` đã tạo lượt đích `L-42`; tài chính xác nhận phân bổ đúng, không có hủy/hoàn. Thông báo ánh xạ chỉ định `C-04` có mã `MAP-04` đã được cổng tích hợp ghi “đã nhận”; chưa có bằng chứng đơn vị thực hiện xử lý thành công hay thất bại vì màn hình theo dõi hết thời gian chờ. Không được giả định yêu cầu cũ chưa đến nguồn. Người vận hành đề xuất chạy lại toàn bộ quy trình tạo lượt, phân bổ và gửi ánh xạ.

**Đầu ra:** viết tối đa sáu bước xử lý và hai điều kiện nghiệm thu: một cho trường hợp nguồn chứng minh đã xử lý `MAP-04`, một cho trường hợp nguồn xác nhận chưa xử lý và cho phép thử lại theo quy trình. Nêu trạng thái hồ sơ trong khi chưa đủ bằng chứng và cách tránh thực hiện nghiệp vụ hai lần.

### Bài 5 — Thiết kế quyền và cổng đóng hồ sơ

**Đầu vào:** ca độc lập `T-05` đã đủ bằng chứng hai lần tiếp nhận và đối soát tài chính khớp, nhưng đơn vị quản lý kết quả chưa xác nhận ánh xạ của kết quả nguồn `R-05/v1`. Chính sách giả lập quy định: tiếp nhận chỉ được đọc mã/trạng thái điều chỉnh; thu ngân được đọc thêm dòng phí, phần từng bên và chứng từ; người quản lý kết quả được phân công ca được đọc mã/trạng thái điều chỉnh và nội dung `R-05/v1`, không có quyền dữ liệu tài chính trong bài. Tiếp nhận và thu ngân không có quyền nội dung kết quả, kể cả qua lượt đích. Quyền duyệt tài chính vẫn thuộc vai trò tài chính được chỉ định, không thuộc người quản lý kết quả.

**Đầu ra:** tạo ma trận ba vai trò với ba nhóm dữ liệu trên; viết bốn tiêu chí Given–When–Then bao phủ đọc được phép, truy cập bị từ chối, không vượt quyền phê duyệt và yêu cầu đóng khi thiếu xác nhận nguồn. Không giải quyết thiếu xác nhận bằng cách cấp thêm quyền đọc cho mọi người.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

| Đối tượng | Phân loại và hướng xử lý | Cần xác nhận |
|---|---|---|
| `H-11`, `H-12` | Nghi lịch hẹn trùng của một lần đến; xử lý lịch theo quy trình, giữ lịch sử | Tiếp nhận/đơn vị quản lý lịch đối chiếu `TN-11` và quy định lịch |
| `L-11`, `L-12` | Hai lượt trùng cho một lần đến, không phải một lượt ghi gộp cần tách; xác định lượt duy trì qua phê duyệt riêng | Quản lý vận hành xác nhận bản được duy trì và trạng thái bản trùng |
| `NB-T1` | Giữ định danh đã xác minh, không có căn cứ gộp hoặc tạo hồ sơ mới | Vai trò xác minh danh tính xác nhận tham chiếu hiện có |

Trước thao tác, kiểm tra lại `TN-11` đã liên kết các lượt nào và chặn đề nghị tạo lượt thứ ba cho cùng sự kiện trong phạm vi xử lý. Không tự xóa `L-12` vì số thứ tự lớn hơn; mã không chứng minh bản nào hợp lệ. Việc chưa có dịch vụ hay khoản thu giúp thu hẹp phạm vi đối chiếu, nhưng không thay thế phê duyệt xử lý lượt trùng.

**Bài 2.**

| Đối tượng | Quyết định | Căn cứ và người xác nhận | Bằng chứng cần thấy |
|---|---|---|---|
| `C-X` và `R-X/v1` | Giữ tại `L-X`, không sinh bản sao hoặc đổi lượt | Nguồn thực hiện/phát hành xác nhận chuỗi và ngày D | Mã nguồn, phiên bản, liên kết đúng còn nguyên; ngày phát hành D+2 được giữ riêng |
| `C-Y` | Chờ đánh giá lại phần phương án liên quan đến `C-Y`; không áp bản duyệt theo trạng thái cũ | Chủ nguồn xác nhận đang thực hiện; người có quyền duyệt phương án cập nhật | Trạng thái/phiên bản mới, cách bàn giao an toàn và xác nhận nguồn theo phương án mới trước khi kết luận hoàn tất |

Ngày phát hành không xác định lần tiếp nhận của dịch vụ, nên không kéo `R-X/v1` sang ngày gần hơn. Hủy–lập lại `C-Y` khi đang thực hiện có thể tạo thực hiện trùng và đứt chuỗi nguồn; không được dùng như cách chỉnh màn hình. Phần chưa đủ điều kiện khiến hồ sơ điều chỉnh chưa được đóng, không ngầm dừng công việc cần thiết tại đơn vị thực hiện.

**Bài 3.** Sau khi hủy `DV-33`, phí ròng 700.000 = người bệnh 300.000 + bên chi trả 400.000. Phân bổ cho nghĩa vụ còn hiệu lực là 100.000 ở lượt cũ và 200.000 ở lượt mới.

| Chỉ tiêu (đồng) | Mốc A | Mốc B |
|---|---:|---:|
| Phí ròng | 700.000 | 700.000 |
| Người bệnh chịu / bên chi trả chịu | 300.000 / 400.000 | 300.000 / 400.000 |
| Đã nhận từ người bệnh | 500.000 | 500.000 |
| Đã hoàn được xác nhận | 0 | 200.000 |
| Thực giữ | 500.000 | 300.000 |
| Phân bổ còn hiệu lực: lượt cũ / lượt mới | 100.000 / 200.000 | 100.000 / 200.000 |
| Phải hoàn chưa chi | 200.000 | 0 |
| Công nợ người bệnh / bên chi trả | 0 / 400.000 | 0 / 400.000 |

Mốc A: `500.000 thực giữ = 300.000 phân bổ + 200.000 phải hoàn`. Mốc B: `300.000 thực giữ + 400.000 phải thu bên chi trả = 700.000 phí ròng`. `P-03` vẫn 500.000 ở cả hai mốc; `H-03` ghi riêng 200.000. Phí giảm vì hủy dòng tạo nhầm `DV-33`, không vì tách lượt; chưa có xác nhận hoàn thì không được giảm thực giữ.

**Bài 4.**

1. Giữ `T-04` mở, chỉ rõ `C-04` và đơn vị thực hiện còn thiếu xác nhận; không suy từ hết thời gian chờ ra thất bại nghiệp vụ.
2. Bảo toàn bằng chứng `L-42` đã tạo và phân bổ đã thành công; không chạy lại hai phần này.
3. Tra theo `MAP-04`, hồ sơ và mã chỉ định tại nguồn cùng bên tích hợp để xác định đã nhận, đã xử lý hay đang chờ; giữ dấu vết tra cứu.
4. Nếu đã xử lý, lấy xác nhận và đối chiếu ngữ cảnh hiệu lực của đúng `C-04`; cập nhật theo dõi thay vì gửi yêu cầu nghiệp vụ mới.
5. Nếu nguồn xác nhận chưa xử lý và cho phép thử lại, chỉ gửi lại phần ánh xạ theo cơ chế nhận diện lặp đã thống nhất; mọi mã lần thử phải truy về `MAP-04`/`T-04`, không coi là dịch vụ mới.
6. Đối soát lại các nguồn, kiểm tra số lượt, yêu cầu hiệu lực và phân bổ không tăng, rồi xin kiểm tra độc lập để đóng nếu đủ điều kiện.

Nghiệm thu nhánh đã xử lý: khi nhận bằng chứng nguồn gắn đúng `C-04`, hệ thống ghi thành công cho yêu cầu cũ, không tạo lượt, chỉ định hay phân bổ thứ hai. Nghiệm thu nhánh thử lại: khi có xác nhận chưa xử lý và cho phép thử lại, chỉ ánh xạ được xử lý đúng một lần về mặt nghiệp vụ dù có nhiều bản ghi lần gửi. Đây là hai nhánh thay thế, không cộng thành hai lần điều chỉnh. Nếu không xác định được trạng thái, tiếp tục chờ xác minh, không thử lại mù quáng.

**Bài 5.**

| Vai trò của ca | Mã/trạng thái điều chỉnh | Phí, phần từng bên, chứng từ | Nội dung kết quả |
|---|---|---|---|
| Tiếp nhận | Cho phép trong ca được giao | Không theo chính sách đầu vào | Không |
| Thu ngân | Cho phép trong ca được giao | Cho phép trong ca được giao | Không |
| Quản lý kết quả được phân công | Cho phép trong ca được giao | Không theo chính sách đầu vào | Cho phép với `R-05/v1` của ca được giao |

Ma trận không suy quyền tài chính cho người quản lý kết quả; cũng không tự mở rộng quyền từ ca được giao sang tất cả người bệnh.

- **GWT-1:** Given quản lý kết quả đã xác thực, được phân công `T-05`; When mở tham chiếu `R-05/v1`; Then đọc được đúng bản nguồn và thông tin ánh xạ trong phạm vi quyền, có lưu sự kiện, không tạo bản kết quả mới.
- **GWT-2:** Given tiếp nhận hoặc thu ngân không có quyền nội dung kết quả; When mở cùng tham chiếu hoặc yêu cầu bản xuất chứa nội dung; Then từ chối cung cấp nội dung ở nơi cấp dữ liệu, ghi nhận sự kiện, không chặn dữ liệu hành chính/tài chính vốn được phép.
- **GWT-3:** Given người quản lý kết quả không có quyền duyệt tài chính; When yêu cầu duyệt điều chỉnh phân bổ; Then từ chối thao tác đó và chuyển vai trò tài chính đúng thẩm quyền, không dùng quyền xem kết quả để bỏ qua bước duyệt.
- **GWT-4:** Given tài chính đã khớp nhưng nguồn kết quả chưa xác nhận ánh xạ; When yêu cầu đóng `T-05`; Then giữ mở, chỉ rõ xác nhận còn thiếu và người chịu trách nhiệm, chỉ xét đóng sau khi nguồn xác nhận và kiểm tra độc lập đạt.

Các kiểm soát này cần thiết vì liên kết tới cùng người bệnh chỉ giúp tìm đúng dữ liệu, không tự cấp quyền đọc hoặc quyền duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lịch hẹn khác nhau chưa đủ để kết luận phải tách một lượt đang có chỉ định?
2. Phân loại lại ngữ cảnh lượt, hủy dịch vụ và hoàn tiền khác nhau ở đối tượng bị thay đổi như thế nào?
3. Vì sao kết quả đã phát hành vẫn có thể giữ mã lượt nguồn cũ sau khi ngữ cảnh đúng đã được xác nhận?
4. Một khoản 200.000 đã được duyệt phải hoàn nhưng chưa có xác nhận chi: tiền thực giữ và nghĩa vụ còn hiệu lực có nhất thiết giảm cùng lúc không? Vì sao?
5. Khi dữ liệu tại nguồn và bảng tổng hợp cùng báo đủ hai lượt, có thể bỏ kiểm tra quyền đọc từ lượt đích không? Điều gì có thể xảy ra?
6. `Encounter.partOf`, bằng chứng nguồn gốc và nhật ký truy cập có thay thế quyết định duyệt tách cùng bảng đối soát từng bên chi trả không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là dự kiến, có thể trùng hoặc người bệnh không đến. Cần chứng minh có các lần tiếp nhận thực tế độc lập theo quy định của cơ sở; nếu chỉ có một lần đến thì trước hết là bài toán lịch/lượt trùng, không phải tạo thêm lượt qua tách.
2. Phân loại ngữ cảnh điều chỉnh quan hệ hành chính; hủy dịch vụ làm thay đổi hiệu lực yêu cầu và có thể giảm nghĩa vụ khi được duyệt; hoàn tiền ghi nhận dòng tiền ra riêng. Không suy hành động này đã tự thực hiện hai hành động kia, nên cần chủ nguồn và bằng chứng cho từng phần.
3. Bản nguồn ghi lại bối cảnh hệ thống từng biết tại lúc phát hành. Nếu phương án đã duyệt hỗ trợ ánh xạ hành chính, người có quyền truy đúng nguồn từ lượt đích mà không sửa, sao chép hoặc phát hành lại kết quả. Giao diện phải phân biệt ngữ cảnh hiện hành với lịch sử gốc; sai nội dung phải sang quy trình chuyên trách.
4. Không. Nghĩa vụ có thể đã giảm sau hủy được xác nhận, nhưng thực giữ chỉ giảm khi có bằng chứng hoàn thực tế trong sổ đang xét. Trước đó số phải hoàn là khoản cần theo dõi riêng, không thể coi chữ “đã duyệt” là tiền đã ra.
5. Không. Ánh xạ có thể vô tình làm đơn vị đích đọc được nội dung vốn không có quyền, dù số lượt đúng. Cần thử cả truy cập được phép và bị từ chối tại nơi cung cấp dữ liệu, gồm đường tham chiếu/bản xuất; không chỉ kiểm nút trên giao diện.
6. Không. `partOf` là quan hệ một lượt thuộc lượt khác, không phải quyết định chuẩn để tách lỗi. Nguồn gốc và nhật ký giúp biết ai tạo/đổi/truy cập gì, nhưng không tự xác nhận ranh giới tiếp nhận, hủy dịch vụ, phần mỗi bên chịu hoặc tiền đã hoàn. Các quyết định và đối soát này vẫn cần hồ sơ nghiệp vụ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Đã phân loại đúng lịch hẹn trùng/lượt trùng/tách lượt/gộp hồ sơ; có bằng chứng cho từng lần tiếp nhận độc lập và cùng người đã xác minh.
- [ ] Lượt gốc còn hợp lệ ở phần có thật; lượt đích được duyệt, không tạo thêm lượt trùng; thời điểm tiếp nhận và nhập hồi cứu được phân biệt.
- [ ] Từng mã chỉ định, kết quả, phí, phân bổ, thu/hoàn và hồ sơ bên chi trả có nguồn sở hữu, trạng thái/phiên bản cùng quyết định trước–sau.
- [ ] Phê duyệt gắn đúng phiên bản phương án; chỉ định chuyển trạng thái sau duyệt được đánh giá lại, không áp quyền cũ cho dữ liệu mới.
- [ ] Kết quả và chứng từ nguồn vẫn nguyên vẹn, truy được hai chiều qua hồ sơ điều chỉnh; không có bản sao chỉ định/kết quả tạo thêm khả năng thực hiện hoặc thu trùng.
- [ ] Phí ròng khớp theo dòng và bên chịu: ca mẫu 1.200.000 = 600.000 người bệnh + 600.000 bên chi trả, không coi khoản phải thu là đã nhận.
- [ ] Phân biệt mốc chưa hoàn và đã hoàn; `PT-01` giữ 800.000, chỉ `HT-01` đã xác nhận mới làm thực giữ còn 600.000; khoản phải hoàn 200.000 được theo dõi đến khi xử lý xong.
- [ ] Từng nguồn liên quan đã xác nhận xử lý đúng, không chỉ nhận thông báo; nguồn chưa rõ có người phụ trách và hồ sơ vẫn mở.
- [ ] Thử lại thông báo không sinh thêm lượt, dịch vụ, phân bổ hoặc chứng từ; kết quả lần trước được kiểm tra theo mã hồ sơ/thông báo.
- [ ] Đã thử quyền đọc từ lượt đích: vai trò được phân công đọc được dữ liệu cần thiết, vai trò thiếu quyền bị từ chối cả tham chiếu/bản xuất; quyền kỹ thuật không thay quyền duyệt.
- [ ] Nhật ký có người/vai trò, thời điểm, lý do, trước–sau, phiên bản và kết quả thao tác; quyền đọc/sửa nhật ký được kiểm soát, không chép thừa nội dung nhạy cảm.
- [ ] Báo cáo đếm đúng lần tiếp nhận, mã thực hiện và tiền theo ngày thu/hoàn; không gửi cùng dòng trong hai hồ sơ bên chi trả còn hiệu lực; chỉ đóng hồ sơ điều chỉnh sau kiểm tra độc lập.

## 14. Kết luận nghiệp vụ

Một hồ sơ tách được chấp nhận phải bảo toàn được cả sự thật đã xảy ra và lịch sử hệ thống từng ghi nhận sai. Lượt mới cần đúng bằng chứng; mỗi chỉ định có chủ nguồn xác nhận; kết quả không bị sao chép hay sửa/xóa trong thao tác hành chính; chứng từ gốc vẫn truy được; nghĩa vụ từng bên, tiền đã thu và tiền phải/đã hoàn được phân biệt.

Đối với BA y tế, câu hỏi cuối cùng không phải “đã có hai mã lượt chưa?”, mà là “một người kiểm tra độc lập có đi từ bất kỳ mã cũ hoặc mã mới nào về đúng dịch vụ, đúng chứng từ, đúng quyết định và đúng người chịu trách nhiệm được không?”.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được mở kiểm tra cho bài, cố định ở **HL7 FHIR R4 (4.0.1)**. Dùng để tra nghĩa tài nguyên, liên kết và bằng chứng; quy trình phê duyệt, bảng ánh xạ và số tiền trong bài là thiết kế học tập giả lập, không phải quy trình bắt buộc hay tỷ lệ chi trả do HL7 quy định.

1. [HL7 FHIR R4 — Encounter: Detailed Descriptions](https://hl7.org/fhir/R4/encounter-definitions.html). Tra `status`, `statusHistory`, `partOf` để phân biệt trạng thái lượt, lịch sử và quan hệ lượt; không mặc định quan hệ bao hàm là tách lỗi.
2. [HL7 FHIR R4 — ServiceRequest: Detailed Descriptions](https://www.hl7.org/fhir/R4/servicerequest-definitions.html). Tra `identifier`, `status`, `encounter`, `replaces` để xác định yêu cầu nguồn và ngữ cảnh; không suy ra quyền tự hủy hoặc nhân bản chỉ định.
3. [HL7 FHIR R4 — DiagnosticReport: Detailed Descriptions](https://hl7.org/fhir/R4/diagnosticreport-definitions.html). Tra `basedOn`, `encounter`, `issued` để giữ chuỗi yêu cầu–kết quả và phân biệt ngữ cảnh dịch vụ với thời điểm phát hành.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra bằng chứng về hoạt động, tác nhân và tài nguyên/phiên bản được tạo hoặc thay đổi, hỗ trợ truy ngược hồ sơ điều chỉnh hành chính.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra sự kiện kiểm toán, quyết định truy cập và giới hạn quyền trên nhật ký để thiết kế kiểm chứng đọc đúng quyền trước/sau tách.
