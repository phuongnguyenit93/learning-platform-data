# Giữ mã hồ sơ cũ làm dấu vết tra cứu sau khi gộp

> **Trọng tâm bài học:** Thiết kế đường tra cứu từ mã hồ sơ cũ đến hồ sơ hiện dùng mà vẫn chứng minh được nguồn gốc của từng giao dịch. **Nguyên tắc cốt lõi:** Gộp danh tính không xóa lịch sử, không tự gộp các đối tượng nghiệp vụ và không cấp thêm quyền truy cập cho người biết mã cũ.

## Mục tiêu học tập

- Phân biệt mã chính, mã lịch sử và hồ sơ nguồn đã gộp với mã lịch hẹn, lượt khám, chỉ định, kết quả.
- Thiết kế quy tắc phân giải mã có phạm vi cấp, hiệu lực, một đích hiện hành và kiểm tra quyền theo dữ liệu đích.
- Lập dấu vết nối mã đã nhập, quyết định gộp, phiên bản ánh xạ và giao dịch gốc mà không sao chép nội dung nhạy cảm thừa.
- Kiểm chứng tra cứu mã cũ trong các ca trùng lịch, gửi sự kiện lặp, gộp nối tiếp và ánh xạ mâu thuẫn.
- Đối chiếu trách nhiệm viện phí và phiên bản kết quả trước/sau gộp, không biến gộp hồ sơ thành thao tác hủy thu hoặc sửa kết quả.

## 1. Vì sao gộp hồ sơ không đồng nghĩa với xóa mã cũ?

Tại một cơ sở y tế, cùng một người bệnh có thể được tạo hai hồ sơ khi đăng ký qua các kênh khác nhau. Sau khi xác minh và gộp hồ sơ, nhân viên vẫn có thể gặp mã cũ trên thẻ, phiếu hẹn, phiếu thu, nhãn mẫu hoặc thông điệp từ hệ thống liên thông. Nếu mã cũ bị xóa hoặc cấp lại cho người khác, các chứng từ đang lưu hành mất khả năng dẫn về đúng hồ sơ; nguy hiểm hơn, một giao dịch có thể bị gắn sang người bệnh khác.

Mục tiêu của nghiệp vụ này là **đưa các lần tra cứu bằng mã cũ về đúng hồ sơ đang sử dụng, đồng thời giữ được bằng chứng hồ sơ nào từng mang mã đó và việc gộp diễn ra như thế nào**. Mã cũ là một định danh lịch sử được bảo lưu, không phải hồ sơ đang hoạt động thứ hai và cũng không phải một hồ sơ mới được tạo lại.

Trong module `BUSINESS_DOMAIN_HEALTHCARE`, dấu vết này phải nối được chuỗi vận hành từ đặt lịch, tiếp nhận và lượt khám đến chỉ định dịch vụ, kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm. Bài học chỉ phân tích quy trình nghiệp vụ và dữ liệu vận hành, không hướng dẫn chẩn đoán hoặc điều trị. Mọi mã, tài khoản, sự kiện và số tiền dưới đây đều là giả lập.

## 2. Phân biệt đối tượng trước khi thiết kế dấu vết

| Đối tượng | Vai trò nghiệp vụ | Sau khi gộp hồ sơ người bệnh |
|---|---|---|
| Hồ sơ người bệnh | Đại diện danh tính được quản lý tại cơ sở hoặc trong phạm vi hệ thống | Chọn một hồ sơ đích tiếp tục hoạt động; hồ sơ nguồn chuyển trạng thái đã gộp |
| Mã hồ sơ | Mã nhận diện hồ sơ trong một phạm vi cấp mã | Mã đích tiếp tục dùng; mã nguồn được giữ làm mã tra cứu lịch sử |
| Lịch hẹn | Dự kiến một lần đến hoặc một khung phục vụ | Vẫn là lịch hẹn riêng; gộp hồ sơ không tự xác nhận, hủy hoặc gộp lịch |
| Lượt khám | Một lần tiếp nhận, phục vụ có vòng đời riêng | Giữ mã lượt, thời điểm và trạng thái; không gộp hai lượt chỉ vì đã cùng hồ sơ đích |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ, gắn với lượt và các điều kiện vận hành | Giữ mã và trạng thái riêng; không tự phát sinh hay hủy chỉ định |
| Kết quả | Sản phẩm của dịch vụ và các phiên bản được kiểm soát | Giữ liên hệ với chỉ định, tác giả và phiên bản; không tự sửa nội dung vì đổi liên kết hồ sơ |
| Phiếu cấp phát, chứng từ viện phí, hồ sơ quyền lợi | Ghi nhận giao dịch và trách nhiệm của từng bên | Giữ định danh, trạng thái và dấu vết gốc; xử lý điều chỉnh theo quy trình của từng loại chứng từ |

Một người bệnh có thể có nhiều lượt khám, mỗi lượt có nhiều chỉ định, và một chỉ định có thể có nhiều phiên bản kết quả. Không dùng mã hồ sơ thay cho khóa của các đối tượng này. Tra cứu được hồ sơ đích chưa đủ để kết luận rằng hai lịch hẹn, hai phiếu thu hoặc hai kết quả là bản trùng.

### 2.1. Ba khái niệm cần thống nhất

- **Hồ sơ đích**: hồ sơ tiếp tục dùng sau khi gộp, còn được gọi là hồ sơ chuẩn trong phạm vi quyết định gộp đó.
- **Hồ sơ nguồn đã gộp**: hồ sơ ngừng dùng độc lập, nhưng còn định danh và thông tin lịch sử phục vụ kiểm tra.
- **Mã tra cứu lịch sử, hay alias**: một mã đã từng được cấp, nay có quan hệ được kiểm soát với hồ sơ đích. Alias là quan hệ định danh, không phải bản sao toàn bộ hồ sơ.

Ví dụ tại cơ sở giả lập `CS-SIM-A`:

```text
Trước gộp:
  HS-SIM-0103 -> pid_sim_c -> hồ sơ đang hoạt động
  HS-SIM-0488 -> pid_sim_s -> hồ sơ đang hoạt động

Sau quyết định gộp MG-SIM-0007:
  HS-SIM-0103 -> pid_sim_c -> hồ sơ đích đang hoạt động
  HS-SIM-0488 -> mã lịch sử -> pid_sim_c
  pid_sim_s   -> trạng thái ĐÃ_GỘP, lưu dấu vết về MG-SIM-0007
```

`HS-SIM-0488` không biến mất. Nó không được cấp cho một hồ sơ khác, không xuất hiện như một người bệnh hoạt động riêng và không được dùng để sửa độc lập hồ sơ nguồn.

### 2.2. Mã phải có phạm vi cấp

Chuỗi hiển thị của mã chưa chắc duy nhất trong toàn hệ thống. Khóa tra cứu cần chứa phạm vi, ví dụ:

```text
(phạm_vi_cấp_mã, loại_mã, giá_trị_mã)
(CS-SIM-A, MÃ_HỒ_SƠ_NỘI_BỘ, HS-SIM-0488)
```

Nếu `CS-SIM-B` cũng từng cấp chuỗi `HS-SIM-0488`, đó là định danh khác. Không tự đưa cả hai về một hồ sơ vì trùng chuỗi ký tự. Mã hồ sơ nội bộ cũng không mặc nhiên là mã thẻ bảo hiểm, mã lượt khám hoặc mã giao dịch của bên thanh toán.

Quy tắc chuẩn hóa phải được công bố cho từng loại mã. Có thể bỏ khoảng trắng do nhập liệu nếu được cho phép, nhưng không tự bỏ số 0 đầu, xóa ký tự phân cách hoặc đổi chữ khi các biến đổi đó có thể làm hai mã khác nhau thành một. Tìm kiếm gần đúng chỉ hỗ trợ tìm ứng viên; không đủ để tự thiết lập alias hoặc tự gộp hồ sơ.

## 3. Những nguyên tắc nghiệp vụ không được phá vỡ

### 3.1. Giữ mã cũ nhưng chỉ có một đích vận hành hiện hành

Sau khi gộp hoàn tất, một định danh lịch sử hợp lệ trong cùng phạm vi phải phân giải đến tối đa một hồ sơ đích đang có hiệu lực. Hệ thống không được trả hai hồ sơ như hai lựa chọn bình thường cho cùng một mã đã được xác lập.

