# Từ cấp nguồn đến firmware: POST, BIOS và UEFI

Khi nhấn nút nguồn, máy tính chưa thể chạy ngay hệ điều hành. Trước tiên, bộ nguồn và bo mạch chủ phải đưa phần cứng về trạng thái ổn định; CPU bắt đầu thực thi mã khởi tạo; firmware kiểm tra và cấu hình những thiết bị thiết yếu; cuối cùng firmware tìm chương trình khởi động để chuyển quyền điều khiển cho bộ nạp khởi động của hệ điều hành.

Chuỗi công việc này thường được gọi chung là **quá trình khởi động (boot process)**. Trên máy tính cá nhân, firmware thường thuộc một trong hai thế hệ giao diện: BIOS kiểu cũ hoặc UEFI hiện đại. POST là nhóm kiểm tra phần cứng trong giai đoạn khởi tạo, có thể diễn ra qua nhiều bước của firmware. Hiểu rõ các phần này giúp giải thích vì sao máy có thể bật đèn nhưng không POST, POST thành công nhưng không tìm thấy hệ điều hành, hoặc hiển thị thông báo lỗi trước khi hệ điều hành xuất hiện.

## 1. Firmware nằm ở đâu và làm nhiệm vụ gì?

**Firmware** là phần mềm cấp thấp được lưu trong bộ nhớ không mất dữ liệu, thường là chip flash trên bo mạch chủ hoặc trong thiết bị. Khi bật máy, firmware là một trong những đoạn mã đầu tiên mà CPU thực thi. Nó cung cấp các bước khởi tạo phần cứng và một môi trường để chọn, nạp chương trình khởi động.

Trên máy tính cá nhân hiện đại, firmware hệ thống thường được lưu trong chip SPI flash. Người dùng có thể cập nhật firmware bằng công cụ do nhà sản xuất cung cấp. Firmware có thể chứa mã cho nhiều thành phần nền tảng như CPU, chipset, bộ điều khiển bộ nhớ và các giao diện thiết bị. Cách tổ chức cụ thể phụ thuộc nhà sản xuất bo mạch chủ và nền tảng phần cứng.

Firmware không phải hệ điều hành. Ở thời điểm firmware bắt đầu chạy, kernel và các dịch vụ hệ điều hành chưa được nạp. Firmware thực hiện những công việc cần thiết để máy có thể tìm và bàn giao cho chương trình khởi động tiếp theo.

## 2. Từ nút nguồn đến lệnh đầu tiên của CPU

Trên một máy tính để bàn dùng bộ nguồn ATX, chuỗi khởi đầu có thể được mô tả như sau:

1. **Nhận yêu cầu bật nguồn:** khi người dùng nhấn nút nguồn, mạch điều khiển trên bo mạch chủ nhận tín hiệu và yêu cầu bộ nguồn bật các đường điện chính. Nút nguồn thường không cấp điện trực tiếp cho CPU.
2. **Ổn định các đường điện:** bộ nguồn đưa các mức điện áp cần thiết lên bo mạch chủ. Mạch nguồn trên bo mạch tiếp tục tạo ra các mức điện áp phù hợp cho CPU, RAM và những thành phần khác.
3. **Báo nguồn đã ổn định:** khi các đường điện đạt điều kiện hoạt động, bộ nguồn có thể phát tín hiệu `PWR_OK` (Power Good). Mạch điều khiển nền tảng phối hợp tín hiệu nguồn, xung nhịp và tín hiệu reset để cho phép CPU bắt đầu hoạt động.
4. **CPU rời trạng thái reset:** CPU bắt đầu lấy lệnh tại địa chỉ khởi động được kiến trúc quy định. Với PC dùng kiến trúc x86, CPU bắt đầu tại reset vector ở vùng địa chỉ vật lý gần đỉnh không gian địa chỉ 32-bit; firmware được ánh xạ để mã khởi đầu có thể thực thi từ vị trí này.
5. **Chạy mã firmware ban đầu:** CPU thực thi đoạn mã khởi tạo nền tảng. Firmware thiết lập những điều kiện tối thiểu để có thể tiếp tục cấu hình CPU, chipset, bộ nhớ và các thiết bị.

Đây là mô hình khái quát. Máy tính xách tay, máy chủ, hệ thống nhúng và các kiến trúc CPU khác có thể dùng bộ điều khiển nguồn, trình tự reset và địa chỉ khởi đầu khác nhau. Ví dụ về reset vector x86 không áp dụng cho mọi loại máy tính.

