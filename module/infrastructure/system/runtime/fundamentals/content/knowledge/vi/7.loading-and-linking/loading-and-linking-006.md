# Phân giải sớm, phân giải lười và chi phí của lần gọi đầu tiên

Khi một chương trình gọi hàm hoặc truy cập dữ liệu nằm trong một thành phần khác, hệ thống phải xác định **tham chiếu đó thực sự trỏ tới đối tượng nào và ở địa chỉ nào**. Công việc này được gọi là **phân giải symbol (symbol resolution)**. Tùy thiết kế, hệ thống có thể giải quyết tham chiếu từ sớm, trước khi ứng dụng bắt đầu phục vụ, hoặc trì hoãn một số tham chiếu cho đến khi chúng được sử dụng lần đầu.

Hai cách tổ chức thường được nhắc đến là **phân giải sớm (eager/early binding)** và **phân giải lười (lazy binding)**. Chúng phân bổ chi phí vào những thời điểm khác nhau: phân giải sớm thường làm tăng công việc khởi động; phân giải lười có thể giảm việc phải làm ban đầu nhưng khiến lần gọi đầu tiên của một hàm phải chịu thêm chi phí.

Bài học thuộc chương **Nạp mã và liên kết** của **RUNTIME_FUNDAMENTALS**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ về GOT/PLT và dynamic linker mô tả một cách triển khai phổ biến trên hệ sinh thái ELF; nền tảng khác có thể dùng cơ chế tương đương với tên gọi và chi tiết khác.

## 1. Vì sao phải phân giải symbol?

Khi tạo một chương trình từ nhiều thành phần, một đoạn mã có thể tham chiếu tới:

- Hàm nằm trong một object file khác.
- Dữ liệu được cung cấp bởi một thư viện.
- Hàm hệ thống hoặc API của nền tảng.
- Một plugin hoặc module được nạp động.
- Một biểu tượng được cung cấp bởi chương trình chủ hoặc thành phần mở rộng.

Trong lúc biên dịch một thành phần riêng lẻ, địa chỉ cuối cùng của đối tượng đích có thể chưa được biết. **Symbol** là tên logic đại diện cho hàm, biến hoặc đối tượng cần liên kết; **symbol resolution** là quá trình tìm định nghĩa phù hợp và xác định đích tham chiếu.

Ví dụ, một dịch vụ gọi hàm `write_record` trong thư viện lưu trữ. Khi tạo object file của dịch vụ, compiler có thể chỉ ghi nhận rằng có một tham chiếu tới symbol `write_record`. Sau đó linker hoặc dynamic linker phải xác định định nghĩa nào đáp ứng tham chiếu đó.

### Những việc thường tham gia vào quá trình phân giải

1. Xác định tên symbol cần tìm và loại tham chiếu (hàm, dữ liệu, symbol yếu/mạnh hoặc loại đặc thù).
2. Xác định phạm vi tìm kiếm: executable, thư viện phụ thuộc, module đã nạp hoặc namespace liên kết.
3. Áp dụng quy tắc về thứ tự tìm kiếm, visibility, phiên bản symbol và ABI nếu nền tảng hỗ trợ.
4. Tìm định nghĩa phù hợp và xác định địa chỉ hoặc cách truy cập.
5. Cập nhật vị trí tham chiếu, relocation hoặc ô bảng gián tiếp theo quy tắc của định dạng.

Phân giải symbol không chỉ là tìm một chuỗi tên. Hai thành phần có thể cùng khai báo tên giống nhau nhưng khác phiên bản giao diện, visibility hoặc quy tắc liên kết; hệ thống cần chọn đúng định nghĩa theo hợp đồng.

## 2. Phân biệt liên kết tĩnh, liên kết động và thời điểm phân giải

**Liên kết tĩnh (static linking)** và **liên kết động (dynamic linking)** nói về cách các thành phần được kết hợp với chương trình. **Phân giải sớm và phân giải lười** nói về thời điểm giải quyết một số tham chiếu. Hai trục này liên quan nhưng không đồng nghĩa.

