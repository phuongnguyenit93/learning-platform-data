# Không gian người dùng, không gian nhân và mức đặc quyền

## 1. Vì sao runtime cần nhiều lớp môi trường?

Một chương trình đang chạy thường cần đọc tệp, gửi dữ liệu qua mạng, tạo luồng, xin thêm bộ nhớ và nhận sự kiện từ thiết bị. Tuy nhiên, nếu mọi chương trình đều được phép thao tác trực tiếp với phần cứng và vùng nhớ của nhau, một lỗi nhỏ hoặc một chương trình độc hại có thể làm hỏng cả hệ thống.

Nhiều hệ điều hành đa dụng giải quyết bài toán này bằng cách phân tách **không gian người dùng** (*user space*) và **không gian nhân** (*kernel space*), kết hợp **mức đặc quyền thực thi** do kiến trúc phần cứng hỗ trợ. Chương trình thông thường chạy với quyền hạn bị giới hạn; những thao tác cần quyền kiểm soát tài nguyên hệ thống được chuyển tới nhân hệ điều hành qua các giao diện có kiểm tra.

Bài học thuộc chương **Các lớp môi trường** của module **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Ở đây, **runtime** nói về giai đoạn hoạt động và môi trường hỗ trợ chương trình/phần mềm nói chung, không chỉ runtime của một ngôn ngữ, một máy ảo hay một framework cụ thể.

**Tư tưởng cốt lõi:** cần phân biệt ba khái niệm liên quan nhưng không đồng nhất:

1. **Không gian**: mã và dữ liệu được tổ chức, ánh xạ, bảo vệ trong phạm vi địa chỉ hoặc môi trường nào?
2. **Chế độ/mức đặc quyền CPU**: mã đang chạy được phần cứng cho phép thực hiện những thao tác đặc quyền nào?
3. **Quyền của chủ thể**: người dùng, tiến trình hay thành phần phần mềm được hệ điều hành cho phép truy cập tài nguyên nào?

## 2. Các thuật ngữ cần hiểu đúng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **User space (không gian người dùng)** | Vùng/ngữ cảnh thực thi nơi phần lớn mã ứng dụng và thư viện được chạy, với hạn chế truy cập tài nguyên được hệ điều hành và phần cứng áp đặt | Trình duyệt, máy chủ web, chương trình dòng lệnh, thư viện runtime |
| **Kernel space (không gian nhân)** | Ngữ cảnh và các vùng bộ nhớ dành cho nhân hệ điều hành cùng các thành phần hoạt động với đặc quyền của nhân | Bộ lập lịch, quản lý bộ nhớ, xử lý lời gọi hệ thống; nhiều loại driver |
| **User mode (chế độ người dùng)** | Chế độ CPU ít đặc quyền, thường dùng để thực thi mã ứng dụng | Lệnh tính toán trong một tiến trình bình thường |
| **Kernel mode (chế độ nhân)** | Chế độ CPU đặc quyền hơn, thường dùng khi thực thi mã của nhân | CPU xử lý một lời gọi hệ thống để đọc tệp |
| **System call (lời gọi hệ thống)** | Giao diện để mã ít đặc quyền yêu cầu nhân cung cấp dịch vụ, có kiểm tra tham số và quyền | Mở tệp, đọc dữ liệu, tạo tiến trình, gửi gói mạng |
| **Quyền truy cập (authorization/permissions)** | Chính sách cho phép hoặc từ chối một chủ thể thực hiện hành động trên tài nguyên | Tài khoản có được đọc tệp hoặc mở cổng mạng hay không |

Trong hệ điều hành đa dụng thông thường, các cặp *user space–user mode* và *kernel space–kernel mode* có quan hệ chặt chẽ. Dù vậy, tên «space» mô tả **ranh giới tổ chức và bảo vệ tài nguyên** còn «mode» mô tả **trạng thái đặc quyền của CPU khi đang thực thi lệnh**. Không nên dùng hai từ thay thế hoàn toàn cho nhau.

## 3. Không gian người dùng: nơi mã ứng dụng thường hoạt động

Trong user space, chương trình có thể:

- Thực hiện phép tính, xây dựng cấu trúc dữ liệu và gọi hàm trong các thư viện đã được nạp.
- Dùng vùng nhớ được cấp và ánh xạ hợp lệ cho tiến trình.
- Gọi API của thư viện hay runtime để lập lịch tác vụ, quản lý đối tượng, xử lý dữ liệu.
- Yêu cầu hệ điều hành thực hiện các thao tác được bảo vệ như mở tệp, tạo socket hoặc thay đổi ánh xạ bộ nhớ.