Nếu dữ liệu mâu thuẫn, tra cứu phải chuyển sang trạng thái cần xử lý, không chọn ngẫu nhiên một hồ sơ và không cho giao dịch tiếp tục trên kết quả chưa chắc chắn. Nguyên tắc này áp dụng cả khi nhân viên quét thẻ cũ lẫn khi một hệ thống khác gửi mã cũ.

### 3.2. Không tái sử dụng mã đã cấp

Mã của hồ sơ đã gộp được giữ trong danh mục định danh đã cấp. Nhân viên không được xóa alias rồi cấp mã đó cho hồ sơ mới, kể cả khi lâu không có người tra cứu. Việc đóng cơ sở, đổi phần mềm hoặc đổi quy tắc đánh mã không làm mất yêu cầu truy nguyên trong phạm vi lưu trữ đã được phê duyệt.

Không tự đặt thời hạn lưu trữ cụ thể trong yêu cầu này. Cơ sở cần xác định chính sách lưu trữ, quyền truy cập lịch sử và trường hợp hạn chế truy cập với bộ phận có thẩm quyền. Hạn chế hiển thị không đồng nghĩa với cho phép tái cấp mã.

### 3.3. Phân giải danh tính không phải cấp quyền xem

Từ mã cũ tìm ra mã đích chỉ giải quyết câu hỏi “định danh này hiện quy chiếu về đâu?”. Nó không trả lời câu hỏi “tài khoản này được phép xem những gì?”. Quyền phải được kiểm tra cho cả chức năng tra cứu và dữ liệu đích theo vai trò, phạm vi cơ sở, nhiệm vụ đang thực hiện và các giới hạn truy cập đã được phê duyệt.

Một tài khoản tiếp nhận có thể được biết mã hiện dùng để hỗ trợ đăng ký nhưng không vì vậy được xem nội dung kết quả bị hạn chế. Một tài khoản tích hợp không được dùng alias để vượt qua phạm vi dữ liệu được cấp cho nó.

### 3.4. Giữ nguyên dấu vết gốc của giao dịch

Phân biệt hai loại thông tin:

1. **Liên kết vận hành hiện tại**: giúp hệ thống tập hợp giao dịch về hồ sơ đích và kiểm tra quyền hiện hành.
2. **Dấu vết tại thời điểm phát sinh**: mã hồ sơ đã sử dụng, mã chứng từ, thời điểm, người thao tác, hệ thống nguồn và phiên bản liên quan.

Liên kết vận hành có thể được cập nhật theo quyết định gộp. Dấu vết gốc không bị thay thế âm thầm. Nếu có thay đổi cách gắn hồ sơ, phải chỉ ra ai thay đổi, vì sao, trong lần gộp nào và trước/sau là gì. Chứng từ đã phát hành không được coi như chưa từng mang mã cũ.

### 3.5. Không đồng nhất “đã gộp” với “đã xử lý hết nghiệp vụ”

Gộp danh tính không phải hành động thu tiền, hoàn tiền, hủy dịch vụ, sửa kết quả, cấp phát thuốc hoặc xác nhận quyền lợi bảo hiểm. Những nghiệp vụ đó có thẩm quyền, trạng thái và kiểm soát riêng. Cơ chế giữ mã cũ chỉ bảo đảm các nghiệp vụ còn tìm được đúng đối tượng và dấu vết liên quan.

## 4. Dữ liệu cần giữ để việc tra cứu có thể giải thích được

Không chỉ thêm một trường `old_code` vào hồ sơ đích. Một hồ sơ có thể nhận nhiều mã lịch sử từ nhiều đợt gộp; một mã cũng có lịch sử hiệu lực cần kiểm tra khi quyết định gộp bị đảo hoặc điều chỉnh.

### 4.1. Nhóm dữ liệu định danh

| Trường nghiệp vụ | Ý nghĩa | Điều kiện kiểm soát |
|---|---|---|
| Phạm vi cấp mã, loại mã, giá trị mã | Xác định chính xác mã được tra cứu | Không trùng hiệu lực trong cùng phạm vi và loại |
| Định danh hồ sơ lúc cấp mã | Hồ sơ gốc từng nhận mã | Bảo lưu để giải thích chứng từ lịch sử |
| Vai trò hiện tại của mã | Mã chính, mã lịch sử hoặc đang cách ly chờ xử lý | Không coi mã lịch sử là hồ sơ hoạt động thứ hai |
| Hồ sơ đích hiện hành | Điểm đến của tra cứu đã được xác nhận | Không trỏ đến hồ sơ không tồn tại hoặc đang mâu thuẫn |
| Thời điểm bắt đầu, kết thúc hiệu lực | Khoảng thời gian của quan hệ ánh xạ | Không ghi đè làm mất quan hệ trước đó |
| Quyết định gộp và phiên bản ánh xạ | Căn cứ thay đổi | Có thể lần ngược đến nhật ký và người có thẩm quyền |

### 4.2. Nhóm dữ liệu quyết định gộp

Quyết định `MG-SIM-0007` cần giữ ít nhất: hồ sơ nguồn, hồ sơ đích, lý do nghiệp vụ, trạng thái kiểm tra, người thực hiện, người phê duyệt nếu quy trình yêu cầu, thời điểm có hiệu lực và mã thao tác để chống thực hiện lặp. Không chép toàn bộ dữ liệu nhạy cảm vào trường lý do tự do nếu chỉ cần tham chiếu biên bản được kiểm soát quyền.

Lưu trạng thái cho việc truyền ánh xạ đến hệ thống liên quan cũng cần thiết. “Đã gộp tại hệ thống hồ sơ” và “mọi hệ thống liên thông đã xác nhận ánh xạ” là hai kết quả khác nhau. Chỉ có thể báo đồng bộ hoàn tất khi có bằng chứng xác nhận theo danh sách hệ thống trong phạm vi.

### 4.3. Nhóm dữ liệu tra cứu và sử dụng mã cũ

Một dấu vết truy cập có thể gồm:

```text
Mã sự kiện:       EVT-SIM-0210
Tài khoản:        USER-SIM-TN02
Vai trò:          TIẾP_NHẬN
Kênh:             QUẦY_GIẢ_LẬP
Thời điểm:        2031-04-12T08:20:00+07:00
Mã đã nhập:       (CS-SIM-A, MÃ_HỒ_SƠ_NỘI_BỘ, HS-SIM-0488)
Kết quả phân giải: pid_sim_c, phiên bản ánh xạ 3
Quyết định gộp:   MG-SIM-0007
Kết quả quyền:    CHO_PHÉP_XEM_THÔNG_TIN_TIẾP_NHẬN
Đối tượng mở:     hồ sơ đích, không mở hồ sơ nguồn để sửa
```

Dữ liệu nhật ký phải được phân quyền, bảo vệ khỏi sửa tùy tiện và có khả năng kiểm tra truy cập. Không đưa nội dung kết quả, thông tin thẻ hoặc chi tiết không cần thiết vào nhật ký phổ thông chỉ để chứng minh rằng đã tra mã cũ.

## 5. Luồng xử lý từ lúc gộp đến lần tra mã cũ đầu tiên

### 5.1. Thiết lập ánh xạ sau quyết định đã được phê duyệt

Bài học không thay thế quy trình xác minh hai hồ sơ thuộc cùng một người. Chỉ thiết lập alias sau khi điều kiện xác minh và thẩm quyền gộp của cơ sở đã được đáp ứng.

1. **Chốt nguồn và đích**: xác nhận đúng định danh nội bộ và phạm vi cấp mã, không dựa riêng vào nhãn hiển thị.
2. **Kiểm tra xung đột**: mã nguồn chưa trỏ sang hồ sơ khác; đích có hiệu lực; không có thao tác gộp, tách hoặc khóa đang xung đột.
3. **Ghi nhận ảnh hưởng**: liệt kê lịch hẹn, lượt khám, chỉ định, kết quả, phiếu cấp phát và chứng từ đang liên kết để biết những gì cần kiểm tra, không mặc nhiên gộp các đối tượng đó.
4. **Thiết lập quan hệ có hiệu lực**: chuyển hồ sơ nguồn sang đã gộp, giữ mã nguồn làm alias và chỉ định hồ sơ đích hiện hành.
5. **Lưu sự kiện và bằng chứng**: quyết định gộp, phiên bản, liên kết trước/sau và kết quả xử lý.
6. **Thông báo đến các hệ thống trong phạm vi tích hợp**: gửi sự kiện có mã duy nhất, ghi nhận xác nhận hoặc lỗi để đối soát và thử lại có kiểm soát.
7. **Kiểm chứng đường tra cứu**: mã cũ và mã đích đều dẫn đến cùng hồ sơ vận hành, trong giới hạn quyền của tài khoản kiểm thử.