```mermaid
flowchart TD
    A[Nhấn nút nguồn] --> B[Bo mạch chủ yêu cầu bộ nguồn bật]
    B --> C[Các đường điện ổn định]
    C --> D[Tín hiệu nguồn tốt và điều kiện reset được đáp ứng]
    D --> E[CPU rời reset và lấy lệnh tại reset vector]
    E --> F[Thực thi mã firmware]
    F --> G[Khởi tạo nền tảng và kiểm tra phần cứng]
    G --> H[Chọn thiết bị khởi động]
    H --> I[Nạp bootloader hoặc ứng dụng khởi động]
    I --> J[Chuyển quyền điều khiển cho hệ điều hành]
```

## 3. POST: kiểm tra phần cứng khi khởi động

**POST (Power-On Self-Test)** là nhóm kiểm tra mà firmware thực hiện khi khởi động để xác định các thành phần thiết yếu có hoạt động đủ tốt để tiếp tục hay không. POST không phải một bài kiểm tra duy nhất với danh sách cố định cho mọi máy. Các phép kiểm tra và thời điểm thực hiện phụ thuộc nền tảng, nhà sản xuất và cấu hình firmware; một số bước khởi tạo và kiểm tra có thể xen kẽ nhau.

Những thành phần thường được kiểm tra hoặc khởi tạo gồm:

- **CPU và nền tảng:** kiểm tra điều kiện khởi tạo bộ xử lý, chipset và những chức năng nền tảng cần thiết.
- **Bộ nhớ RAM:** phát hiện mô-đun nhớ, đọc thông tin cấu hình từ SPD, thiết lập tham số và thực hiện memory training. Firmware có thể chạy một số phép kiểm tra bộ nhớ, nhưng POST thông thường không đồng nghĩa với việc đã kiểm tra toàn bộ RAM theo mọi mẫu lỗi.
- **Đồ họa và thiết bị hiển thị:** khởi tạo bộ điều hợp đồ họa hoặc thiết bị hiển thị để firmware có thể đưa thông báo ra màn hình.
- **Thiết bị và bộ điều khiển:** nhận diện các bộ điều khiển lưu trữ, bàn phím, cổng kết nối và những thiết bị cần thiết cho bước khởi động.
- **Cấu hình nền tảng:** áp dụng các thiết lập firmware, cấu hình xung nhịp và bật những chức năng phần cứng theo chính sách của hệ thống.

Nếu một thành phần quan trọng không thể khởi tạo, firmware có thể dừng quá trình, hiển thị mã lỗi hoặc phát tín hiệu chẩn đoán. Nếu các bước cần thiết thành công, firmware tiếp tục đến giai đoạn tìm thiết bị khởi động.

### Tín hiệu POST và cách đọc lỗi

Tùy bo mạch chủ, thông tin chẩn đoán có thể xuất hiện dưới dạng:

- **Thông báo trên màn hình:** chẳng hạn lỗi bộ nhớ, CPU hoặc không tìm thấy thiết bị khởi động.
- **Đèn chẩn đoán:** một số bo mạch có các đèn CPU, DRAM, VGA và BOOT. Đèn dừng sáng ở một vị trí có thể gợi ý bước đang gặp lỗi.
- **Mã POST:** một số bo mạch hoặc máy chủ hiển thị mã hex để chỉ bước kiểm tra hoặc khởi tạo.
- **Mã âm thanh (beep code):** loa hệ thống phát một chuỗi tiếng bíp theo quy ước của nhà sản xuất firmware hoặc máy tính.

Không có một bảng mã beep hoặc mã POST dùng chung cho mọi hãng. Cần tra tài liệu của đúng mẫu máy hoặc bo mạch chủ. Việc máy không phát tiếng bíp cũng không đủ để kết luận POST đã thành công, vì nhiều máy không có loa hệ thống hoặc dùng phương thức chẩn đoán khác.

## 4. BIOS kiểu cũ khởi động máy như thế nào?

**BIOS (Basic Input/Output System)** là firmware theo mô hình PC truyền thống. BIOS cung cấp các dịch vụ cơ bản để khởi tạo phần cứng và hỗ trợ chương trình khởi động. Trong đường khởi động kiểu legacy phổ biến, BIOS thực hiện POST, chọn thiết bị theo thứ tự khởi động, đọc vùng khởi động ban đầu từ thiết bị và chuyển quyền điều khiển cho mã khởi động đó.

Với ổ đĩa dùng sơ đồ phân vùng MBR (Master Boot Record), đường đi thường gặp là:

1. BIOS chọn ổ đĩa theo thứ tự khởi động đã cấu hình.
2. BIOS đọc sector khởi động đầu tiên của ổ đĩa, thường là MBR, vào vùng nhớ được quy ước (thường tại địa chỉ vật lý `0x7C00` trên PC tương thích IBM PC).
3. BIOS chuyển quyền điều khiển cho mã khởi động trong sector đó.
4. Mã MBR tìm phân vùng phù hợp hoặc nạp bước tiếp theo của bootloader.
5. Bootloader tiếp tục nạp kernel và các thành phần cần thiết của hệ điều hành.

MBR truyền thống có không gian nhỏ cho mã khởi động và bảng phân vùng. Vì vậy, bootloader thường cần nhiều giai đoạn: mã trong MBR nạp phần mã lớn hơn ở vị trí khác, rồi phần đó mới tìm và nạp kernel. Cách triển khai cụ thể tùy hệ điều hành và bootloader.

BIOS legacy thường cung cấp dịch vụ thông qua các ngắt phần mềm, ví dụ dịch vụ truy cập đĩa `INT 13h`. Bootloader có thể sử dụng các dịch vụ này ở giai đoạn đầu, trước khi tự thiết lập các cơ chế truy cập thiết bị của mình. BIOS truyền thống hoạt động trong môi trường khởi động 16-bit của PC; đây là một khác biệt lớn so với mô hình ứng dụng EFI của UEFI.

## 5. UEFI: firmware hiện đại và Boot Manager

**UEFI (Unified Extensible Firmware Interface)** là đặc tả giao diện giữa firmware nền tảng và phần mềm khởi động. Trên máy tính hiện đại, người dùng thường gọi firmware là “BIOS” theo thói quen, nhưng phần lớn hệ thống mới thực tế dùng firmware UEFI. UEFI không chỉ là một giao diện cài đặt có đồ họa; nó định nghĩa cách firmware cung cấp dịch vụ, quản lý thiết bị và nạp chương trình EFI.

Một cách mô tả kiến trúc firmware UEFI/PI thường chia quá trình thành các pha sau. Tên pha giúp hiểu luồng công việc; chi tiết triển khai và mức độ hiện diện của từng pha tùy nền tảng.

| Pha | Vai trò chính |
| --- | --- |
| SEC (Security) | Điểm vào rất sớm sau reset; thiết lập môi trường tối thiểu và chuyển sang pha khởi tạo trước khi DRAM sẵn sàng. |
| PEI (Pre-EFI Initialization) | Khởi tạo phần cứng thiết yếu, đặc biệt là bộ nhớ, để tạo môi trường chạy ổn định hơn. |
| DXE (Driver Execution Environment) | Nạp các driver và dịch vụ UEFI, phát hiện và cấu hình nhiều thiết bị nền tảng. |
| BDS (Boot Device Selection) | Áp dụng chính sách khởi động, chọn mục khởi động và chuyển sang chương trình khởi động được chọn. |
| TSL (Transient System Load) | Giai đoạn chương trình khởi động hoặc bộ nạp hệ điều hành sử dụng các dịch vụ boot của UEFI. |
| RT (Runtime) | Các dịch vụ UEFI được giữ lại để hệ điều hành có thể gọi sau khi rời môi trường boot, nếu nền tảng và hệ điều hành hỗ trợ. |

Trong quá trình khởi động UEFI, **Boot Manager** đọc các biến khởi động được lưu trong bộ nhớ biến không mất dữ liệu của firmware. Các biến thường gặp gồm:

- `BootOrder`: thứ tự ưu tiên của các mục khởi động.
- `Boot####`: mô tả một mục khởi động, thường chứa đường dẫn thiết bị và đường dẫn tới ứng dụng EFI.
- `BootNext`: yêu cầu thử một mục khởi động cụ thể trong lần khởi động kế tiếp.

Firmware có thể tìm ứng dụng khởi động trên **EFI System Partition (ESP)** của ổ đĩa. ESP thường được định dạng FAT và chứa các tệp thực thi EFI, ví dụ bootloader của hệ điều hành. Firmware nạp ứng dụng EFI phù hợp với kiến trúc nền tảng rồi chuyển quyền điều khiển cho ứng dụng đó. UEFI cũng có thể hỗ trợ khởi động từ mạng hoặc các thiết bị khác nếu firmware có driver và cấu hình tương ứng.

Khi bootloader đã nạp kernel và chuẩn bị môi trường hệ điều hành, nó gọi dịch vụ `ExitBootServices` để kết thúc giai đoạn sử dụng các boot service của UEFI và bàn giao quyền quản lý phần lớn tài nguyên nền tảng cho hệ điều hành. Một số runtime service của UEFI có thể tiếp tục được sử dụng sau đó, chẳng hạn dịch vụ thời gian hoặc biến firmware, tùy hệ điều hành và nền tảng.