**Không gian địa chỉ ảo của tiến trình** là khái niệm quan trọng: hai tiến trình có thể cùng sử dụng một địa chỉ ảo nhưng địa chỉ đó ánh xạ tới các trang vật lý khác nhau, hoặc chưa có ánh xạ hợp lệ. Hệ điều hành quản lý các ánh xạ này, phần cứng quản lý bộ nhớ hỗ trợ kiểm tra khi CPU truy cập.

Nhờ đó, tiến trình A không mặc nhiên đọc/ghi được bộ nhớ riêng của tiến trình B. Việc chia sẻ dữ liệu giữa các tiến trình vẫn có thể diễn ra thông qua **cơ chế có chủ đích**, chẳng hạn bộ nhớ dùng chung, truyền thông liên tiến trình hoặc một dịch vụ trung gian có quyền phù hợp.

Ví dụ, một chương trình xử lý ảnh có thể đọc và biến đổi hàng triệu pixel trong vùng nhớ hợp lệ của chính nó mà không cần lời gọi hệ thống cho từng phép cộng. Nhưng khi cần đọc tệp ảnh từ hệ thống tệp, chương trình phải sử dụng giao diện do hệ điều hành cung cấp hoặc một cơ chế được ủy quyền tương đương.

### User space không có nghĩa là «không có quyền»

Một tiến trình ở user mode vẫn có thể làm nhiều việc mạnh mẽ: tạo tệp trong thư mục được phép, phục vụ mạng, quản trị ứng dụng, hoặc giao tiếp với thiết bị thông qua API. Giới hạn ở đây là **không được tự ý sử dụng các năng lực chỉ dành cho mức đặc quyền cao hơn**. Tập thao tác hợp lệ còn phụ thuộc người dùng, chính sách bảo mật, quyền tài nguyên và khả năng được cấp cho tiến trình.

## 4. Không gian nhân: nơi hệ điều hành quản lý tài nguyên chung

Nhân hệ điều hành (*kernel*) thường chịu trách nhiệm điều phối và bảo vệ những tài nguyên mà nhiều chương trình cùng dùng:

| Chức năng của nhân | Vì sao cần kiểm soát tập trung? |
| --- | --- |
| **Lập lịch CPU** | Chọn luồng/tiến trình được chạy, xử lý ưu tiên và chuyển đổi ngữ cảnh |
| **Quản lý bộ nhớ** | Tạo, thay đổi và bảo vệ ánh xạ bộ nhớ; xử lý một số lỗi trang |
| **Tiến trình và luồng** | Tạo, kết thúc, đồng bộ và quản lý trạng thái thực thi |
| **I/O và thiết bị** | Điều phối truy cập phần cứng, driver và yêu cầu I/O |
| **Hệ thống tệp** | Tổ chức tệp, cache, kiểm tra truy cập và thao tác thiết bị lưu trữ |
| **Mạng** | Cung cấp socket và phần lớn xử lý giao thức, hàng đợi và truyền nhận |
| **Bảo vệ tài nguyên** | Kiểm tra quyền, thực thi chính sách, cách ly và hạn chế truy cập |

Nhiều hệ điều hành thực hiện phần lớn các chức năng trên trong kernel mode. Tuy nhiên, **cấu trúc nhân không giống nhau ở mọi hệ thống**: một số driver hoặc dịch vụ hệ thống có thể chạy trong user space, và một số chức năng được đẩy sang tiến trình dịch vụ chuyên dụng. Không nên kết luận «mọi dịch vụ hệ thống đều chạy trong nhân».

Lỗi trong thành phần có đặc quyền nhân thường có phạm vi ảnh hưởng lớn hơn lỗi trong ứng dụng thông thường. Ví dụ, lỗi truy cập bộ nhớ trong một tiến trình user space có thể khiến riêng tiến trình đó bị kết thúc; lỗi nghiêm trọng trong mã nhân có thể khiến toàn bộ hệ thống không thể tiếp tục hoạt động an toàn.

## 5. Mức đặc quyền: CPU thực thi theo quyền hạn nào?