Các thay đổi cốt lõi phải xuất hiện nhất quán: không có khoảng thời gian mã cũ biến mất, nhưng hồ sơ nguồn cũng không được tiếp tục cho phép ghi giao dịch độc lập sau khi đã đánh dấu gộp. Với hệ thống phân tán chưa thể đồng bộ ngay, cần trạng thái chờ rõ ràng, chặn thao tác có nguy cơ ghi sai và có hàng đợi xử lý lỗi. Không báo hoàn tất toàn chuỗi chỉ vì một màn hình đã cập nhật.

### 5.2. Tra cứu bằng mã cũ

```mermaid
flowchart TD
    A["Nhận mã, loại mã và phạm vi cấp"] --> B{"Có quyền dùng chức năng tra cứu?"}
    B -->|Không| X["Phản hồi trung tính và ghi dấu vết tối thiểu"]
    B -->|Có| C["Tra định danh và quan hệ có hiệu lực"]
    C --> D{"Có đúng một đích hợp lệ?"}
    D -->|Không| Y["Dừng ghi liên quan, không tự tạo hồ sơ; chuyển xử lý"]
    D -->|Có| E["Xác định đích và phiên bản ánh xạ"]
    E --> F{"Có quyền với phần dữ liệu yêu cầu?"}
    F -->|Không| X
    F -->|Có| G["Mở đúng phần được phép; báo chuyển từ mã cũ"]
    G --> H["Ghi dấu vết truy cập có kiểm soát"]
    H --> I{"Có yêu cầu ghi giao dịch mới?"}
    I -->|Không| J["Kết thúc tra cứu"]
    I -->|Có| K["Kiểm tra lại đích, phiên bản, quyền và điều kiện nghiệp vụ"]
    K --> L{"Mọi điều kiện vẫn hợp lệ?"}
    L -->|Không| Y
    L -->|Có| M["Ghi vào hồ sơ đích; giữ mã đầu vào trong dấu vết phù hợp"]
```

Giao diện dành cho người có quyền có thể hiển thị:

> Mã HS-SIM-0488 đã được gộp. Đang mở hồ sơ hiện dùng HS-SIM-0103. Các thao tác mới sẽ gắn với hồ sơ hiện dùng.

Người dùng không cần mở hồ sơ nguồn rồi tự chép mã đích. Tuy nhiên, hệ thống vẫn phải giúp họ nhận biết đã có chuyển hướng để tránh hiểu rằng mã cũ là mã chính. Nút xem lịch sử gộp, nếu có, chỉ dành cho vai trò được cấp quyền.

Với tài khoản không được phép biết hồ sơ đích, phản hồi không được tiết lộ mã mới, lịch sử hoặc nội dung kết quả. Cơ sở có thể chọn phản hồi trung tính theo chính sách chống dò tìm. Không buộc mọi vai trò nhìn thấy cùng một thông báo chi tiết.

### 5.3. Khi thao tác mới bắt đầu bằng mã cũ

Ví dụ người bệnh dùng thẻ cũ tại quầy tiếp nhận. Hệ thống có thể cho phép mã cũ làm đầu vào, nhưng sau bước phân giải:

- Lịch hẹn hoặc lượt mới phải gắn với hồ sơ đích, không mở lại hồ sơ nguồn.
- Lưu được mã đã quét và phiên bản ánh xạ trong dấu vết giao dịch khi cần truy nguyên.
- Kiểm tra lại đích và quyền tại lúc ghi nhận chính thức, không chỉ khi mở màn hình. Quyết định gộp có thể thay đổi giữa hai thời điểm.
- Không tự tạo hồ sơ mới khi tra cứu tạm lỗi hoặc chưa nhận được ánh xạ.
- Kiểm tra trùng lịch trên tập lịch liên quan của hồ sơ đích, nhưng không tự hủy một lịch chỉ vì phát hiện trùng.

Alias là lối vào có kiểm soát cho hồ sơ hiện dùng, không phải quyền tiếp tục tạo giao dịch dưới danh tính đã ngừng hoạt động.

## 6. Giữ dấu vết qua các nghiệp vụ y tế liên quan

### 6.1. Lịch hẹn và lượt khám

Giả sử `LH-SIM-0201` từng được tạo bằng `HS-SIM-0488`. Sau gộp, khi tra mã cũ, nhân viên có quyền vẫn thấy lịch này trong hồ sơ đích. Mã lịch hẹn, thời điểm hẹn và lịch sử đổi lịch không bị thay bằng mã của một lịch khác.

Nếu hồ sơ đích đã có `LH-SIM-0202` trùng khung phục vụ, hệ thống phải nêu xung đột để người có thẩm quyền xác nhận cách xử lý. Giữ alias làm cho xung đột có thể được phát hiện, không tự giải quyết xung đột. Tương tự, hai lượt khám đã tiếp nhận là hai đối tượng riêng cho đến khi có quy trình điều chỉnh phù hợp.

### 6.2. Chỉ định, kết quả và cấp phát

Một chỉ định `CD-SIM-0301` phải tiếp tục được truy nguyên đến lượt gốc. Kết quả `KQ-SIM-0401`, phiên bản 1, vẫn giữ liên kết với chỉ định và các dấu vết đã phát hành. Khi cần điều chỉnh kết quả, hệ thống tạo hoặc quản lý phiên bản theo quy trình có thẩm quyền, chỉ ra phiên bản thay thế và lý do; việc gộp hồ sơ không tự tạo một kết quả mới hay sửa nội dung cũ.

Phiếu cấp phát `CP-SIM-0501` giữ mã phiếu và trạng thái thực hiện. Nhìn thấy cùng một hồ sơ đích không cho phép suy ra hai phiếu cấp phát là trùng, cũng không cho phép ghi thêm một lần cấp phát. Các kiểm tra chống ghi nhận lặp phải dùng định danh giao dịch, trạng thái và quy tắc của nghiệp vụ cấp phát.

Đối với phiếu, nhãn hoặc mã vạch đã in, cần xác định loại mã đang được quét. Một mã vạch định danh mẫu hoặc chỉ định không được phân giải như mã hồ sơ. Nếu mẫu được tiếp nhận trước gộp, dấu vết phải nối được mã mẫu, chỉ định, lượt và hồ sơ lịch sử, rồi mới nối sang hồ sơ đích theo quan hệ đã xác nhận.

### 6.3. Viện phí và quyền lợi bảo hiểm

Không đổi chủ thể chịu tiền chỉ vì đổi hồ sơ tra cứu. Mỗi khoản cần bảo lưu: dịch vụ, chứng từ, số tiền, bên chịu, bên đã thanh toán, trạng thái xác nhận quyền lợi và các điều chỉnh sau đó.

Ví dụ độc lập về phân bổ chi phí tại thời điểm trước gộp:

| Khoản giả lập | Người bệnh chịu | Bên bảo hiểm chịu theo phân bổ tạm | Bên khác chịu | Tổng |
|---|---:|---:|---:|---:|
| Dịch vụ DV-SIM-014 | 180.000 đồng | 420.000 đồng | 0 đồng | 600.000 đồng |

Người bệnh đã nộp 180.000 đồng theo phiếu thu `PT-SIM-0601`; 420.000 đồng mới là phần dự kiến gửi đối chiếu, chưa phải tiền bên bảo hiểm đã trả. Mã hồ sơ trên phiếu thu là `HS-SIM-0488`.

Sau gộp, tra mã cũ hoặc mã đích phải tìm được cùng nghĩa vụ và phiếu thu này trong phạm vi quyền. Hệ thống không nhân đôi khoản thu, không chuyển 420.000 đồng thành khoản người bệnh đã nộp và không coi phần tạm phân bổ là quyền lợi đã được xác nhận. Quan hệ alias không thay cho việc xác minh mã bảo hiểm và điều kiện quyền lợi của giao dịch gốc.

Nếu sau đó có yêu cầu hủy dịch vụ đã thu tiền, đó là một luồng khác: kiểm tra điều kiện hủy, trạng thái thực hiện, phê duyệt, điều chỉnh nghĩa vụ và xử lý hoàn hoặc bù trừ khoản đã thu theo quy định của cơ sở. Phải tham chiếu được phiếu thu gốc mang mã cũ. Không tự hoàn 600.000 đồng khi người bệnh mới nộp 180.000 đồng, và không coi gộp hồ sơ là lệnh hủy dịch vụ.