| Cách tổ chức | Điều gì xảy ra? | Khi nào cần phân giải? |
| --- | --- | --- |
| Liên kết tĩnh | Linker kết hợp mã/thư viện cần thiết vào tạo tác đầu ra | Phần lớn tham chiếu được giải quyết ở link time |
| Liên kết động với phân giải sớm | Các thư viện được nạp và những tham chiếu cần thiết được giải quyết trước khi ứng dụng đi vào hoạt động chính | Thường trong quá trình nạp/khởi tạo |
| Liên kết động với phân giải lười | Một số tham chiếu hàm được để lại qua stub/bảng gián tiếp và chỉ giải quyết khi được gọi lần đầu | Tại lần sử dụng đầu tiên của từng symbol |
| Nạp module/plugin theo yêu cầu | Chương trình chủ yêu cầu nạp một thành phần khi cần | Nạp module và giải quyết các tham chiếu của nó tại thời điểm yêu cầu; bên trong module vẫn có thể dùng eager hoặc lazy binding |

Liên kết tĩnh không phải một dạng lazy binding: nó thường giải quyết tham chiếu khi xây dựng tạo tác, trước khi chạy. Tương tự, **nạp thư viện động không tự động có nghĩa mọi symbol trong thư viện được phân giải lười**. Loader có thể nạp các phụ thuộc và phân giải hầu hết tham chiếu ngay từ đầu, chỉ trì hoãn một nhóm tham chiếu hàm nếu chế độ đó được hỗ trợ và bật.

## 3. Phân giải sớm (eager/early binding)

Với **phân giải sớm**, hệ thống giải quyết tham chiếu cần thiết trước khi ứng dụng bắt đầu xử lý công việc thông thường. Trong liên kết động, dynamic linker có thể tìm các symbol và điền địa chỉ đích vào các vị trí relocation hoặc bảng gián tiếp trong quá trình nạp.

### Luồng xử lý khái quát

```mermaid
flowchart TD
    A["Yêu cầu khởi chạy ứng dụng"] --> B["Loader ánh xạ executable và thư viện"]
    B --> C["Dynamic linker đọc tham chiếu / relocation"]
    C --> D["Tìm symbol và chọn định nghĩa phù hợp"]
    D --> E["Ghi địa chỉ đích vào vị trí/bảng liên kết"]
    E --> F{"Tất cả tham chiếu bắt buộc hợp lệ?"}
    F -->|Có| G["Hoàn tất khởi tạo liên kết"]
    F -->|Không| H["Báo lỗi nạp / liên kết"]
    G --> I["Chuyển quyền điều khiển vào ứng dụng"]
```

### Đặc điểm

- Chi phí phân giải được trả sớm, thường tập trung vào giai đoạn khởi động hoặc nạp module.
- Lỗi thiếu symbol hoặc không tương thích có thể xuất hiện trước khi ứng dụng nhận yêu cầu.
- Những lần gọi sau không phải đi qua bước tìm symbol lần đầu cho các tham chiếu đã giải quyết.
- Thời gian khởi động có thể tăng khi có nhiều thư viện hoặc nhiều relocation cần xử lý.
- Một số tham chiếu không bao giờ được sử dụng vẫn có thể bị phân giải và tiêu tốn công khởi động.

**Eager binding không có nghĩa mọi công việc đều hoàn tất trước khi ứng dụng chạy.** Một số module có thể được nạp sau theo yêu cầu; một số symbol có thể chỉ được biết khi plugin xuất hiện; khởi tạo dữ liệu hoặc kết nối dịch vụ bên ngoài vẫn có thể diễn ra muộn hơn.

## 4. Phân giải lười (lazy binding)

Với **lazy binding**, một số tham chiếu hàm chưa được tìm và gắn địa chỉ đích ngay trong quá trình khởi động. Thay vào đó, mã gọi đi qua một stub hoặc cơ chế gián tiếp. Ở lần gọi đầu tiên, bộ phân giải tra cứu symbol, cập nhật vị trí liên kết và chuyển điều khiển tới hàm thực tế.

Các lần gọi tiếp theo có thể đi qua cùng ô bảng đã được cập nhật và chuyển tới đích mà không phải thực hiện lại toàn bộ tra cứu symbol.

### Luồng xử lý khái quát

```mermaid
sequenceDiagram
    participant A as Mã ứng dụng
    participant P as Stub / PLT
    participant R as Resolver / dynamic linker
    participant G as Ô bảng địa chỉ
    participant F as Hàm thư viện
    A->>P: Gọi hàm lần đầu
    P->>R: Chưa có địa chỉ đích, yêu cầu phân giải
    R->>R: Tìm symbol và kiểm tra quy tắc liên kết
    R->>G: Ghi địa chỉ hàm đích
    R->>F: Chuyển quyền điều khiển
    F-->>A: Trả kết quả
    Note over A,G: Lần gọi tiếp theo
    A->>P: Gọi cùng hàm
    P->>G: Đọc địa chỉ đã được cập nhật
    G->>F: Chuyển trực tiếp tới đích theo cơ chế stub
    F-->>A: Trả kết quả
```