Nhiều bộ xử lý hiện đại cung cấp các mức đặc quyền để phân biệt lệnh hợp lệ trong mã ứng dụng và lệnh được phép khi xử lý công việc hệ thống. Khi CPU ở mức ít đặc quyền, việc thực hiện chỉ thị đặc quyền hoặc truy cập vùng bộ nhớ chỉ dành cho nhân thường sẽ bị chặn và phát sinh ngoại lệ bảo vệ.

Ví dụ điển hình:

- Trên nhiều hệ điều hành x86/x86-64, mã ứng dụng dùng **ring 3**, còn nhân dùng **ring 0**. Kiến trúc hỗ trợ các mức ring khác, nhưng hai mức này thường đủ cho phân tách user/kernel trong hệ điều hành thông dụng.
- Trên AArch64, **EL0** thường dành cho ứng dụng, **EL1** thường dành cho nhân, **EL2** thường dùng cho hypervisor và **EL3** cho một số chức năng firmware/bảo mật đặc quyền cao.
- Những kiến trúc khác có thể đặt tên và cung cấp số mức đặc quyền khác nhau; không thể coi ring 0/ring 3 là thuật ngữ phần cứng chung cho mọi CPU.

**Mức đặc quyền không phải chức danh người dùng.** «Administrator», «root» hay tài khoản đặc quyền là danh tính/quyền theo chính sách hệ điều hành. Một chương trình được khởi chạy với quyền quản trị vẫn chủ yếu thực thi mã ứng dụng trong **user mode**; khi cần dịch vụ đặc quyền, nó đi qua cơ chế kiểm tra và chuyển điều khiển thích hợp.

### Quyền truy cập bộ nhớ được kiểm soát như thế nào?

Trên các hệ thống hỗ trợ bộ nhớ ảo, bộ phận quản lý bộ nhớ của CPU (thường gọi là **MMU**) kết hợp với cấu trúc ánh xạ, bit bảo vệ và trạng thái đặc quyền để xác định thao tác đọc/ghi/thực thi có hợp lệ hay không. Ví dụ:

```text
                 CPU thực thi lệnh của tiến trình A (user mode)
                                      |
                          truy cập địa chỉ ảo X
                                      |
                         MMU kiểm tra ánh xạ/quyền
                                      |
                   +------------------+------------------+
                   |                                     |
              Quyền hợp lệ                          Không hợp lệ
                   |                                     |
          Truy cập trang bộ nhớ                 Ngoại lệ/lỗi truy cập
                   |                                     |
            Tiếp tục xử lý                Nhân xử lý hoặc báo lỗi
```

Ví dụ trên là mô hình đơn giản hóa. Một địa chỉ hợp lệ về mặt quyền vẫn có thể gây **page fault** khi trang chưa hiện diện trong RAM; nhân có thể xử lý và cho lệnh tiếp tục. Ngược lại, một truy cập không được phép có thể dẫn tới tín hiệu/ngoại lệ gửi cho ứng dụng hoặc kết thúc tiến trình. «Page fault» vì vậy không tự động có nghĩa là lỗi nghiêm trọng.

Tùy kiến trúc và biện pháp bảo vệ, vùng nhớ nhân có thể được ánh xạ theo cách khác nhau trong bộ bảng trang của tiến trình. **Không nên giả định nhân luôn hiện diện trong mọi bảng trang của ứng dụng hoặc rằng mỗi chuyển sang kernel mode đều phải đổi tiến trình.**

## 6. Vượt ranh giới bằng lời gọi hệ thống

Giả sử chương trình muốn đọc một tệp. Việc gọi một hàm thư viện để tạo chuỗi đường dẫn vẫn là hoạt động user mode. Khi cần yêu cầu nhân truy cập tệp, hệ thống dùng một cơ chế gọi dịch vụ được kiến trúc và hệ điều hành hỗ trợ.

Một luồng khái quát:

1. **Ứng dụng (user mode)** gọi một API đọc tệp; lớp thư viện/runtime có thể chuẩn bị tham số, bộ đệm và tay nắm tài nguyên.
2. **Cơ chế system call** chuyển điều khiển qua ranh giới đặc quyền bằng một chỉ thị/bước vào nhân được quy định. CPU sử dụng điểm vào tin cậy và trạng thái được cấu hình cho việc chuyển chế độ.
3. **Nhân (kernel mode)** xác định yêu cầu, kiểm tra tay nắm tệp, tham số, quyền, vùng nhớ và trạng thái tài nguyên. Nhân có thể lấy dữ liệu từ cache hoặc yêu cầu I/O.
4. **Nhân trả kết quả** qua giao thức trả về của lời gọi hệ thống; CPU quay lại ngữ cảnh thực thi ít đặc quyền khi phù hợp.
5. **Ứng dụng tiếp tục (user mode)** xử lý dữ liệu hoặc mã lỗi.