### 6.4. Tài liệu đã phát hành và bản in mới

Không ghi đè âm thầm mã trên tài liệu đã phát hành. Hệ thống tra cứu có thể bổ sung lớp thông tin liên kết đến mã hiện dùng, trong khi bản gốc và phiên bản gốc vẫn được bảo lưu. Nếu phải cấp lại hoặc đính chính chứng từ, cần thực hiện theo quy trình của loại chứng từ đó và ghi nhận quan hệ với bản trước.

Đối với bản in mới, cơ sở cần quy định loại giấy tờ nào dùng mã hiện hành, có cần ghi “mã trước gộp” hay không và ai được nhìn thấy thông tin này. Không in toàn bộ danh sách mã cũ lên mọi phiếu chỉ vì dữ liệu có sẵn. Chỉ hiển thị phần đủ phục vụ đối chiếu cho người nhận phù hợp.

## 7. Quyền truy cập và trách nhiệm vận hành

Bảng dưới là phương án phân quyền mẫu cho bài tập, không phải quyền mặc định của mọi cơ sở:

| Vai trò giả lập | Được làm | Không được suy rộng |
|---|---|---|
| Tiếp nhận | Tra mã cũ trong phạm vi được giao, mở phần thông tin tiếp nhận của hồ sơ đích | Không được tự gộp, tách hoặc xem toàn bộ kết quả |
| Quản trị hồ sơ được ủy quyền | Xem lịch sử ánh xạ, thực hiện gộp khi đủ điều kiện và quyền | Không được xóa dấu vết, tự thay đổi chứng từ đã phát hành |
| Nhân viên bộ phận dịch vụ | Tìm chỉ định, kết quả thuộc phạm vi công việc qua liên kết hợp lệ | Không dùng mã cũ để vượt quyền đối với dữ liệu đích |
| Thu ngân | Tìm phiếu thu, khoản phải trả, điều chỉnh trong phạm vi được giao | Không được tự xác nhận quyền lợi hoặc sửa nội dung kết quả |
| Bộ phận đối chiếu quyền lợi | Đối chiếu hồ sơ thanh toán và định danh liên quan được phép | Không coi alias hồ sơ là bằng chứng đủ về quyền lợi |
| Kiểm soát viên | Xem nhật ký và căn cứ quyết định theo quyền kiểm tra | Không mặc nhiên có quyền sửa dữ liệu nguồn |
| Tài khoản tích hợp | Phân giải và nhận dữ liệu đúng phạm vi, mục đích đã cấp | Không nhận toàn bộ thông tin hồ sơ vì đã gửi đúng mã cũ |

Quyền quản trị kỹ thuật không nên tự đồng nghĩa với thẩm quyền quyết định hai hồ sơ thuộc cùng một người. Quyền gộp, phê duyệt, đảo gộp và đọc nhật ký cần được mô tả riêng. Khi một thao tác bị từ chối, vẫn phải có cách điều phối sang bộ phận được phép xử lý mà không tiết lộ nội dung nhạy cảm không cần thiết.

## 8. Trường hợp khó: gộp nối tiếp, đồng bộ chậm và gộp nhầm

### 8.1. Gộp nối tiếp mà không mất các mốc lịch sử

Ví dụ riêng, không liên quan đến số tiền ở phần viện phí:

```text
Lần 1: HS-SIM-A -> HS-SIM-B, quyết định MG-SIM-0011
Lần 2: HS-SIM-B -> HS-SIM-C, quyết định MG-SIM-0012

Tra cứu hiện hành:
  HS-SIM-A -> hồ sơ hiện dùng mang HS-SIM-C
  HS-SIM-B -> hồ sơ hiện dùng mang HS-SIM-C

Lịch sử vẫn giữ:
  A từng được gộp vào B ở lần 1; B được gộp vào C ở lần 2.
```

Có thể lưu đích hiện hành trực tiếp để tra nhanh hoặc đi qua chuỗi có kiểm soát, nhưng kết quả nghiệp vụ phải nhất quán. Không xóa lần 1 chỉ để làm gọn chuỗi. Phải ngăn vòng lặp, chẳng hạn A trỏ B rồi B lại trỏ A, và ngăn đích rơi vào trạng thái chưa được giải quyết.

### 8.2. Hệ thống vệ tinh chưa cập nhật

Một hệ thống dịch vụ có thể tiếp tục gửi `HS-SIM-0488` sau khi hệ thống hồ sơ đã gộp. Hợp đồng tích hợp cần quy định rõ:

- Phạm vi và loại mã phải gửi, không chỉ chuỗi mã.
- Bên nào chịu trách nhiệm phân giải mã trước khi ghi giao dịch.
- Sự kiện gộp có định danh duy nhất, phiên bản và thời điểm hiệu lực.
- Cách xác nhận, thử lại, báo lỗi và đối soát các giao dịch đến trong thời gian chuyển tiếp.
- Cách xử lý thông điệp cũ đến sau thông điệp mới; không dùng bản ánh xạ cũ để ghi đè phiên bản mới.
- Cách từ chối an toàn khi không thể xác định đúng đích; không tạo người bệnh mới để “cho qua lỗi”.

Thử lại cùng một sự kiện không được tạo thêm alias, thêm lịch hẹn hoặc thêm khoản thu. Các giao dịch phải được chống xử lý lặp bằng mã giao dịch của chúng, không chỉ bằng mã người bệnh.

### 8.3. Phát hiện gộp nhầm

Không sửa trực tiếp alias sang đích khác rồi coi như chưa từng gộp. Khi có nghi ngờ, cần chặn hoặc hạn chế thao tác có rủi ro trên các liên kết đang tranh chấp và chuyển đến quy trình điều tra có thẩm quyền.

Khi có quyết định sửa hoặc đảo gộp:

1. Giữ nguyên bằng chứng của quyết định trước, đánh dấu quan hệ đã hết hiệu lực hoặc bị thay thế.
2. Tạo sự kiện điều chỉnh với căn cứ, người phê duyệt và khoảng hiệu lực mới.
3. Rà từng lịch hẹn, lượt, chỉ định, kết quả, phiếu cấp phát và chứng từ chịu ảnh hưởng; không tự chia lại mọi giao dịch chỉ dựa trên mã từng được nhập.
4. Xử lý các giao dịch phát sinh trong thời gian gộp nhầm bằng bằng chứng nghiệp vụ tương ứng.
5. Cập nhật hệ thống liên thông, bộ nhớ tra cứu và danh sách ngoại lệ; kiểm chứng lại cả mã nguồn và mã đích.

Một mã đã bị sử dụng nhầm không vì thế trở thành mã chưa từng cấp. Trước khi có quyết định đủ rõ, hệ thống không được tự chọn một trong hai người bệnh để tiếp tục phục vụ bằng mã đang tranh chấp.

## 9. Sản phẩm mẫu: thẻ cũ tại quầy tiếp nhận

### 9.1. Bối cảnh và dữ kiện đầu vào

Toàn bộ dữ kiện là giả lập tại `CS-SIM-A`, ngày vận hành `2031-04-12`:

- `HS-SIM-0103` là mã chính của `pid_sim_c`.
- `HS-SIM-0488` từng thuộc `pid_sim_s`; hai hồ sơ đã được xác minh là cùng người trong phạm vi bài tập.
- Quyết định `MG-SIM-0007` có hiệu lực lúc `08:00`, gộp `pid_sim_s` vào `pid_sim_c`. Mã cũ được giữ làm alias, ánh xạ hiện hành phiên bản 3.
- Lịch `LH-SIM-0201` được tạo bằng mã cũ cho khung phục vụ `09:00–09:30`; lịch `LH-SIM-0202` được tạo bằng mã đích cho cùng khung phục vụ và cùng nguồn lực. Cả hai chưa bị hủy.
- Lượt lịch sử `LK-SIM-0300`, chỉ định `CD-SIM-0301` và kết quả `KQ-SIM-0401` phiên bản 1 đều mang dấu vết mã cũ. Kết quả đã phát hành, không có yêu cầu điều chỉnh nội dung trong tình huống này.
- Phiếu thu `PT-SIM-0601` ghi đã thu 180.000 đồng của người bệnh cho `DV-SIM-014`; phần phân bổ tạm cho bên bảo hiểm là 420.000 đồng, bên khác 0 đồng, chưa gửi đối chiếu. Tổng giá trị dịch vụ là 600.000 đồng.
- Tài khoản `USER-SIM-TN02` được tra mã và xem dữ liệu tiếp nhận, không được xem nội dung kết quả hoặc tự gộp hồ sơ.
- Tài khoản `USER-SIM-TC01` được xem giao dịch viện phí liên quan, không được sửa kết quả hoặc phê duyệt gộp.
- Lúc `08:20`, thẻ mang mã cũ được quét tại quầy. Sau đó hệ thống vệ tinh gửi lại một thông điệp có mã sự kiện đã nhận trước đó; không có yêu cầu tạo dịch vụ mới.