Đây là mô hình khái niệm của một cơ chế lazy binding kiểu PLT/GOT. Thứ tự lệnh, cách lưu địa chỉ và việc resolver có được gọi trực tiếp hay thông qua nhiều stub phụ thuộc nền tảng.

### Đặc điểm

- Ứng dụng có thể khởi động mà chưa phân giải những hàm chưa được gọi.
- Nếu một symbol không bao giờ được dùng, hệ thống có thể tránh chi phí phân giải cho symbol đó.
- Lần gọi đầu tiên của mỗi symbol được trì hoãn có thể chậm hơn các lần gọi tiếp theo.
- Lỗi không tìm thấy symbol có thể xuất hiện muộn, đúng lúc đường thực thi lần đầu chạm tới symbol đó.
- Resolver và bảng liên kết phải xử lý an toàn khi có nhiều luồng cùng gọi symbol lần đầu.

Lazy binding thường áp dụng cho tham chiếu hàm trong một số mô hình liên kết động. **Không nên mặc định mọi relocation dữ liệu hoặc mọi loại symbol đều có thể phân giải lười.** Dữ liệu cần địa chỉ trước khi sử dụng thường phải được giải quyết theo quy tắc phù hợp của định dạng.

## 5. Ví dụ GOT/PLT: vì sao lần gọi đầu tiên có thêm chi phí?

Trong hệ sinh thái ELF trên nhiều nền tảng, mã trong một module có thể gọi hàm bên ngoài qua **Procedure Linkage Table (PLT)** và **Global Offset Table (GOT)**:

- PLT cung cấp stub để mã gọi tới hàm ngoài module.
- GOT chứa ô địa chỉ mà stub hoặc mã PIC sử dụng.
- Dynamic linker/resolver xác định symbol và cập nhật ô liên quan khi cần.

Một ô GOT dành cho lời gọi lazy ban đầu có thể hướng tới đường resolver. Sau khi phân giải, ô đó được cập nhật để các lần gọi tiếp theo chuyển tới hàm thực tế. Đây là cách trì hoãn tra cứu symbol mà không cần sửa mọi lệnh gọi ở các nơi khác.

### Trước và sau lần gọi đầu

```text
Trước khi phân giải:
  Mã gọi -> PLT stub -> đường resolver
                         |
                         +-> tìm symbol -> xác định địa chỉ đích

Sau khi phân giải:
  Mã gọi -> PLT stub -> ô GOT đã cập nhật -> hàm đích
```

Trong một số triển khai, stub vẫn có thêm một bước gián tiếp ở các lần gọi sau. Vì vậy, “đã phân giải” không đồng nghĩa lời gọi sau có chi phí bằng hệt một lời gọi nội bộ trực tiếp; nó chỉ bỏ qua phần tra cứu symbol/resolver ban đầu.

Các định dạng khác có thể dùng import address table, thunk, import stub hoặc cơ chế liên kết riêng. Tên PLT/GOT là thuật ngữ cụ thể, không phải yêu cầu chung của mọi runtime.

## 6. Những thành phần tạo nên chi phí lần gọi đầu tiên

Không phải toàn bộ độ trễ lần gọi đầu đều là chi phí symbol resolution. Khi một hàm được gọi lần đầu, thời gian đo được có thể bao gồm:

1. **Đường gọi gián tiếp ban đầu:** đi qua stub hoặc bảng liên kết thay vì tới đích đã biết.
2. **Kích hoạt resolver:** chuyển quyền điều khiển vào dynamic linker hoặc thành phần phân giải.
3. **Tìm symbol:** tra cứu các bảng symbol trong phạm vi liên kết và áp dụng quy tắc thứ tự, visibility, phiên bản.
4. **Xác định địa chỉ:** tính địa chỉ đích dựa trên image đã nạp, load base và relocation cần thiết.
5. **Cập nhật trạng thái liên kết:** ghi địa chỉ vào ô bảng hoặc vị trí phù hợp; có thể cần đồng bộ khi nhiều luồng cùng đến lần đầu.
6. **Chi phí bộ nhớ và cache:** các bảng hoặc mã resolver có thể chưa nằm trong cache CPU; có thể phát sinh page fault hoặc truy cập bộ nhớ bổ sung.
7. **Khởi tạo hàm/thành phần lần đầu:** hàm được gọi có thể tự khởi tạo cấu trúc nội bộ, cache, kết nối hoặc dữ liệu lười.
8. **Công việc nghiệp vụ thật:** hàm có thể thực hiện nhiều I/O hoặc tính toán ngay trong lần gọi đầu.