```mermaid
sequenceDiagram
    participant App as Ứng dụng (user mode)
    participant Lib as Thư viện / runtime (user space)
    participant Kernel as Nhân (kernel mode)
    participant Dev as Hệ thống lưu trữ / cache
    App->>Lib: Yêu cầu đọc tệp
    Note over App,Lib: Lời gọi hàm thông thường vẫn ở user mode
    Lib->>Kernel: System call đọc dữ liệu
    Note over Lib,Kernel: Chuyển điều khiển qua ranh giới đặc quyền
    Kernel->>Kernel: Xác thực tham số, handle và quyền
    Kernel->>Dev: Lấy dữ liệu nếu cần
    Dev-->>Kernel: Dữ liệu / trạng thái I/O
    Kernel-->>Lib: Số byte / mã lỗi
    Lib-->>App: Kết quả đọc tệp
```

Lưu ý rằng một lời gọi hệ thống **có thể trả về ngay hoặc bị chặn để chờ I/O**, tùy API và trạng thái hệ thống. Sơ đồ không khẳng định mọi lần đọc đều đến đĩa vật lý: dữ liệu có thể đã ở cache, dữ liệu có thể cần được sao chép/ánh xạ và một số thao tác có thể không đụng trực tiếp phần cứng.

### Ví dụ giả mã độc lập ngôn ngữ

```text
function show_config():
    handle = operating_system.open_file("/app/config", READ_ONLY)
    if handle.is_error():
        return "Không thể mở cấu hình"

    bytes = operating_system.read_file(handle, maximum = 4096)
    operating_system.close_file(handle)
    return parse_config(bytes)
```

Các tên `operating_system.*` ở đây là **giao diện khái niệm**, không phải API có thể chạy nguyên văn. `parse_config` thường là xử lý dữ liệu trong user space; còn các thao tác file có thể cần lời gọi hệ thống. Từng hệ điều hành có thể triển khai nhiều lớp API/thư viện, kiểm tra và tối ưu khác nhau.

### Chuyển chế độ không đồng nghĩa chuyển tiến trình

Đây là hai sự kiện cần tách biệt:

| Sự kiện | Điều gì thay đổi? | Bắt buộc đổi tiến trình/luồng đang được phục vụ? |
| --- | --- | --- |
| **Chuyển chế độ đặc quyền** (*mode transition*) | CPU đổi ngữ cảnh quyền hạn để xử lý một sự kiện/lời gọi hệ thống | **Không.** Nhân thường xử lý yêu cầu thay mặt luồng đã gọi |
| **Chuyển đổi ngữ cảnh thực thi** (*context switch*) | Bộ lập lịch lưu/khôi phục trạng thái để CPU chạy luồng hoặc tiến trình khác | **Có thay đổi luồng đang chạy**, nhưng không phải mọi lần vào nhân đều cần làm vậy |

Ví dụ: một system call đọc từ cache có thể chuyển từ user mode sang kernel mode rồi quay lại cùng luồng mà **không cần context switch sang luồng khác**. Ngược lại, nếu luồng đang chờ dữ liệu, nhân có thể cho luồng khác chạy. Phân biệt này giúp hiểu thời gian trễ của system call, lịch CPU và trạng thái chờ I/O.

## 7. Ngoài system call, khi nào CPU vào mã nhân?

Lời gọi hệ thống là con đường **chủ động yêu cầu dịch vụ**. Hệ điều hành còn cần tiếp nhận các sự kiện mà ứng dụng không gọi trực tiếp:

| Cơ chế | Nguồn kích hoạt | Ví dụ | Ý nghĩa với runtime |
| --- | --- | --- | --- |
| **System call / trap có chủ đích** | Mã đang chạy yêu cầu dịch vụ theo giao diện quy định | Mở tệp, tạo socket | Chuyển điều khiển vào nhân để thực hiện dịch vụ |
| **Exception đồng bộ** | Phát sinh từ chính lệnh đang thực thi | Lỗi trang, chia cho 0 tùy kiến trúc, chỉ thị không hợp lệ | Nhân hoặc cơ chế xử lý ngoại lệ xác định có thể tiếp tục, báo lỗi hay kết thúc |
| **Interrupt bất đồng bộ** | Sự kiện thiết bị, bộ định thời hoặc nguồn được cấu hình | Hoàn thành I/O, tín hiệu timer | CPU tạm chuyển sang handler phù hợp; có thể làm phát sinh lập lịch |