Mẫu quyết định cần bao phủ sáu điểm:

1. Thẻ cũ phải mở hồ sơ nào? Màn hình cần thông báo gì và được hiển thị phần nào?
2. Hai lịch cùng khung được xử lý ra sao khi tra hồ sơ đích?
3. Có được thay mã cũ trên kết quả đã phát hành hoặc ghi nhận một phiên bản mới chỉ vì gộp hồ sơ không?
4. Thu ngân phải nhìn thấy khoản người bệnh đã nộp, phần người bệnh chịu và phần bên bảo hiểm dự kiến chịu như thế nào?
5. Thông điệp gửi lại có được tạo thêm giao dịch hoặc alias không?
6. Cần những dấu vết nào để giải thích việc quét thẻ cũ rồi mở hồ sơ đích?

### 9.2. Sản phẩm đầu ra: quyết định và tiêu chí chấp nhận

1. Mở phần tiếp nhận được phép của `pid_sim_c`, dùng mã hiện hành `HS-SIM-0103`. Thông báo mã cũ đã được gộp, thao tác mới gắn hồ sơ hiện dùng. Không mở nội dung kết quả cho `USER-SIM-TN02` và không cho tài khoản sửa hồ sơ nguồn.
2. Giữ hai mã lịch và trạng thái hiện có, đồng thời cảnh báo xung đột cùng khung và nguồn lực. Chuyển người có thẩm quyền xác nhận lịch giữ hoặc điều chỉnh theo quy trình đặt lịch. Alias không tự hủy một trong hai lịch.
3. Không. Giữ bản đã phát hành và dấu vết mã cũ; bổ sung liên kết tra cứu hiện hành có kiểm soát. Không có yêu cầu sửa nội dung nên không phát sinh phiên bản kết quả mới. Nếu sau này có điều chỉnh, phải theo luồng điều chỉnh riêng có lưu vết.
4. Người bệnh chịu 180.000 đồng và đã nộp đủ 180.000 đồng cho khoản trong đề; bên bảo hiểm tạm phân bổ 420.000 đồng, chưa phải đã trả; bên khác 0 đồng. Tổng 600.000 đồng. Tra mã cũ và mã đích không nhân đôi khoản này và không tự thay đổi trách nhiệm thanh toán.
5. Không. Nhận diện sự kiện đã xử lý, trả kết quả phù hợp với trạng thái hiện hành và lưu dấu vết tiếp nhận lặp theo thiết kế. Không tạo thêm người bệnh, alias, chỉ định hay khoản thu.
6. Giữ phạm vi và mã đã quét, tài khoản và vai trò, thời điểm, hồ sơ đích được phân giải, phiên bản ánh xạ 3, quyết định `MG-SIM-0007`, kết quả kiểm tra quyền và đối tượng được mở. Dấu vết không cần chứa nội dung kết quả bị hạn chế.

Bộ tiêu chí dưới đây là sản phẩm có thể chuyển cho nhóm phát triển và kiểm thử. Mỗi dòng mô tả một hành vi có thể quan sát; không cần sao chép nội dung hồ sơ để làm bằng chứng.

| Mã | Given — Điều kiện có sẵn | When — Thao tác | Then — Kết quả chấp nhận |
|---|---|---|---|
| AC-SIM-01 | Ánh xạ phiên bản 3 có hiệu lực; `USER-SIM-TN02` có quyền tiếp nhận | Quét `(CS-SIM-A, MÃ_HỒ_SƠ_NỘI_BỘ, HS-SIM-0488)` lúc 08:20 | Mở phần tiếp nhận của `pid_sim_c`, báo mã hiện hành `HS-SIM-0103`; không mở nguồn để sửa |
| AC-SIM-02 | Hai lịch trong đề còn hiệu lực, cùng nguồn lực và khung phục vụ | Mở danh sách lịch liên quan của hồ sơ đích | Hiện hai mã lịch và cảnh báo xung đột; chưa hủy lịch nào, chưa tạo thêm lượt |
| AC-SIM-03 | `KQ-SIM-0401` phiên bản 1 đã phát hành | Tra cứu sau gộp | Bản gốc và liên kết đến `CD-SIM-0301` còn truy nguyên; gộp không tạo phiên bản 2 |
| AC-SIM-04 | `USER-SIM-TC01` có quyền viện phí; phiếu thu gốc tồn tại | Tra qua mã cũ rồi qua mã chính | Cùng một `PT-SIM-0601`; người bệnh chịu/đã nộp 180.000 đồng, bảo hiểm tạm phân bổ 420.000 đồng, bên khác 0 đồng; không nhân đôi tổng |
| AC-SIM-05 | Mã sự kiện tích hợp đã được xử lý thành công | Hệ thống vệ tinh gửi lại đúng sự kiện | Không sinh thêm alias hoặc giao dịch; phản hồi theo hợp đồng tích hợp, lưu lần nhận lặp tối thiểu |
| AC-SIM-06 | Tài khoản tiếp nhận không có quyền nội dung kết quả | Yêu cầu mở kết quả bằng mã cũ | Từ chối phần kết quả theo chính sách; không đưa nội dung đó vào phản hồi hay nhật ký tra cứu |

### 9.3. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Định danh có cấu trúc thay vì ghi chú:** Bộ ba phạm vi, loại và giá trị giúp thẻ cũ phân giải đúng nơi cấp; cùng chuỗi ở cơ sở khác không bị kéo vào `pid_sim_c`.
2. **Tách đích hiện hành khỏi chứng từ gốc:** Giao dịch mới được kiểm soát tại đích, còn mã cũ trên phiếu thu và kết quả giữ nguyên bằng chứng. Nhờ vậy tra hai mã không làm tăng khoản thu hoặc phiên bản kết quả.
3. **Kiểm tra quyền ở cả chức năng và dữ liệu:** Tiếp nhận được mở hồ sơ để phục vụ nhưng không mặc nhiên thấy kết quả; thu ngân chỉ thấy phần viện phí cần thiết. Nhật ký chỉ giữ tham chiếu và kết quả kiểm tra quyền, không giữ bản sao kết quả.
4. **Tách đồng bộ khỏi quyết định gộp:** Mã sự kiện và phiên bản ánh xạ cho phép nhận lại thông điệp an toàn, đồng thời xác định hệ thống nào chưa xác nhận thay vì tuyên bố đồng bộ hoàn tất quá sớm.

**Ngoại lệ tại lúc ghi:** Giả sử màn hình mở bằng phiên bản 3 nhưng trước khi xác nhận tiếp nhận, quyết định `MG-SIM-0007` bị đưa vào trạng thái điều tra gộp nhầm. Hệ thống phải kiểm tra lại, dừng giao dịch có nguy cơ gắn sai và chuyển người có thẩm quyền; không ghi vào nguồn hoặc chọn đích khác để tiếp tục. Thông báo cho tiếp nhận chỉ nêu cần xác minh hồ sơ, không lộ người bệnh khác hay căn cứ nhạy cảm. Lần tra trước vẫn được giữ trong nhật ký; thay đổi sau đó có sự kiện riêng và không xóa lịch sử.

## 10. Kiểm chứng yêu cầu giữ mã cũ

Các tiêu chí sau tập trung vào hành vi quan sát được, không chỉ kiểm tra rằng trường alias đã tồn tại trong cơ sở dữ liệu.