Do đó, một phép đo “lần gọi đầu chậm” **chưa đủ chứng minh nguyên nhân là lazy binding**. Cần tách thời gian resolver khỏi thời gian khởi tạo thư viện, nạp trang, tạo kết nối hoặc xử lý nghiệp vụ.

### Phân biệt các loại chi phí

| Thành phần chi phí | Có thể xuất hiện khi nào? | Có nhất thiết do lazy binding? |
| --- | --- | --- |
| Tra cứu symbol và resolver | Lần đầu chạm tới symbol lazy | Có, đây là phần đặc trưng |
| Nạp thư viện phụ thuộc | Khi loader cần nạp image | Không; thường xảy ra trước hoặc tại lúc nạp module |
| Khởi tạo thư viện | Lần đầu thư viện được nạp/khởi tạo | Không |
| Khởi tạo đối tượng hoặc cache nội bộ | Lần đầu dùng một thành phần | Không |
| Page fault / nạp trang từ lưu trữ | Khi trang mã hoặc dữ liệu chưa resident | Không |
| Kết nối mạng / đọc tệp | Khi hàm thực hiện I/O | Không |
| Đồng bộ giữa các luồng | Khi nhiều luồng tranh cùng resolver hoặc tài nguyên | Có thể liên quan, nhưng không phải lúc nào cũng vậy |

## 7. Ví dụ định lượng: chuyển chi phí từ startup sang first call

Giả sử một ứng dụng phụ thuộc 100 symbol hàm từ thư viện động:

- Tổng thời gian phân giải sớm cho 100 symbol là **20 ms**.
- Trong thực tế, chỉ 15 symbol được gọi ở một phiên chạy.
- Mỗi symbol lazy cần trung bình **0,2 ms** để phân giải lần đầu (giả định minh họa).

Với eager binding, ứng dụng trả khoảng 20 ms trong giai đoạn nạp cho nhóm symbol đó, dù có symbol không dùng đến.

Với lazy binding, nếu chỉ 15 symbol được dùng, tổng chi phí tra cứu minh họa là:

\[
15 \times 0.2\ \text{ms} = 3\ \text{ms}.
\]

Trong kịch bản này, lazy binding có thể tiết kiệm khoảng 17 ms tổng công phân giải so với con số eager đã giả định. Nhưng 3 ms được phân bố vào các lần gọi đầu tiên của 15 symbol, nên một số yêu cầu đầu có thể tăng độ trễ. Nếu cả 100 symbol đều được gọi, tổng chi phí phân giải lazy theo giả định là 20 ms, chưa tính chi phí đường gọi stub và đồng bộ.

Đây **không phải benchmark phổ quát**. Chi phí thật phụ thuộc số lượng symbol, kích thước bảng, thuật toán tra cứu, số thư viện, cache, nền tảng, số luồng và cách đo. Nếu thời gian khởi động không quan trọng nhưng độ trễ từng yêu cầu đầu tiên rất quan trọng, phân giải sớm có thể là lựa chọn phù hợp hơn.

## 8. Tác động lên khởi động, độ trễ và thông lượng

| Tiêu chí | Phân giải sớm | Phân giải lười |
| --- | --- | --- |
| Thời gian khởi động | Có thể cao hơn do xử lý nhiều tham chiếu trước khi chạy | Có thể thấp hơn nếu nhiều symbol không được dùng |
| Độ trễ lần gọi đầu | Thường tránh được chi phí resolver lazy cho symbol đã phân giải | Có thể tăng ở lần đầu của từng symbol |
| Các lần gọi sau | Không phải tra cứu symbol lần đầu nữa | Thường bỏ qua resolver sau khi ô liên kết được cập nhật |
| Phát hiện lỗi thiếu symbol | Thường sớm, trong giai đoạn nạp/liên kết | Có thể muộn, khi lần đầu gọi symbol |
| Công việc không sử dụng | Có thể vẫn trả chi phí phân giải | Có thể tránh phần phân giải của symbol không dùng |
| Độ phức tạp khi chạy đồng thời | Ít đường resolver lazy hơn sau startup | Cần xử lý an toàn cập nhật lần đầu và trạng thái liên kết |