Chi tiết ánh xạ ngoại lệ và interrupt sang mức đặc quyền phụ thuộc hệ điều hành, kiến trúc CPU và thiết lập hệ thống. Không phải mọi exception đều nhất thiết đi qua cùng một handler hay mức đặc quyền trong mọi môi trường.

### Điểm quan trọng về lỗi trang

Khi mã user mode truy cập một vùng nhớ ảo hợp lệ nhưng trang tương ứng chưa sẵn sàng, CPU có thể tạo lỗi trang. Nhân kiểm tra ánh xạ, nạp/trang bị bộ nhớ nếu cần, sau đó cho chỉ thị tiếp tục. Cơ chế này giúp hiện thực **demand paging** và bộ nhớ ảo.

Nhưng nếu ứng dụng truy cập một địa chỉ không hợp lệ hoặc trái quyền, hệ điều hành có thể báo lỗi bảo vệ (ví dụ sự kiện tương đương *segmentation fault* hoặc *access violation*). Hai trường hợp đều có thể bắt đầu bằng một dạng ngoại lệ phần cứng, nhưng **kết quả xử lý khác nhau**.

## 8. Runtime và nhân phối hợp nhưng có vai trò khác nhau

Trong một ứng dụng hiện đại, «runtime» có thể bao gồm thư viện chuẩn, bộ cấp phát bộ nhớ, máy ảo, bộ thu gom rác, bộ điều phối tác vụ, event loop hoặc một phần môi trường thực thi. Những thành phần này thường **chạy trong user space**, nhưng có thể phải dùng dịch vụ nhân.

Ví dụ, một runtime có thể:

- Tự quản lý các đối tượng bên trong một vùng heap đã được cấp; chỉ yêu cầu hệ điều hành thêm/bớt vùng nhớ khi cần.
- Lập lịch hàng nghìn tác vụ nhẹ trên một tập luồng hệ điều hành nhỏ hơn; khi luồng chặn ở I/O, runtime phải phối hợp với cơ chế chờ/thông báo của hệ điều hành.
- Xử lý logic và mã ứng dụng trong user mode, nhưng nhờ nhân tạo luồng hệ điều hành, chờ sự kiện mạng hoặc thiết lập ánh xạ bộ nhớ.

Ngược lại, nhân thường quản lý CPU, ánh xạ bộ nhớ, quyền và thiết bị, nhưng **không hiểu ý nghĩa nghiệp vụ** của một hàm «tính giá tiền» hay «xác thực đơn hàng». Hai lớp có trách nhiệm khác nhau, dù cả hai cùng góp phần tạo thành hành vi quan sát được của một chương trình.

### Một yêu cầu mạng đi qua các lớp nào?

```mermaid
flowchart TB
    subgraph U["User space — ngữ cảnh ứng dụng"]
        A["Ứng dụng nhận yêu cầu"]
        R["Thư viện / runtime: parse, xử lý nghiệp vụ"]
        W["Gọi API ghi phản hồi"]
        A --> R --> W
    end
    subgraph K["Kernel space — dịch vụ hệ điều hành"]
        S["Điểm vào system call"]
        N["Kiểm tra socket và quyền; xử lý bộ đệm/giao thức"]
        S --> N
    end
    subgraph H["Thiết bị và hạ tầng"]
        D["Driver / giao tiếp mạng"]
        NIC["Thiết bị mạng hoặc đường truyền ảo"]
        D --> NIC
    end
    W --> S
    N --> D
```

Sơ đồ mô tả **đường đi khái quát** khi trả dữ liệu qua mạng; không hàm ý toàn bộ driver luôn nằm trong nhân hoặc dữ liệu không thể đi qua các lớp bổ sung. Trong thực tế, kernel có thể thông báo I/O hoàn thành, đánh thức luồng, hoặc cung cấp cơ chế bất đồng bộ để ứng dụng xử lý tiếp.

## 9. Tách các loại «quyền» để tránh nhầm lẫn