| Ca kiểm chứng | Thao tác giả lập | Kết quả cần đạt |
|---|---|---|
| Mã chính | Tra `HS-SIM-0103` với quyền hợp lệ | Mở đúng hồ sơ hiện dùng, không tạo bản sao |
| Mã cũ | Tra `HS-SIM-0488` trong `CS-SIM-A` | Đến cùng hồ sơ đích, nhận biết được đã chuyển từ mã cũ |
| Sai phạm vi | Tra cùng chuỗi nhưng chọn phạm vi cấp mã khác | Không tự dùng ánh xạ của `CS-SIM-A` |
| Không đủ quyền | Tài khoản tiếp nhận yêu cầu nội dung kết quả qua mã cũ | Từ chối phần không được phép; không lộ dữ liệu vì có alias |
| Ghi mới từ thẻ cũ | Bắt đầu tiếp nhận bằng mã cũ rồi xác nhận | Liên kết giao dịch với hồ sơ đích sau khi kiểm tra lại ánh xạ và quyền |
| Nguồn đã gộp | Cố ghi một lượt mới trực tiếp vào hồ sơ nguồn | Bị chặn hoặc chuyển qua quy trình phân giải đã kiểm soát; không ghi độc lập |
| Giao dịch lịch sử | Tìm phiếu thu, chỉ định và kết quả từng dùng mã cũ | Tìm được đúng mã đối tượng và dấu vết gốc, không nhân bản |
| Lịch trùng | Tra hồ sơ sau khi hai lịch đã cùng quy chiếu về đích | Phát hiện xung đột nhưng không tự hủy lịch |
| Gửi sự kiện lặp | Nhận lại cùng mã sự kiện gộp | Không thêm quan hệ hoặc tác động tài chính lần hai |
| Thông điệp đến muộn | Nhận phiên bản ánh xạ cũ sau phiên bản mới | Không lùi trạng thái; lưu ngoại lệ nếu cần |
| Đích thay đổi | Giữ màn hình tra cứu mở khi quyết định ánh xạ được điều chỉnh | Kiểm tra lại tại lúc ghi, không ghi theo đích đã lỗi thời |
| Tái cấp mã | Cố cấp mã nguồn đã gộp cho hồ sơ mới | Từ chối vì mã đã được cấp và còn được bảo lưu |
| Gộp nối tiếp | Tra mã ở đầu một chuỗi gộp | Đến đích hiện hành, vẫn xem được các mốc lịch sử khi đủ quyền |
| Ánh xạ mâu thuẫn | Một mã có hai đích hiện hành do lỗi dữ liệu | Chặn ghi liên quan và đưa vào xử lý, không chọn ngẫu nhiên |
| Sửa quyết định gộp | Thiết lập quan hệ thay thế có phê duyệt | Giữ sự kiện cũ và mới, xác định rõ hiệu lực và đối tượng chịu ảnh hưởng |

Một bộ bằng chứng nghiệm thu nên gồm kết quả tra mã chính và mã cũ, màn hình theo từng vai trò, dấu vết giao dịch lịch sử, sự kiện tích hợp và nhật ký quyết định gộp. Chỉ dùng dữ liệu giả lập cho việc kiểm chứng bài học. Không đưa ảnh chụp hồ sơ người bệnh thật vào tài liệu thực hành.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xóa hồ sơ nguồn và mã nguồn sau gộp | Coi gộp là xóa bản sao; thẻ, phiếu và thông điệp cũ mất đường tra hoặc mã bị cấp cho người khác | Bảo lưu định danh đã cấp, trạng thái đã gộp và quan hệ lịch sử; thử tra thẻ cũ và thử tái cấp mã, chỉ phép tra phải thành công |
| Thay mọi mã cũ trên dữ liệu và chứng từ gốc | Không phân biệt liên kết hiện hành với bằng chứng lúc phát sinh; không còn chứng minh được phiếu được lập dưới mã nào | Cập nhật liên kết vận hành có nhật ký nhưng giữ bản phát hành gốc; cấp lại/đính chính theo quy trình riêng, có tham chiếu bản trước |
| Chỉ chép alias vào ghi chú tự do | Không kiểm soát được phạm vi, tính duy nhất, hiệu lực và đồng bộ; tìm chuỗi gần giống có thể dẫn sai người | Dùng bộ ba phạm vi, loại, giá trị cùng đích, quyết định và phiên bản; trường hợp chưa đủ phạm vi phải chuyển xác minh, không tự chọn |
| Vẫn hiển thị nguồn là hồ sơ hoạt động | Nhân viên tạo lượt và thu tiền ở hai nơi, làm phát sinh dữ liệu phân tán mới | Gắn trạng thái đã gộp, chặn ghi độc lập tại nguồn; tra mã cũ chỉ chuyển qua đích sau kiểm tra quyền và kiểm tra lại khi ghi |
| Xóa một lịch khi hai lịch cùng quy chiếu về đích | Nhầm trùng danh tính với trùng cam kết; mất lịch chưa được người có thẩm quyền xử lý | Giữ hai mã, trạng thái và lịch sử; cảnh báo khung/nguồn lực xung đột, dùng luồng đổi hoặc hủy lịch có quyết định riêng |
| Trả toàn bộ hồ sơ đích cho người biết mã cũ | Dùng định danh như bằng chứng được xem; có thể lộ kết quả và lịch sử gộp | Kiểm tra quyền chức năng và từng phần dữ liệu; ca bị từ chối chỉ nhận phản hồi trung tính, không kèm mã đích hoặc nội dung hạn chế |
| Đếm mỗi alias thành một người bệnh hoặc cộng tiền theo cả hai mã | Nối dữ liệu chỉ theo mã hiển thị, gây tăng thống kê người bệnh và công nợ | Quy định báo cáo đếm theo hồ sơ hiện hành hay thời điểm lịch sử; dùng ánh xạ đúng thời điểm và khóa giao dịch để không nhân đôi phiếu thu |
| Đảo gộp bằng sửa alias trực tiếp và xóa nhật ký | Muốn làm dữ liệu trông như chưa từng sai; giao dịch trong thời gian gộp nhầm không còn căn cứ giải thích | Tạo sự kiện thay thế có thẩm quyền, ghi hiệu lực trước/sau; giữ quyết định cũ, rà từng giao dịch và xác nhận lại với hệ thống liên thông |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ dùng mã giả lập; không cộng số tiền hoặc chuỗi ánh xạ giữa các bài. Các quyền và quy tắc là cấu hình cho bài tập, không phải quy định mặc định của mọi cơ sở.

### Bài 1 — Phạm vi mã và mức hiển thị

**Đầu vào:** Tại `CS-SIM-B1`, mã `HS-SIM-B1-OLD` đã gộp về `pid_sim_b1_c`, mã chính `HS-SIM-B1-NEW`, theo `MG-SIM-B1-01`, phiên bản 2 có hiệu lực. Tại `CS-SIM-B1-X`, cùng chuỗi `HS-SIM-B1-OLD` thuộc `pid_sim_b1_x`, chưa gộp. `USER-SIM-B1-TN` chỉ có quyền tra và xem thông tin tiếp nhận của `CS-SIM-B1`; không có quyền cơ sở X hoặc nội dung kết quả. Chính sách bài tập yêu cầu phản hồi trung tính nếu thiếu quyền hoặc thiếu phạm vi cấp mã.

**Yêu cầu đầu ra:** Lập bảng cho ba yêu cầu: tra mã cũ với phạm vi B1; tra cùng chuỗi với phạm vi B1-X; tra chuỗi nhưng thiếu phạm vi. Với mỗi dòng nêu đích có được mở không, thông báo tối đa được trả và dữ liệu không được lộ. Liệt kê tối thiểu năm trường nhật ký cần thiết, không ghi nội dung kết quả.

### Bài 2 — Trùng lịch sau gộp, không phải trùng lượt

**Đầu vào:** Tại `CS-SIM-B2`, quyết định hợp lệ `MG-SIM-B2-01` đưa mã `HS-SIM-B2-S` về hồ sơ có mã chính `HS-SIM-B2-C`. Ngày giả lập `2031-05-06`, lịch `LH-SIM-B2-01` trên mã nguồn là 10:00–10:20, lịch `LH-SIM-B2-02` trên mã chính là 10:15–10:35; cùng nguồn lực `NL-SIM-B2-01`, đều đã xác nhận, chưa tiếp nhận, chưa có lượt khám. Trong bài tập, hai khoảng phục vụ cùng nguồn lực có phần thời gian giao nhau được coi là xung đột. Nhân viên tiếp nhận có quyền xem cả hai lịch nhưng không có quyền đổi hoặc hủy lịch; hệ thống dịch vụ gửi lại sự kiện gộp đã xử lý với cùng mã `EVT-SIM-B2-01`.