Không có phương án luôn thắng. Hệ thống ưu tiên **khởi động nhanh** và có nhiều nhánh chức năng hiếm dùng có thể hưởng lợi từ lazy binding. Hệ thống cần **độ trễ dự đoán được** hoặc muốn phát hiện lỗi liên kết trước khi nhận lưu lượng có thể chọn eager binding.

## 9. Nhiều luồng cùng gọi một symbol lần đầu

Trong chương trình đa luồng, hai hoặc nhiều luồng có thể cùng chạm tới một symbol chưa được phân giải. Hệ thống cần bảo đảm trạng thái liên kết không bị ghi dở hoặc dẫn tới địa chỉ không hợp lệ.

Một triển khai có thể:

- Dùng cơ chế đồng bộ để chỉ một luồng thực hiện phân giải, các luồng khác đợi kết quả.
- Cho phép nhiều luồng cùng tìm symbol nhưng phải bảo đảm cập nhật ô bảng an toàn và kết quả nhất quán.
- Dùng stub hoặc cấu trúc dữ liệu có quy tắc nguyên tử phù hợp với kiến trúc.

Chi tiết phụ thuộc dynamic linker và nền tảng. Khi đo độ trễ, lần đầu tiên dưới tải đồng thời có thể khác đáng kể với phép đo đơn luồng, do chi phí đồng bộ hoặc tranh chấp cache.

**Nguyên tắc:** cập nhật liên kết phải bảo đảm mọi luồng nhìn thấy một đích hợp lệ theo quy tắc bộ nhớ của nền tảng. Ứng dụng không nên tự sửa GOT/PLT hoặc bảng liên kết nội bộ nếu không có hợp đồng API rõ ràng.

## 10. Lazy binding và lỗi xuất hiện muộn

Phân giải lười thay đổi không chỉ thời điểm trả chi phí mà còn thời điểm phát hiện lỗi.

### Với phân giải sớm

Nếu symbol bắt buộc không tồn tại hoặc không tương thích, loader/dynamic linker có thể báo lỗi khi khởi động hoặc nạp module. Supervisor nhìn thấy lỗi startup và có thể không đưa ứng dụng vào trạng thái READY.

### Với phân giải lười

Ứng dụng có thể khởi động thành công dù một symbol chưa được kiểm tra. Khi một chức năng hiếm dùng lần đầu được gọi, resolver mới phát hiện thiếu symbol, sai phiên bản hoặc không tìm được định nghĩa. Lỗi xuất hiện giữa lúc ứng dụng đang phục vụ.

Điều này có thể làm lỗi khó tái hiện: chức năng thường dùng hoạt động bình thường, nhưng một nhánh ít được gọi lại thất bại khi có người dùng truy cập.

### Lựa chọn theo mức độ quan trọng

- Với các symbol cần thiết cho mọi yêu cầu hoặc chức năng trọng yếu, phân giải sớm giúp phát hiện lỗi trước khi phục vụ.
- Với module tùy chọn hoặc nhánh ít dùng, lazy binding có thể giảm chi phí nạp ban đầu nếu chấp nhận phát hiện lỗi muộn và có cơ chế xử lý.
- Một hệ thống có thể chủ động **warm up** bằng cách gọi các đường chức năng quan trọng trong giai đoạn khởi động, để vừa dùng cơ chế lazy vừa phát hiện lỗi sớm hơn. Việc warm up cần được thiết kế để không tạo tác dụng phụ ngoài ý muốn.

## 11. Bảo mật và chính sách liên kết

Lazy binding thường cần cập nhật bảng địa chỉ khi lần gọi đầu diễn ra. Nếu ô bảng vẫn có thể ghi trong thời gian chạy, bề mặt cần bảo vệ sẽ khác với một bảng đã được giải quyết và khóa ghi từ sớm.

Một số nền tảng hỗ trợ cơ chế như **RELRO** trong ELF để bảo vệ một phần hoặc toàn bộ dữ liệu relocation sau khi dynamic linker hoàn tất công việc. Khi kết hợp chính sách khóa bảng liên kết chặt chẽ với phân giải sớm (*eager binding*), hệ thống có thể bảo vệ thêm những ô vốn cần được cập nhật trong lazy binding.