Các khái niệm sau thường bị gộp thành một:

| Khái niệm | Do đâu quyết định? | Ví dụ đúng |
| --- | --- | --- |
| **Đặc quyền CPU** | Kiến trúc phần cứng và trạng thái thực thi được hệ thống thiết lập | Lệnh đặc quyền không được thực thi ở user mode |
| **Quyền của tài khoản/tiến trình** | Chính sách hệ điều hành, định danh, ACL, capability, sandbox… | Người dùng được/không được đọc một tệp |
| **Quyền trên trang bộ nhớ** | Bảng ánh xạ và cơ chế bảo vệ bộ nhớ | Trang cho đọc nhưng cấm ghi hoặc cấm thực thi |
| **Quyền ứng dụng** | Kiểm tra nghiệp vụ của phần mềm | Tài khoản chỉ được xem đơn hàng của chính mình |

**Ví dụ 1 — tài khoản quản trị:** chạy một công cụ bằng tài khoản quản trị có thể cho phép công cụ yêu cầu những thao tác hệ điều hành vốn bị từ chối. Nhưng mã công cụ **vẫn chạy ở user mode** trong các bước tính toán thông thường.

**Ví dụ 2 — máy chủ web:** tiến trình có thể được hệ điều hành cấp quyền đọc tệp cấu hình. Điều đó **không tự động** có nghĩa là mọi người dùng đăng nhập qua web đều có quyền xem nội dung tệp; ứng dụng phải kiểm tra quyền nghiệp vụ của từng yêu cầu.

**Ví dụ 3 — quyền ghi vào bộ nhớ:** người dùng có quyền quản trị hệ thống cũng không khiến một lệnh user mode tự nhiên bỏ qua kiểm tra ánh xạ/trang bộ nhớ. Muốn truy cập bộ nhớ tiến trình khác, thường cần dùng cơ chế được hệ điều hành cho phép, với các kiểm tra bảo vệ tương ứng.

Một chương trình có thể thất bại vì bị từ chối ở **một trong nhiều lớp**. Khi điều tra, phải xác định chính xác lớp nào đưa ra quyết định.

## 10. Bảo vệ, giới hạn và các trường hợp đặc biệt

### 10.1. Cách ly giữa các tiến trình

Mỗi tiến trình thường có không gian địa chỉ ảo riêng; hệ điều hành kiểm soát việc ánh xạ và chia sẻ. Việc cùng sử dụng địa chỉ ảo không đồng nghĩa cùng truy cập dữ liệu, còn việc chia sẻ trang bộ nhớ có thể là thiết kế hợp lệ. **User space không phải một vùng nhớ chung mà tất cả tiến trình đều tùy ý đọc/ghi.**

### 10.2. Truy cập thiết bị và driver

Đa số ứng dụng không tự thực thi lệnh đặc quyền để điều khiển thiết bị. Hệ điều hành cung cấp giao diện an toàn hơn thông qua driver hoặc dịch vụ. Tuy nhiên, một số hệ thống đưa driver vào user space, cung cấp bộ nhớ ánh xạ thiết bị có kiểm soát, hoặc giao quyền truy cập thiết bị cho thành phần cụ thể. Quy tắc bền vững là **kiểm tra đặc quyền và chính sách truy cập**, không phải khẳng định mọi byte I/O đều phải đi qua cùng một đường mã nhân.

### 10.3. Container và máy ảo

- **Container** thường cách ly tiến trình, không gian tên, tài nguyên và quyền bằng tính năng của **cùng nhân hệ điều hành chủ**. Tiến trình trong container vẫn có thể thực hiện system call tới nhân đó theo những giới hạn được cấu hình.
- **Máy ảo** thường chạy một hệ điều hành khách với nhân của chính hệ điều hành khách; hypervisor và phần cứng hỗ trợ thêm một ranh giới cô lập. «Kernel mode» bên trong máy ảo không mặc nhiên tương đương toàn quyền đối với máy chủ vật lý.

Vì vậy, «user/kernel» là một chiều của mô hình phân lớp; container, máy ảo và sandbox tạo **những chiều cách ly bổ sung**.

### 10.4. Không phải mọi hệ thống đều có mô hình giống desktop/server