**Yêu cầu đầu ra:** Viết ba tiêu chí Given–When–Then: phát hiện xung đột; giới hạn hành động của tiếp nhận; nhận lại sự kiện. Nêu trạng thái hai lịch và số lượt mới ngay sau tra cứu, trước khi có quyết định điều chỉnh lịch.

### Bài 3 — Hủy dịch vụ đã thu tiền qua mã cũ

**Đầu vào:** Tại `CS-SIM-B3`, mã nguồn `HS-SIM-B3-S` đã gộp hợp lệ về `HS-SIM-B3-C`. Dịch vụ `DV-SIM-B3-01` chưa thực hiện, giá trị 500.000 đồng: người bệnh chịu 150.000 đồng, bảo hiểm tạm phân bổ 300.000 đồng chưa gửi đối chiếu, bên khác dự kiến chịu 50.000 đồng chưa thanh toán. Chỉ người bệnh đã nộp 150.000 đồng theo `PT-SIM-B3-01` mang mã cũ. Quyết định `HUY-SIM-B3-01` đã được người có thẩm quyền phê duyệt: hủy toàn bộ dịch vụ, không thu phí hủy, giảm toàn bộ nghĩa vụ về 0 và hoàn toàn bộ số người bệnh đã nộp cho dịch vụ. Thu ngân có quyền xử lý theo quyết định này. Không có khoản thu hoặc khoản bù trừ khác.

**Yêu cầu đầu ra:** Lập bảng trước/sau cho ba bên, phân biệt nghĩa vụ, tiền thực nhận và khoản hoàn. Viết bốn bước xử lý và các tham chiếu phải giữ giữa quyết định hủy, điều chỉnh nghĩa vụ, phiếu thu gốc và phiếu hoàn. Nêu vì sao không thể hoàn 500.000 đồng hoặc xóa phiếu thu gốc. Phân biệt trạng thái chờ hoàn với hoàn đã được xác nhận thành công.

### Bài 4 — Điều chỉnh kết quả trong chuỗi mã cũ

**Đầu vào:** Tại `CS-SIM-B4`, chuỗi đã được phê duyệt là `HS-SIM-B4-A` → `HS-SIM-B4-B` → `HS-SIM-B4-C`, phiên bản ánh xạ 5; mỗi mốc có quyết định lưu riêng. Kết quả `KQ-SIM-B4-01` phiên bản 1 đã phát hành từ chỉ định `CD-SIM-B4-01`, thuộc lượt `LK-SIM-B4-01`, ghi nhận ban đầu dưới mã A. Yêu cầu `DC-SIM-B4-01` đã được phê duyệt để sửa một nhãn hành chính, không có nội dung chẩn đoán/điều trị; `USER-SIM-B4-KQ` có quyền sửa và phát hành theo quy trình. Quy tắc bài tập là tạo phiên bản 2, ghi rõ thay thế phiên bản 1 và giữ nguyên bản 1. Mã thao tác `OP-SIM-B4-01` chống thực hiện lặp. Tài khoản tiếp nhận chỉ được xem dữ liệu tiếp nhận, không được xem nội dung hai phiên bản kết quả.

**Yêu cầu đầu ra:** Thiết kế năm tiêu chí nghiệm thu cho: chuỗi tra cứu; sửa đúng đối tượng và phiên bản; gửi lại cùng thao tác sau khi thành công; giới hạn quyền tiếp nhận; nhánh ngoại lệ nếu ánh xạ chuyển sang phiên bản 6 ở trạng thái tranh chấp trước khi ghi. Với nhánh ngoại lệ, giả định lần sửa chưa được ghi thành công. Liệt kê dấu vết đủ giải thích nguồn gốc bản mới mà không chép nội dung kết quả vào nhật ký tra cứu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Yêu cầu | Quyết định và mức hiển thị |
|---|---|
| Đủ phạm vi B1 | Mở phần tiếp nhận của `pid_sim_b1_c`, báo chuyển từ mã cũ sang `HS-SIM-B1-NEW`; không mở kết quả hoặc quyền sửa nguồn |
| Phạm vi B1-X | Không mở hồ sơ; phản hồi trung tính theo đề, không tiết lộ `pid_sim_b1_x`, mã chính hoặc việc hồ sơ đó tồn tại |
| Thiếu phạm vi | Chưa phân giải; yêu cầu bổ sung phạm vi hoặc chuyển xác minh phù hợp, không suy đoán B1 từ chuỗi mã |

Nhật ký tối thiểu có tài khoản/vai trò, thời điểm, phạm vi và loại mã nếu đã cung cấp, mã đầu vào, kết quả quyền, kết quả xử lý; khi được phép phân giải thì thêm tham chiếu đích, phiên bản 2 và `MG-SIM-B1-01`. Nhật ký được hạn chế quyền đọc. Hai chuỗi giống nhau không phải cùng định danh vì phạm vi cấp khác; biết mã không tạo quyền ở cơ sở X.

**Bài 2.**

1. Given hai lịch còn hiệu lực và cùng nguồn lực, When tra bằng mã cũ sau gộp, Then tìm được cả hai và cảnh báo giao nhau 10:15–10:20, không đánh đồng thành một lịch.
2. Given tiếp nhận không có quyền đổi hoặc hủy, When yêu cầu giải quyết xung đột, Then không hủy/đổi lịch bằng tài khoản này và chuyển người có thẩm quyền; vẫn giữ cả hai lịch ở trạng thái đã xác nhận. Số lượt mới là 0 vì tra cứu chưa phải tiếp nhận.
3. Given `EVT-SIM-B2-01` đã xử lý, When nhận lại cùng sự kiện, Then không thêm alias, lịch hoặc lượt; ghi nhận lần nhận lặp theo hợp đồng. Khóa chống lặp là mã sự kiện, không phải chỉ mã hồ sơ.

Giữ alias giúp nhìn ra xung đột, không đủ thẩm quyền tự bỏ một cam kết phục vụ.

**Bài 3.**

| Bên | Nghĩa vụ trước hủy | Tiền đã thực nhận trước hủy | Nghĩa vụ sau điều chỉnh được duyệt | Tiền hoàn theo quyết định |
|---|---:|---:|---:|---:|
| Người bệnh | 150.000 đồng | 150.000 đồng | 0 đồng | 150.000 đồng |
| Bảo hiểm | 300.000 đồng tạm phân bổ | 0 đồng | 0 đồng | 0 đồng |
| Bên khác | 50.000 đồng dự kiến | 0 đồng | 0 đồng | 0 đồng |
| Tổng | 500.000 đồng | 150.000 đồng | 0 đồng | 150.000 đồng |

Bốn bước: (1) phân giải mã cũ, kiểm tra lại quyền, trạng thái chưa thực hiện và hiệu lực `HUY-SIM-B3-01`; (2) ghi điều chỉnh giảm đúng các phần nghĩa vụ, liên kết `DV-SIM-B3-01` và quyết định, không ghi bảo hiểm đã trả; (3) lập yêu cầu/phiếu hoàn 150.000 đồng tham chiếu `PT-SIM-B3-01`, giữ mã lịch sử trên bản gốc và khóa chống lặp cho thao tác hoàn; (4) chỉ đánh dấu đã hoàn khi có xác nhận giao dịch thành công, đối soát số tiền hoàn và lưu người thực hiện, thời điểm, bằng chứng xác nhận.

Trước xác nhận, trạng thái là chờ hoàn 150.000 đồng và tiền thực nhận chưa được coi là đã trả lại. Sau xác nhận thành công, tiền thuần còn giữ cho dịch vụ là 0; không xóa giao dịch thu và hoàn. Không hoàn 500.000 đồng vì chỉ thực nhận 150.000 đồng, các phần còn lại chưa thu. Kết quả này dựa trên quyết định hủy đầy đủ đã cho, không phải hệ quả tự động của việc gộp mã.

**Bài 4.**