Một số môi trường có thể:

- Tắt lazy binding hoặc buộc phân giải sớm theo cấu hình loader.
- Hạn chế dynamic loading hoặc nạp module không đáng tin.
- Áp dụng sandbox và kiểm soát quyền của image được nạp.
- Bảo vệ bảng địa chỉ sau giai đoạn relocation.

Các cơ chế cụ thể phụ thuộc định dạng và hệ điều hành. **Không thể suy ra mức an toàn chỉ từ việc dùng eager hay lazy**: còn cần xem nguồn gốc thư viện, kiểm soát symbol, quyền bộ nhớ, chính sách nạp module và các biện pháp bảo vệ khác.

## 12. Nạp module theo yêu cầu và lazy symbol binding không giống nhau

Hai cơ chế thường bị gọi chung là “lazy loading”, nhưng chúng trì hoãn những việc khác nhau:

| Cơ chế | Điều được trì hoãn | Ví dụ |
| --- | --- | --- |
| **Lazy loading / demand loading** | Nạp cả module, thư viện hoặc tài nguyên cho đến khi cần | Chỉ nạp plugin xuất báo cáo khi người dùng mở chức năng đó |
| **Lazy symbol binding** | Phân giải một tham chiếu symbol đã thuộc một mô hình liên kết động | Chỉ tìm địa chỉ hàm thư viện khi stub được gọi lần đầu |

Một chương trình có thể dùng cả hai: plugin chỉ được nạp khi mở chức năng; sau khi plugin được nạp, các symbol hàm trong plugin lại có thể được phân giải sớm hoặc lười. Không nên giả định hai cơ chế luôn đi cùng nhau.

## 13. Cách quan sát và đo chi phí thực tế

Để xác định lazy binding có thực sự ảnh hưởng đến ứng dụng, cần đo đúng giai đoạn:

1. **Đo startup riêng:** từ lúc yêu cầu khởi chạy đến khi loader và khởi tạo ứng dụng hoàn tất.
2. **Đo readiness riêng:** từ lúc bắt đầu khởi tạo đến khi ứng dụng có thể phục vụ công việc đã công bố.
3. **Đo first call theo từng symbol hoặc nhóm chức năng:** ghi nhận lần đầu và các lần gọi tiếp theo trong điều kiện tương đương.
4. **Tách thời gian resolver khỏi công việc nghiệp vụ:** nếu có thể, dùng trace/profiling hoặc phép thử hàm tối thiểu không có I/O.
5. **Thử dưới tải đồng thời:** kiểm tra trường hợp nhiều luồng cùng chạm symbol lần đầu.
6. **So sánh chế độ binding:** chạy với cấu hình eager và lazy nếu nền tảng hỗ trợ, giữ nguyên phiên bản, cache và workload.
7. **Đo phân phối độ trễ:** xem p50, p95, p99 và outlier; trung bình có thể che khuất một vài lần gọi đầu rất chậm.

Một phép đo hữu ích ghi lại:

| Mốc | Thời gian cần ghi |
| --- | --- |
| Yêu cầu khởi chạy → loader hoàn tất | Chi phí nạp và liên kết ban đầu |
| Loader hoàn tất → READY | Khởi tạo runtime và ứng dụng, phụ thuộc, warm-up |
| READY → yêu cầu đầu tiên hoàn tất | Độ trễ phục vụ thực tế |
| Lần gọi symbol đầu → các lần gọi sau | Phần chênh lệch có thể liên quan lazy binding và khởi tạo lần đầu |
| Tổng tải trong thời gian dài | Thông lượng, CPU, bộ nhớ và độ trễ ổn định |

Với ELF, có thể dùng các công cụ quan sát loader, symbol và relocation của nền tảng để xác nhận symbol được giải quyết lúc nào. Với định dạng khác, cần dùng công cụ tương ứng. Không nên chỉ suy đoán từ một log “startup nhanh hơn” hoặc một benchmark gọi hàm mà không tách chi phí khởi tạo.

## 14. Ví dụ xuyên suốt: dịch vụ xử lý đơn hàng với thư viện tùy chọn

Giả sử một dịch vụ xử lý đơn hàng dùng:

- Thư viện lõi cho lưu trữ và xác thực.
- Thư viện gửi email xác nhận.
- Thư viện tạo báo cáo cuối ngày.