Một số hệ thống nhúng nhỏ chạy phần mềm trong một không gian địa chỉ hoặc một mức đặc quyền duy nhất; số khác dùng MPU/MMU và các mức đặc quyền để cách ly. Một số mô hình như unikernel cũng tổ chức ứng dụng và dịch vụ hệ điều hành khác các hệ thống đa dụng. Bài này trình bày mô hình phổ biến của **hệ điều hành đa dụng có phân tách user/kernel**, không khẳng định mọi chương trình trên mọi thiết bị đều có ranh giới ấy.

## 11. Nhận biết lỗi theo lớp môi trường

| Hiện tượng | Khả năng liên quan | Cần kiểm tra |
| --- | --- | --- |
| Ghi một địa chỉ bộ nhớ không được phép, ứng dụng bị dừng | Kiểm tra ánh xạ/quyền bộ nhớ ở mức CPU và OS | Con trỏ, chỉ số, lifetime vùng nhớ, quyền trang, stack trace |
| Đọc tệp trả về «permission denied» | Kiểm tra quyền tài nguyên tại API/nhân hoặc tầng chính sách | Danh tính tiến trình, ACL/capability, sandbox, đường dẫn |
| System call trả mã «không được hỗ trợ» | Giao diện API/OS, phiên bản nhân, chính sách hoặc môi trường | Số hiệu/giao diện system call, khả năng hỗ trợ và hạn chế môi trường |
| Ứng dụng chậm vì phải chờ tệp hoặc mạng | Tương tác user/kernel và thời gian chờ I/O | Thời gian syscalls, hàng đợi I/O, cache, thời gian chạy so với chờ |
| Chương trình lỗi khi thực hiện thao tác cần đặc quyền cao | Chặn ở mức CPU hoặc kiểm tra quyền hệ điều hành | Mã đang ở mode nào, thao tác nào bị từ chối và vì sao |
| Sự cố nghiêm trọng làm toàn hệ thống dừng | Có thể liên quan nhân, driver, phần cứng hoặc thành phần đặc quyền | Log hệ thống, dấu vết crash của nhân, driver, phần cứng |

Đừng suy luận chỉ từ thời điểm xảy ra lỗi. «Lỗi runtime» có thể là lỗi logic trong user space, truy cập bộ nhớ sai, bị từ chối do quyền tệp hoặc sự cố driver. Chẩn đoán tốt cần bằng chứng về **yêu cầu, ranh giới đã đi qua và thành phần trả lỗi**.

### Hai tình huống điều tra

**Tình huống A — ứng dụng chạy với quyền quản trị nhưng vẫn lỗi truy cập bộ nhớ.** Đây không phải mâu thuẫn: quyền quản trị của tài khoản không vô hiệu hóa cơ chế bảo vệ địa chỉ ảo đang áp dụng cho mã user mode. Cần điều tra ánh xạ và thao tác truy cập bộ nhớ, thay vì chỉ tiếp tục tăng quyền tài khoản.

**Tình huống B — hai chương trình cùng đọc một tài nguyên; một chương trình được phép, chương trình kia bị từ chối.** Cả hai có thể đều chạy user mode. Khác biệt có thể nằm ở định danh, quyền tệp, sandbox, capability, đường dẫn thực hoặc chính sách của hệ điều hành. «Đều thuộc user space» không có nghĩa là có tập quyền như nhau.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Sửa lại |
| --- | --- |
| «User space là toàn bộ bộ nhớ mà mọi ứng dụng cùng chia sẻ.» | Các tiến trình thường có không gian địa chỉ ảo riêng; chia sẻ cần cơ chế được cho phép. |
| «Kernel space đơn giản là vùng nhớ có địa chỉ cao hơn.» | Cách bố trí địa chỉ là chi tiết triển khai; bản chất là phạm vi và quyền truy cập của nhân. |
| «User mode không được phép dùng CPU trực tiếp.» | CPU vẫn thực thi chỉ thị ứng dụng ở user mode; chỉ một số thao tác bị giới hạn. |
| «Root/Administrator chính là kernel mode.» | Quyền tài khoản là chính sách phần mềm; kernel mode là trạng thái đặc quyền thực thi của CPU. |
| «Bất kỳ lời gọi hàm nào cũng phải vào kernel.» | Hầu hết lời gọi hàm thuần tính toán vẫn ở user mode. |
| «System call luôn làm hệ điều hành chuyển sang tiến trình khác.» | Mode transition và context switch là hai khái niệm khác nhau. |
| «Page fault luôn làm ứng dụng chết.» | Nhiều page fault được hệ điều hành xử lý bình thường, ví dụ demand paging. |
| «Mọi driver đều chạy trong kernel mode.» | Có những thiết kế driver/dịch vụ ở user space với quyền được kiểm soát. |
| «Mọi hệ thống đều có x86 ring 0 và ring 3.» | Mức đặc quyền phụ thuộc kiến trúc; các hệ thống khác có tên và cách phân lớp khác. |
| «Container có kernel riêng giống máy ảo.» | Container thông thường chia sẻ nhân của host; VM thường có nhân khách riêng. |