## 6. So sánh BIOS legacy và UEFI

| Khía cạnh | BIOS legacy | UEFI |
| --- | --- | --- |
| Mô hình khởi động | Firmware chọn thiết bị và chuyển quyền điều khiển cho mã khởi động trong sector | Firmware Boot Manager chọn và nạp ứng dụng EFI |
| Giao diện phần mềm | Các dịch vụ BIOS truyền thống, thường qua ngắt như `INT 13h` | Giao thức, driver và dịch vụ được định nghĩa bởi UEFI |
| Môi trường ban đầu trên PC | Mô hình PC legacy 16-bit | Môi trường thực thi EFI theo kiến trúc firmware, thường là 32-bit hoặc 64-bit trên PC hiện đại |
| Phân vùng thường gặp | MBR | GPT cùng EFI System Partition |
| Mục khởi động | Thường phụ thuộc thứ tự thiết bị | Có các mục khởi động lưu trong biến firmware như `BootOrder` và `Boot####` |
| Khả năng mở rộng | Hạn chế theo mô hình BIOS truyền thống | Có driver và ứng dụng EFI, hỗ trợ nhiều kiểu thiết bị khởi động |
| Bảo vệ khởi động | Không có Secure Boot chuẩn của UEFI | Có thể hỗ trợ Secure Boot để xác minh chữ ký thành phần khởi động theo chính sách tin cậy |

MBR thường đi cùng BIOS legacy và GPT thường đi cùng UEFI, nhưng đây là cách kết hợp phổ biến chứ không nên xem là quy tắc tuyệt đối cho mọi firmware và hệ điều hành. Một số firmware UEFI có Compatibility Support Module (CSM) để chạy đường khởi động legacy. CSM giúp tương thích với phần mềm cũ nhưng có thể làm mất khả năng sử dụng một số tính năng UEFI như Secure Boot trong cấu hình đó.

### Secure Boot bảo vệ điều gì?

**Secure Boot** là cơ chế của UEFI dùng chính sách khóa và chữ ký để kiểm tra ứng dụng EFI trước khi cho phép chúng chạy. Firmware có thể tin cậy bootloader được ký bởi một khóa được chấp nhận, đồng thời từ chối thành phần có chữ ký bị thu hồi hoặc không đáp ứng chính sách.

Secure Boot giúp giảm nguy cơ mã độc thay thế bootloader trước khi hệ điều hành khởi động. Tuy nhiên, nó không mã hóa dữ liệu trên ổ đĩa, không thay thế cập nhật firmware và không tự bảo vệ mọi thành phần trong hệ thống. Secure Boot cũng khác **Measured Boot**: Secure Boot thực thi chính sách cho phép hoặc từ chối, còn Measured Boot ghi lại phép đo các thành phần khởi động để một thành phần tin cậy khác, chẳng hạn TPM, có thể kiểm tra trạng thái sau đó.

## 7. Thiết lập firmware, NVRAM và pin CMOS

Người dùng có thể mở màn hình cấu hình firmware để thay đổi thứ tự khởi động, bật/tắt Secure Boot, cấu hình thiết bị, bật ảo hóa phần cứng hoặc điều chỉnh một số tham số hiệu năng. Trên máy UEFI, màn hình này thường vẫn được nhà sản xuất gọi là “BIOS Setup”.

Các thiết lập có thể được lưu trong biến firmware ở bộ nhớ không mất dữ liệu (NVRAM hoặc vùng lưu trữ tương đương). Trên PC truyền thống, một phần thiết lập BIOS thường gắn với CMOS RAM và được duy trì bằng pin RTC/CMOS. Ở hệ thống hiện đại, pin thường có vai trò duy trì đồng hồ thời gian thực; nhiều thiết lập UEFI được lưu trong flash hoặc vùng lưu trữ không mất dữ liệu riêng. Vì vậy, tháo pin không nhất thiết xóa mọi thiết lập trên mọi bo mạch chủ.

Nếu ngày giờ liên tục bị đặt lại hoặc firmware báo mất cấu hình sau khi rút điện, pin RTC yếu có thể là một nguyên nhân. Nếu thay đổi thứ tự boot không được giữ lại, cần xem xét cả pin, cơ chế lưu biến firmware và chính sách quản lý của thiết bị.

## 8. Đọc triệu chứng để xác định giai đoạn gặp lỗi

Vị trí máy dừng lại thường giúp khoanh vùng vấn đề. Bảng dưới đây chỉ đưa ra hướng kiểm tra ban đầu; một triệu chứng có thể do nhiều nguyên nhân.