Mọi yêu cầu đặt hàng cần thư viện lõi, còn gửi email có thể được đưa vào hàng đợi để xử lý sau; báo cáo chỉ chạy một lần mỗi ngày.

**Nếu phân giải sớm tất cả:** lúc khởi động, hệ thống giải quyết symbol từ cả ba thư viện. Điều này có thể giúp phát hiện lỗi thiếu hàm báo cáo trước khi ứng dụng chạy, nhưng cũng khiến startup phải trả chi phí cho chức năng chưa dùng trong phần lớn phiên hoạt động.

**Nếu phân giải lười các hàm:** ứng dụng có thể khởi động mà chưa tra cứu symbol báo cáo. Khi báo cáo được gọi lần đầu vào cuối ngày, resolver thực hiện tra cứu và cập nhật bảng địa chỉ. Nếu thư viện báo cáo không tương thích, lỗi chỉ xuất hiện lúc đó.

**Một lựa chọn có kiểm soát:** phân giải sớm các tham chiếu lõi cần cho chức năng đặt hàng; giữ lazy binding cho một số chức năng tùy chọn nếu chính sách nền tảng cho phép; đồng thời chạy kiểm tra hoặc warm-up có chủ đích cho các chức năng quan trọng trước khi đưa bản phát hành vào vận hành.

Điểm quyết định là **mức độ quan trọng của symbol, xác suất được dùng, chi phí khởi động, độ trễ lần đầu và thời điểm cần phát hiện lỗi**. Không nên chọn lazy chỉ vì nó có tên “lười” hoặc chọn eager chỉ vì muốn mọi thứ sẵn sàng; phải dựa trên hợp đồng phục vụ và số đo của ứng dụng.

## 15. Tự kiểm tra

**Câu 1.** Liên kết động có đồng nghĩa mọi symbol đều được phân giải lười không?

**Trả lời:** Không. Dynamic linker có thể phân giải sớm tất cả tham chiếu bắt buộc hoặc chỉ trì hoãn một nhóm tham chiếu hàm tùy cấu hình và nền tảng.

**Câu 2.** Vì sao lazy binding có thể làm startup nhanh hơn?

**Trả lời:** Những symbol không được sử dụng trong phiên chạy có thể không cần tra cứu và cập nhật ngay lúc khởi động, nên một phần công việc được bỏ qua hoặc chuyển sang lần gọi đầu.

**Câu 3.** Vì sao lần gọi đầu tiên có thể chậm hơn các lần gọi sau?

**Trả lời:** Lần đầu có thể kích hoạt resolver, tìm symbol, kiểm tra quy tắc liên kết và cập nhật ô bảng địa chỉ. Sau đó, stub có thể dùng địa chỉ đã được cập nhật.

**Câu 4.** Nếu ứng dụng chạy bình thường trong vài giờ rồi lỗi khi gọi chức năng báo cáo lần đầu, có thể liên quan lazy binding không?

**Trả lời:** Có thể. Symbol của thư viện báo cáo có thể chỉ được phân giải khi chức năng đó được gọi. Cũng cần kiểm tra lazy loading, khởi tạo thư viện và lỗi nghiệp vụ để xác định nguyên nhân.

**Câu 5.** Lazy loading module và lazy symbol binding có phải cùng một thao tác?

**Trả lời:** Không. Một bên trì hoãn nạp module/tài nguyên; bên kia trì hoãn phân giải tham chiếu symbol. Chúng có thể được kết hợp nhưng độc lập về mục tiêu.

**Câu 6.** Có thể kết luận lazy binding luôn làm tổng thời gian chạy nhanh hơn không?

**Trả lời:** Không. Nó chuyển chi phí sang lần gọi đầu, có thể giảm công việc nếu nhiều symbol không dùng, nhưng tăng độ trễ lần đầu và có thể tạo chi phí đồng bộ. Kết quả phụ thuộc workload.

**Ghi nhớ:** **Phân giải sớm** trả chi phí tìm symbol trong giai đoạn nạp/khởi tạo để các lần gọi sau ổn định hơn; **phân giải lười** trì hoãn một số tham chiếu đến lần sử dụng đầu tiên, giảm công việc ban đầu nhưng có thể làm tăng độ trễ và khiến lỗi xuất hiện muộn. Muốn đánh giá đúng, cần tách chi phí loader, resolver, khởi tạo thư viện và công việc nghiệp vụ trong runtime của chương trình/phần mềm nói chung.