1. Given phiên bản 5 còn hiệu lực và tài khoản có quyền, When tra A hoặc B, Then đến C, đồng thời kiểm soát viên có quyền vẫn lần được từng quyết định A→B và B→C; không xóa mốc trung gian.
2. Given chỉ định, lượt, kết quả và `DC-SIM-B4-01` được kiểm tra đúng, When người có thẩm quyền xác nhận sửa, Then tạo đúng phiên bản 2 của `KQ-SIM-B4-01`, tham chiếu thay thế bản 1, lý do nhãn hành chính và phê duyệt; giữ bản 1 cùng dấu vết mã A. Không tạo chỉ định hoặc kết quả độc lập mới do đổi mã hồ sơ.
3. Given `OP-SIM-B4-01` đã hoàn tất, When gửi lại cùng thao tác, Then trả trạng thái đã xử lý phù hợp và không tạo phiên bản 3; có thể lưu lần nhận lặp riêng để kiểm tra.
4. Given tiếp nhận không có quyền kết quả, When tra A/B/C rồi yêu cầu nội dung bản 1 hoặc 2, Then không trả nội dung, không đưa nó vào thông báo lỗi hay nhật ký tra cứu. Quyền phân giải không phải quyền đọc phiên bản.
5. Given trước lúc ghi ánh xạ đã thành phiên bản 6 đang tranh chấp, When xác nhận sửa chưa từng thành công, Then dừng ghi/phát hành, đưa yêu cầu vào xử lý có thẩm quyền, không tạo bản 2 theo đích đã lỗi thời và không tự chọn A, B hoặc C. Giữ dấu vết lần thử; chỉ tiếp tục sau quyết định rõ ràng và kiểm tra lại toàn bộ điều kiện.

Dấu vết gồm mã đầu vào và phạm vi, các quyết định trong chuỗi, phiên bản ánh xạ dùng lúc kiểm tra, mã lượt/chỉ định/kết quả và số phiên bản, `DC-SIM-B4-01`, `OP-SIM-B4-01`, người sửa/phê duyệt/phát hành theo phân quyền, thời điểm, lý do và kết quả xử lý. Nội dung hai bản thuộc kho kết quả được kiểm soát quyền, không phải nhật ký tra cứu phổ thông.

</details>

## Câu hỏi tự kiểm tra

1. Một alias còn tra cứu được có đồng nghĩa hồ sơ nguồn được phép tiếp tục nhận lượt mới không? Vì sao?
2. Vì sao không thể phân giải chỉ bằng chuỗi mã hiển thị, kể cả khi cơ sở hiện chỉ có một phần mềm?
3. Khác biệt giữa “đã gộp tại hệ thống hồ sơ” và “đã đồng bộ hoàn tất” là gì?
4. Điều gì có thể sai nếu màn hình kiểm tra quyền và ánh xạ một lần lúc mở, nhưng không kiểm tra lại lúc ghi?
5. Tra mã cũ tìm được phiếu thu có chứng minh bên bảo hiểm đã xác nhận hoặc chi trả quyền lợi không?
6. Vì sao gộp hồ sơ không tự tạo phiên bản kết quả mới, còn sửa kết quả có phê duyệt thì cần dấu vết thay thế?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Alias là lối tra cứu đến đích, còn nguồn đã ngừng vận hành độc lập; mở lại nguồn để ghi sẽ tái tạo dữ liệu phân tán và giao dịch trùng.
2. Chuỗi có thể trùng giữa nơi cấp, loại mã hoặc hệ thống liên thông sau này. Cần phạm vi và quy tắc chuẩn hóa rõ ràng để không biến hai định danh khác nhau thành một.
3. Kết quả đầu chỉ chứng minh thay đổi ở hệ thống hồ sơ; kết quả sau cần xác nhận của các hệ thống thuộc phạm vi tích hợp và xử lý ngoại lệ. Một hệ thống vệ tinh chưa cập nhật vẫn có thể gửi mã cũ.
4. Đích, hiệu lực hoặc quyền có thể thay đổi trong lúc màn hình đang mở. Ghi theo trạng thái cũ có thể gắn giao dịch sai hồ sơ hoặc vượt quyền; phải xác thực lại trước khi ghi và dừng khi có tranh chấp.
5. Không. Phiếu thu chứng minh một giao dịch thu cụ thể, còn phân bổ tạm, xác nhận quyền lợi và tiền bảo hiểm đã trả là các trạng thái khác nhau. Alias chỉ nối định danh, không thay thế đối chiếu quyền lợi.
6. Gộp chỉ đổi quan hệ định danh, chưa có thay đổi nội dung kết quả nên không có căn cứ tạo bản mới. Khi sửa được phê duyệt, cần lưu bản cũ, bản thay thế, lý do và người có thẩm quyền để giải thích chính xác nội dung nào từng được phát hành.

</details>

## Checklist nghiệm thu

- [ ] Tra mã chính và mã cũ với đúng phạm vi trả về cùng đích có hiệu lực, không tạo thêm hồ sơ.
- [ ] Thử thiếu/sai phạm vi và một mã có hai đích hiện hành: hệ thống không tự chọn đích hoặc tự tạo hồ sơ để vượt lỗi.
- [ ] Thẻ cũ không cho phép ghi lượt mới độc lập vào hồ sơ nguồn; mã đã cấp không được tái cấp cho người khác.
- [ ] Khi được phép, giao diện thông báo chuyển từ mã cũ sang mã hiện dùng; khi không đủ quyền, phản hồi không xác nhận tồn tại hồ sơ hoặc lộ mã đích.
- [ ] Kiểm thử theo vai trò tiếp nhận, thu ngân và tài khoản tích hợp xác nhận alias không mở rộng quyền dữ liệu hoặc chức năng.
- [ ] Lịch xung đột vẫn giữ hai mã, trạng thái và lịch sử; không tự hủy lịch, sinh lượt, nhân đôi chỉ định hoặc cấp phát vì gộp danh tính.
- [ ] Phiếu thu, kết quả đã phát hành giữ dấu vết gốc; điều chỉnh hoặc cấp lại có tham chiếu bản trước, lý do và thẩm quyền riêng.
- [ ] Đối chiếu viện phí qua hai mã không nhân đôi khoản thu; tách rõ phần mỗi bên chịu, tiền đã nộp và quyền lợi mới tạm phân bổ.
- [ ] Ca hủy dịch vụ đã thu tiền truy được phiếu gốc mang mã cũ; khoản hoàn không vượt phần thực nhận được phép hoàn và không báo hoàn tất trước xác nhận.
- [ ] Thử lại sự kiện không tạo tác động lần hai; thông điệp ánh xạ cũ không ghi đè phiên bản mới; hệ thống chưa xác nhận được đưa vào danh sách đối soát.
- [ ] Kiểm thử gộp nối tiếp, vòng lặp và thay đổi ánh xạ giữa mở/ghi; ca tranh chấp dừng ghi có rủi ro, không xóa quyết định hoặc nhật ký cũ.
- [ ] Bằng chứng kiểm thử chỉ dùng dữ liệu giả lập; nhật ký lưu tham chiếu cần thiết, được phân quyền và không chứa bản sao nội dung kết quả hạn chế.

## Kết luận

Giữ mã hồ sơ cũ sau gộp là duy trì một đường nối có kiểm soát giữa giấy tờ, giao dịch lịch sử và hồ sơ hiện dùng. Thiết kế đạt yêu cầu khi mã cũ vẫn tra được đúng đích, không còn là nơi ghi nghiệp vụ độc lập, không bị cấp lại và không làm mất dấu vết gốc. Đồng thời, việc chuyển hướng phải giữ nguyên kiểm soát quyền, vòng đời riêng của lịch hẹn, lượt khám, chỉ định, kết quả và trách nhiệm thanh toán của từng bên.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây được đối chiếu theo bản FHIR R4 (4.0.1). Chúng hỗ trợ mô hình định danh và truy nguyên; không quy định thay cơ sở về phân quyền, lưu trữ, hoàn phí hay điều kiện quyền lợi bảo hiểm. Các bộ quy tắc và mã `SIM` trong bài là thiết kế thực hành, không phải bộ hồ sơ FHIR đã được chứng nhận tương thích.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): Tra phần “Patient record linking” và “Merging records”, đặc biệt liên kết `replaced-by`/`replaces` và chuỗi hồ sơ thay thế. R4 không bắt buộc di chuyển dữ liệu khi có liên kết; vì vậy phải đặc tả hành vi tra cứu và ghi giao dịch riêng.
2. [HL7 FHIR R4 — Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier): Tra phạm vi `system`, giá trị `value`, mục đích `use`, thời hạn `period` và nơi cấp `assigner`; dùng để phân biệt mã lịch sử có cấu trúc với chuỗi mã hoặc ghi chú tự do.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cách mô tả sự kiện truy cập, tác nhân, thời điểm, đối tượng và kết quả; đối chiếu yêu cầu bảo vệ tính toàn vẹn và hạn chế quyền đọc nhật ký khi thiết kế dấu vết tra mã cũ.