| Triệu chứng | Giai đoạn có thể liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Không có đèn, quạt hoặc dấu hiệu cấp nguồn | Nguồn điện và mạch điều khiển nguồn | Kiểm tra ổ cắm, dây nguồn, công tắc PSU, đầu cấp nguồn bo mạch chủ và nguồn CPU. |
| Quạt quay nhưng đèn DRAM hoặc CPU báo lỗi | Khởi tạo nền tảng hoặc POST | Kiểm tra lắp đặt RAM/CPU, đầu cấp nguồn, cấu hình tương thích và mã chẩn đoán theo tài liệu bo mạch. |
| POST hoàn tất nhưng báo không tìm thấy thiết bị khởi động | Boot Manager hoặc thiết bị lưu trữ | Kiểm tra ổ đĩa có được nhận diện, thứ tự boot, mục UEFI boot, ESP và bootloader. |
| Có menu firmware nhưng hệ điều hành không chạy | Giai đoạn nạp bootloader hoặc kernel | Kiểm tra mục boot, tệp bootloader, cấu hình Secure Boot và tình trạng hệ điều hành. |
| Ngày giờ hoặc một số thiết lập bị mất sau khi ngắt điện | RTC hoặc vùng lưu cấu hình firmware | Kiểm tra pin RTC và cơ chế lưu thiết lập của đúng mẫu máy. |

Khi xử lý lỗi POST, nên bắt đầu bằng cấu hình tối thiểu và thay đổi từng yếu tố một: ngắt nguồn trước khi tháo lắp linh kiện, kiểm tra các đầu cắm, thử cấu hình RAM theo hướng dẫn của bo mạch và ghi lại mã đèn hoặc mã POST. Không nên suy diễn từ một mã lỗi chung trên Internet vì cùng một mã có thể mang ý nghĩa khác nhau giữa các nhà sản xuất.

## 9. Một lượt khởi động hoàn chỉnh diễn ra ra sao?

Hãy hình dung một máy tính UEFI có ổ SSD chứa hệ điều hành:

1. Người dùng nhấn nút nguồn. Bo mạch chủ yêu cầu bộ nguồn cấp điện; các đường điện ổn định và CPU được nhả reset.
2. CPU bắt đầu thực thi firmware từ reset vector. Firmware khởi tạo CPU, bộ điều khiển bộ nhớ và RAM; sau đó tiếp tục cấu hình các thiết bị nền tảng.
3. Các bước POST và khởi tạo thiết bị hoàn tất đủ để firmware tiếp tục. Firmware phát hiện bộ điều khiển lưu trữ và ổ SSD.
4. UEFI Boot Manager đọc `BootOrder`, chọn mục khởi động của hệ điều hành và tìm tệp bootloader tương ứng trên ESP.
5. Firmware nạp ứng dụng EFI. Bootloader đọc cấu hình khởi động, nạp kernel cùng các thành phần cần thiết rồi gọi `ExitBootServices` khi sẵn sàng bàn giao.
6. Kernel tiếp quản CPU, bộ nhớ và thiết bị theo kiến trúc hệ điều hành; các dịch vụ và tiến trình hệ thống bắt đầu hoạt động.

Điều quan trọng là các giai đoạn có trách nhiệm khác nhau. POST trả lời câu hỏi phần cứng có khởi tạo đủ để tiếp tục hay không; Boot Manager trả lời câu hỏi sẽ chạy chương trình khởi động nào; bootloader và kernel chịu trách nhiệm đưa hệ điều hành vào hoạt động.

## 10. Những điểm cần nhớ

- Firmware là phần mềm cấp thấp được lưu trong bộ nhớ không mất dữ liệu và chạy trước hệ điều hành.
- Trình tự cấp nguồn, ổn định điện áp, reset và khởi chạy CPU phụ thuộc nền tảng; ví dụ reset vector x86 chỉ áp dụng cho hệ thống x86.
- POST là nhóm kiểm tra và khởi tạo phần cứng trong quá trình firmware khởi động. Nội dung và mã chẩn đoán thay đổi theo nhà sản xuất.
- BIOS legacy thường chuyển quyền điều khiển cho mã khởi động trong sector của thiết bị; UEFI Boot Manager nạp ứng dụng EFI từ thiết bị hoặc nguồn khởi động được hỗ trợ.
- UEFI thường kết hợp GPT và EFI System Partition, đồng thời có thể cung cấp Secure Boot để xác minh thành phần khởi động theo chính sách tin cậy.
- Firmware chỉ chuẩn bị nền tảng và nạp chương trình khởi động. Bootloader tiếp tục nạp kernel, sau đó hệ điều hành mới tiếp quản hệ thống.