## 13. Tự kiểm tra

**Câu 1.** Một tiến trình đã mở được tệp. Khi CPU đang xử lý dữ liệu trong vùng nhớ của tiến trình, mỗi phép cộng có cần chuyển sang kernel mode không?

**Câu 2.** Một chương trình được chạy bằng tài khoản quản trị. Điều đó có làm mọi lệnh của chương trình mặc nhiên chạy ở kernel mode không?

**Câu 3.** Khi đọc tệp, nhân cần đợi dữ liệu từ thiết bị và bộ lập lịch chuyển sang luồng khác. Trong tình huống này, những loại chuyển đổi nào có thể đã xảy ra?

**Câu 4.** Hai tiến trình dùng cùng giá trị địa chỉ ảo `0x1000`. Có thể kết luận chúng đọc cùng dữ liệu vật lý không?

**Câu 5.** Một ứng dụng đang chạy gây page fault. Có thể kết luận chương trình đã mắc lỗi không thể phục hồi không?

**Câu 6.** Một công cụ chạy trong container cần thực hiện system call. Có nhất thiết tồn tại một nhân riêng chỉ dành cho container đó không?

### Gợi ý đáp án

1. **Không.** Tính toán trên dữ liệu hợp lệ trong bộ nhớ của tiến trình có thể được CPU thực thi trực tiếp ở user mode.
2. **Không.** Quyền tài khoản và mức đặc quyền CPU là hai khái niệm khác nhau.
3. Có thể có **chuyển từ user mode sang kernel mode** khi thực hiện system call, đồng thời có **context switch** sang luồng khác khi luồng yêu cầu chờ I/O. Chúng không phải cùng một thao tác.
4. **Không.** Mỗi tiến trình thường có ánh xạ địa chỉ ảo riêng; trang vật lý chỉ trùng nếu hệ thống cố ý chia sẻ hoặc có một cơ chế ánh xạ tương ứng.
5. **Không.** Nếu thiếu trang hợp lệ, nhân có thể đưa trang vào bộ nhớ hoặc thiết lập ánh xạ rồi cho lệnh tiếp tục; nếu truy cập bất hợp lệ, hệ điều hành có thể báo lỗi.
6. **Không.** Container thông thường sử dụng nhân của hệ điều hành host với các cơ chế cô lập và hạn chế quyền thích hợp.

## 14. Tóm tắt mô hình tư duy

Khi theo dõi một chương trình trong runtime, hãy lần lượt đặt câu hỏi:

1. **Mã đang chạy ở đâu?** Trong user space, trong mã nhân, trong máy ảo hay một lớp cách ly bổ sung?
2. **CPU đang ở mức đặc quyền nào?** Chỉ thị có được phần cứng cho phép tại mức đó không?
3. **Ai quyết định quyền truy cập?** Chính sách hệ điều hành, quyền bộ nhớ, hay kiểm tra nghiệp vụ của ứng dụng?
4. **Điểm chuyển ranh giới nằm ở đâu?** Lời gọi hệ thống, ngoại lệ, interrupt hay cơ chế chuyển điều khiển khác?
5. **Có chuyển luồng đang chạy không?** Đây là câu hỏi về bộ lập lịch và context switch, khác với chuyển mode.

Đối với phạm vi **runtime của phần mềm nói chung**, không gian người dùng là nơi nhiều chương trình và thư viện hoạt động với quyền hạn được giới hạn; không gian nhân là nơi hệ điều hành thực hiện những chức năng bảo vệ, điều phối và cung cấp tài nguyên; mức đặc quyền CPU giúp thực thi ranh giới ấy. Nắm chắc ba lớp khái niệm này giúp giải thích hệ thống gọi API, truy cập bộ nhớ, xử lý I/O, chuyển ngữ cảnh và cách lỗi lan truyền trong môi trường thực thi.
