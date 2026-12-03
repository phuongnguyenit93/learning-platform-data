# Điểm vào chương trình và thông tin dành cho bộ nạp

Khi một người dùng khởi chạy ứng dụng, hệ thống phải trả lời hai câu hỏi khác nhau: **mã nào được chuẩn bị để chạy?** và **việc thực thi sẽ bắt đầu từ đâu?** Một tệp chỉ chứa các byte mã máy chưa đủ để giải quyết cả hai câu hỏi. Bộ nạp cần biết tệp thuộc định dạng nào, những phần nào phải được ánh xạ vào bộ nhớ, chương trình phụ thuộc gì và địa chỉ nào được dùng để chuyển quyền điều khiển.

Bài học thuộc chương **Mã và tạo tác** của **RUNTIME_FUNDAMENTALS**, hướng đến việc tìm hiểu runtime của chương trình và phần mềm **nói chung, độc lập với ngôn ngữ lập trình**. Ta sẽ xét từ tạo tác trên đĩa đến chương trình đang chạy, đồng thời phân biệt **điểm vào ở mức nhị phân**, **mã khởi tạo runtime** và **điểm bắt đầu xử lý nghiệp vụ**. Các tên gọi và cơ chế chi tiết thay đổi theo hệ điều hành, định dạng tệp và môi trường thực thi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích điểm vào chương trình (*entry point*) là gì và phân biệt nó với hàm xử lý chính của ứng dụng.
2. Mô tả chức năng của bộ nạp và các thông tin nhị phân mà nó có thể cần.
3. Phân biệt địa chỉ trong tệp, địa chỉ tương đối, địa chỉ ảo trong tiến trình và vị trí bắt đầu thực thi.
4. Diễn giải vai trò của ánh xạ bộ nhớ, liên kết động, tái định vị, khởi tạo và chuyển quyền điều khiển.
5. So sánh cách biểu diễn điểm vào trên các hệ thống chạy mã máy, firmware, chương trình được thông dịch và các môi trường thực thi khác.
6. Chẩn đoán một số lỗi xảy ra **trước khi mã ứng dụng chính bắt đầu chạy**.

## 1. Điểm vào chương trình là gì?

**Điểm vào** (*entry point*) là vị trí hoặc quy tắc xác định nơi một thành phần bắt đầu thực thi khi môi trường chuyển quyền điều khiển cho thành phần đó. Tùy lớp đang xét, điểm vào có thể là một **địa chỉ chỉ thị**, một **hàm được gọi theo quy ước**, một **phương thức vòng đời** hoặc một **lệnh khởi chạy**.

Trong mô hình thực thi mã máy thông dụng, điểm vào của một ảnh chương trình (*executable image*) thường được mô tả bởi metadata nhị phân hoặc được xác định qua quy ước của nền tảng. CPU thực thi mã máy bắt đầu từ địa chỉ được thiết lập trong ngữ cảnh chạy; chính CPU không tự đi tìm một hàm có tên mang ý nghĩa nghiệp vụ.

Một chương trình có thể có nhiều vị trí được gọi là điểm vào tùy góc nhìn:

| Lớp quan sát | Điểm vào có thể là | Ai kích hoạt? |
| --- | --- | --- |
| Tạo tác nhị phân | Địa chỉ chỉ thị do metadata chỉ ra. | Bộ nạp hoặc cơ chế khởi chạy nhị phân. |
| Cơ chế khởi tạo runtime | Đoạn mã chuẩn bị môi trường cho ứng dụng. | Mã khởi động, bộ nạp động hoặc cơ chế runtime. |
| Ứng dụng | Hàm chính, handler, vòng lặp sự kiện hoặc điểm nhận công việc. | Runtime hoặc mã khởi động sau khi hoàn tất chuẩn bị. |
| Thư viện/plugin | Hàm khởi tạo, hàm được xuất hoặc callback theo hợp đồng. | Ứng dụng chủ, bộ nạp hoặc khung ứng dụng. |
| Dịch vụ được quản lý | Lệnh chạy, handler hay đơn vị công việc. | Bộ điều phối, dịch vụ lưu trữ hoặc ứng dụng chủ. |

**Cần luôn hỏi: điểm vào của thành phần nào, ở ranh giới nào?** Một tệp thực thi có thể có địa chỉ điểm vào nhị phân duy nhất theo định dạng, nhưng chương trình vẫn có hàng trăm hàm xử lý yêu cầu được gọi sau khi khởi tạo.

### 1.1. Điểm vào không nhất thiết là hàm chính

Trong nhiều hệ thống, công cụ xây dựng sinh mã khởi động để thiết lập trạng thái thực thi rồi mới gọi hàm chính của ứng dụng (thường được gọi là `main` trong một số môi trường). Địa chỉ điểm vào ở mức tệp nhị phân vì vậy có thể trỏ đến **mã khởi động**, không trỏ thẳng đến hàm chính mà lập trình viên viết.

Ví dụ luồng khái niệm:

```text
Hệ thống chấp nhận yêu cầu chạy chương trình
    |
    v
Bộ nạp chuẩn bị ảnh chương trình và ngữ cảnh
    |
    v
Mã khởi động ở điểm vào nhị phân
    |
    +--> Thiết lập trạng thái runtime cần thiết
    +--> Khởi tạo thành phần, dữ liệu hoặc thư viện
    |
    v
Gọi hàm xử lý chính / bộ điều khiển ứng dụng
    |
    v
Xử lý công việc
    |
    v
Trả kết quả cho mã kết thúc hoặc môi trường chủ
```

Đây chỉ là luồng điển hình. Một số chương trình chạy theo sự kiện không có một hàm xử lý nghiệp vụ chính duy nhất; một số được gọi trực tiếp từ host, còn một số bắt đầu tại firmware theo địa chỉ quy định sẵn.

### 1.2. Điểm vào không đồng nghĩa trạng thái sẵn sàng

**Bắt đầu thực thi** và **sẵn sàng phục vụ** là hai mốc khác nhau.

Một máy chủ có thể đã chạy hàng triệu chỉ thị sau điểm vào nhưng vẫn chưa hoàn tất đọc cấu hình, kết nối phụ thuộc hoặc mở cổng mạng. Tín hiệu *readiness* cần có quy ước riêng; không thể chỉ dựa vào việc tiến trình đã được tạo hoặc CPU đã chạy tới điểm vào để kết luận dịch vụ sẵn sàng.

Tương tự, một chương trình có thể thất bại trước khi tới điểm vào của ứng dụng vì tệp bị từ chối, thiếu thư viện hoặc lỗi khởi tạo của bộ nạp động.

## 2. Bộ nạp là gì và vì sao cần metadata?

**Bộ nạp** (*loader*) là cơ chế chuẩn bị một ảnh chương trình hoặc mô-đun để nó có thể được thực thi trong môi trường đích. Trên máy có hệ điều hành, việc này thường do thành phần nhân hệ điều hành, bộ nạp ở không gian người dùng và cơ chế runtime phối hợp. Trong hệ thống nhúng, firmware hoặc bootloader có thể thực hiện một phần vai trò tương đương.

Bộ nạp không thể giả định tùy ý rằng byte đầu tiên của tệp luôn là chỉ thị đầu tiên cần chạy. Tệp thực thi có thể chứa header, các đoạn mã, dữ liệu ban đầu, mô tả ánh xạ, tham chiếu thư viện và thông tin cần thiết cho khởi tạo.

**Metadata dành cho bộ nạp** là thông tin mô tả cấu trúc và cách chuẩn bị tạo tác để chạy. Tùy định dạng và nền tảng, metadata có thể bao gồm:

| Nhóm thông tin | Trả lời câu hỏi | Công dụng điển hình |
| --- | --- | --- |
| Dấu nhận dạng và phiên bản định dạng | Đây là loại tệp gì, có được hỗ trợ không? | Xác thực và chọn cách đọc tệp. |
| Kiến trúc CPU / ISA | Mã máy dành cho kiến trúc nào? | Từ chối bản dựng sai kiến trúc hoặc chọn cơ chế phù hợp. |
| Kiểu và đặc tính ảnh | Tệp là chương trình, thư viện, ảnh có thể tái định vị hay dạng khác? | Xác định quy trình nạp. |
| Điểm vào | Cần chuyển quyền điều khiển đến đâu? | Thiết lập địa chỉ thực thi ở thời điểm phù hợp. |
| Bố trí vùng nhớ | Những byte nào cần xuất hiện ở vùng nhớ nào? | Ánh xạ mã, dữ liệu và vùng chưa khởi tạo. |
| Kích thước, độ căn chỉnh, quyền vùng nhớ | Phải cấp phát bao nhiêu, căn trang thế nào, cho phép đọc/ghi/thực thi ở đâu? | Tạo không gian địa chỉ hợp lệ và bảo vệ vùng nhớ. |
| Liên kết và phụ thuộc | Cần mô-đun nào, tên ký hiệu nào, bảng nào để liên kết? | Nạp thư viện và giải quyết tham chiếu cần thiết. |
| Tái định vị | Những địa chỉ nào phải được điều chỉnh khi vị trí nạp thay đổi? | Hỗ trợ đặt ảnh tại vị trí phù hợp, kể cả khi có ASLR. |
| Khởi tạo đặc biệt | Có cấu hình TLS, constructor, callback hoặc thủ tục khởi tạo nào? | Chuẩn bị trạng thái trước hoặc trong quá trình chuyển điều khiển. |
| Cơ chế an toàn/tin cậy | Có thông tin kiểm tra, chữ ký hay yêu cầu chính sách nào được nền tảng sử dụng? | Phục vụ quyết định cho phép nạp/chạy khi có chính sách tương ứng. |

Không phải định dạng nào cũng chứa toàn bộ nhóm thông tin trên. Một ảnh ROM đơn giản có thể dựa vào vị trí cố định, trong khi tệp thực thi hiện đại thường có cấu trúc phức tạp hơn.

### 2.1. Metadata khác với mã và dữ liệu nghiệp vụ

Có thể hình dung một tệp chương trình theo mô hình sau:

```text
+-------------------------------------------------------+
| Header: nhận dạng, kiến trúc, loại ảnh, entry point    |
+-------------------------------------------------------+
| Mô tả ánh xạ: vị trí, kích thước, quyền, căn chỉnh     |
+-------------------------------------------------------+
| Byte mã máy và dữ liệu khởi tạo                       |
+-------------------------------------------------------+
| Thông tin liên kết, nhập/xuất, tái định vị (nếu có)   |
+-------------------------------------------------------+
| Thông tin phụ trợ cho công cụ (nếu có)                 |
+-------------------------------------------------------+
```

Sơ đồ là **minh họa khái niệm**, không phải bố cục byte thực tế cho một định dạng nhị phân cụ thể. Các bảng metadata có thể nằm ở nhiều vị trí, xen kẽ hoặc tham chiếu tới các vùng khác nhau.

**Mã máy** cung cấp chỉ thị mà CPU có thể thi hành. **Metadata** giúp công cụ và môi trường biết cách nạp, bảo vệ, liên kết và khởi chạy mã đó. **Dữ liệu nghiệp vụ** là dữ liệu chương trình cần để xử lý bài toán; dữ liệu này không tự giải thích cách chạy tạo tác.

### 2.2. Ai đọc và ai sử dụng metadata?

Không phải chỉ một thành phần duy nhất đọc tất cả metadata:

- Cơ chế nhận yêu cầu khởi chạy có thể kiểm tra quyền và định dạng tệp.
- Bộ nạp ảnh có thể đọc các bảng mô tả ánh xạ để tạo vùng nhớ.
- Bộ nạp/liên kết động có thể đọc bảng phụ thuộc, ký hiệu và tái định vị.
- Runtime có thể dùng thông tin khởi tạo luồng, dữ liệu cục bộ hoặc callback.
- Công cụ phân tích và gỡ lỗi có thể dùng bảng ký hiệu, dòng nguồn và các phần bổ sung mà bộ nạp **không cần** để thực thi.

Vì vậy, câu nói “tệp thực thi chứa bảng ký hiệu” không có nghĩa bộ nạp nhất thiết cần mọi bảng ký hiệu để chương trình chạy. Có những thông tin chỉ phục vụ liên kết hoặc gỡ lỗi, và có định dạng tách riêng thông tin dùng lúc nạp với thông tin cho công cụ.

## 3. Địa chỉ điểm vào: offset tệp, địa chỉ ảo và địa chỉ tương đối

Một nhầm lẫn quan trọng là coi mọi số đại diện cho vị trí trong tệp hoặc chương trình đều là cùng một loại địa chỉ.

| Khái niệm | Ý nghĩa | Cách hiểu đúng |
| --- | --- | --- |
| *File offset* | Vị trí byte trong tệp được lưu trữ. | Dùng để tìm nội dung trong tệp; không trực tiếp là địa chỉ CPU thực thi. |
| *Virtual address* (VA) | Địa chỉ trong không gian địa chỉ ảo của tiến trình/ngữ cảnh. | CPU và cơ chế quản lý bộ nhớ sử dụng khi thực thi và truy cập dữ liệu. |
| *Relative virtual address* (RVA) | Độ lệch tính từ một địa chỉ cơ sở của ảnh đã nạp, theo quy ước định dạng. | Có thể cộng với địa chỉ cơ sở phù hợp để ra VA. |
| *Entry address* | Địa chỉ chuyển điều khiển tới khi bắt đầu chạy ảnh hoặc một giai đoạn. | Phải được diễn giải theo định dạng, loại ảnh và cơ chế nạp. |
| Địa chỉ vật lý | Địa chỉ tài nguyên bộ nhớ phần cứng tương ứng. | Không nhất thiết trùng với VA và thường không do ứng dụng người dùng tự chọn. |

### 3.1. Ví dụ minh họa với địa chỉ tương đối

Giả sử một định dạng nhị phân **quy định điểm vào là RVA** và bộ nạp đặt ảnh tại địa chỉ cơ sở ảo `0x400000`. Metadata chỉ ra điểm vào có RVA `0x1200`. Khi đó:

```text
ImageBase = 0x400000
EntryRVA  = 0x001200
EntryVA   = ImageBase + EntryRVA = 0x401200
```

Nếu cùng ảnh được đặt tại cơ sở `0x70000000` và định dạng/cơ chế tái định vị cho phép, điểm vào tương ứng sẽ là:

```text
EntryVA = 0x70000000 + 0x1200 = 0x70001200
```

Các giá trị trên là **ví dụ số học giả định**, không đại diện cho một tệp hoặc hệ điều hành cụ thể. Công thức chỉ áp dụng khi metadata thật sự sử dụng cách biểu diễn RVA. Không được tự áp dụng nó cho mọi định dạng hoặc mọi trường điểm vào.

Giả sử byte chỉ thị tương ứng nằm tại file offset `0x800`. Khi đó `0x800` là vị trí đọc byte từ tệp, còn `0x401200` là vị trí mà CPU có thể thực thi sau khi bộ nạp đã tạo ánh xạ. Mối quan hệ giữa hai giá trị do bảng mô tả ánh xạ xác định; **không thể tự coi file offset bằng RVA hay VA**.

### 3.2. Tái định vị và bố trí ngẫu nhiên

Chương trình có thể dùng địa chỉ cố định theo thiết kế hoặc được nạp tại những địa chỉ thay đổi. Một cơ chế như **ASLR** (*address space layout randomization*) thay đổi bố trí một số vùng địa chỉ để gây khó cho việc dự đoán vị trí mã và dữ liệu. Khi vị trí nạp thay đổi, mã và dữ liệu phải có dạng thích hợp, hoặc những tham chiếu địa chỉ cần được điều chỉnh bằng cơ chế **tái định vị** (*relocation*).

Có sự khác nhau giữa:

- **Mã độc lập vị trí** (*position-independent code*): được tạo theo cách hạn chế phụ thuộc vào địa chỉ nạp cố định.
- **Tạo tác có thể tái định vị**: chứa các quy tắc hoặc bản ghi để hệ thống sửa tham chiếu khi nạp ở vị trí khác.
- **Định vị chỉ thị đầu tiên**: tìm địa chỉ thực tế của điểm vào sau khi ảnh và các thành phần cần thiết đã được bố trí.

Một chương trình có thể dùng nhiều cơ chế trên. **ASLR không có nghĩa CPU tự tìm lại địa chỉ điểm vào**; môi trường nạp phải thiết lập địa chỉ thực thi đúng cho ngữ cảnh chạy.

## 4. Quy trình khởi chạy điển hình của một tệp thực thi

Xét trường hợp phổ biến: hệ điều hành có quản lý tiến trình, thực thi một tệp nhị phân dành cho CPU đích.

```mermaid
flowchart TD
    A["Nhận yêu cầu khởi chạy"] --> B["Kiểm tra đường dẫn, quyền, định dạng, kiến trúc"]
    B --> C{"Chấp nhận tạo tác?"}
    C -->|Không| X["Báo lỗi trước khi chương trình chạy"]
    C -->|Có| D["Tạo ngữ cảnh tiến trình và không gian địa chỉ"]
    D --> E["Ánh xạ các vùng mã, dữ liệu theo metadata"]
    E --> F["Chuẩn bị thư viện / liên kết động nếu cần"]
    F --> G["Thiết lập stack, tham số, trạng thái ban đầu"]
    G --> H["Chuyển quyền tới mã khởi động / bộ nạp động thích hợp"]
    H --> I["Khởi tạo các cơ chế runtime"]
    I --> J["Gọi điểm bắt đầu logic của ứng dụng"]
    J --> K["Chạy công việc"]
```

Sơ đồ này phản ánh **các trách nhiệm**, không áp đặt một thứ tự vi mô duy nhất cho mọi hệ thống. Trong một số nền tảng, nhiều bước được thực hiện xen kẽ; bộ nạp động có thể được chạy trước điểm vào của ảnh ứng dụng và giải quyết phần liên kết sau đó. Có thể phát sinh khởi tạo mô-đun, vùng dữ liệu cục bộ theo luồng hoặc callback ở các mốc đặc thù.

### 4.1. Kiểm tra tạo tác trước khi cấp quyền chạy

Các bước có thể gồm xác định tệp có tồn tại, người yêu cầu có quyền sử dụng, header đúng định dạng, kiến trúc phù hợp, các bảng không vượt ranh giới tệp và chính sách an toàn được thỏa mãn.

Nếu lỗi tại đây, **không có lý do để mong thấy log ở hàm chính của ứng dụng**. Điều cần chẩn đoán là hành vi của bộ nạp và môi trường khởi chạy.

Tùy nền tảng, việc mở và xác thực tệp có thể xảy ra cùng cơ chế tạo tiến trình; không nhất thiết là hai thao tác tách rời có thể quan sát.

### 4.2. Ánh xạ mã và dữ liệu

Một ảnh chương trình có thể gồm các vùng cần quyền khác nhau:

- **Mã thực thi** thường được ánh xạ với quyền thực thi, và thường không cần quyền ghi khi chạy.
- **Dữ liệu khởi tạo** được ánh xạ hoặc sao chép để chương trình dùng.
- **Dữ liệu chưa khởi tạo** có thể được cấp vùng nhớ và đặt giá trị ban đầu theo quy ước của định dạng, không nhất thiết chiếm toàn bộ dung lượng trong tệp.
- **Ngăn xếp và các vùng phụ trợ** được chuẩn bị theo quy ước môi trường, không nhất thiết xuất hiện nguyên vẹn trong tệp thực thi.

Có hệ thống dùng ánh xạ theo nhu cầu (*demand paging*), nên ánh xạ vùng nhớ không có nghĩa mọi byte mã và dữ liệu đã được đọc hết từ đĩa vào RAM vật lý. Việc truy cập lần đầu có thể làm phát sinh lỗi trang được hệ thống xử lý hợp lệ.

### 4.3. Liên kết động và các phụ thuộc

Nếu tạo tác phụ thuộc vào mô-đun khác, bộ nạp động hoặc cơ chế tương ứng có thể cần:

1. Xác định tên hoặc định danh phụ thuộc.
2. Tìm phiên bản phù hợp theo quy tắc và cấu hình.
3. Nạp hoặc ánh xạ các mô-đun vào không gian địa chỉ.
4. Giải quyết những tham chiếu ký hiệu hoặc bảng nhập cần thiết.
5. Áp dụng tái định vị thích hợp.
6. Chạy những thủ tục khởi tạo được hợp đồng nền tảng yêu cầu.

Không phải mọi ký hiệu đều nhất thiết được giải quyết hết ngay lúc khởi chạy; một số môi trường hỗ trợ **liên kết trễ** (*lazy binding*) hoặc cơ chế phân giải khi sử dụng. Ngược lại, thiếu một phụ thuộc bắt buộc có thể khiến khởi chạy thất bại trước khi mã nghiệp vụ bắt đầu.

### 4.4. Thiết lập ngữ cảnh và chuyển quyền điều khiển

Một ngữ cảnh thực thi cần có trạng thái ban đầu thích hợp, chẳng hạn địa chỉ lệnh, thanh ghi, con trỏ ngăn xếp, tham số và những thông tin theo ABI. Khi môi trường chuyển điều khiển, CPU thực thi chỉ thị máy tại vị trí được thiết lập.

**Chuyển điều khiển không đồng nghĩa tự động nhảy tới `main`**. Với một ảnh dùng bộ nạp động, CPU có thể bắt đầu chạy mã của bộ nạp động; mã này cuối cùng chuyển tới mã khởi động của chương trình, và mã khởi động lại có thể gọi điểm chính của ứng dụng.

### 4.5. Hoàn tất và trả quyền điều khiển

Điểm vào và điểm kết thúc có quan hệ nhưng là hai hợp đồng khác nhau. Khi hàm chính trả về, mã khởi động hoặc runtime có thể thực hiện thủ tục kết thúc và truyền trạng thái thoát tới hệ thống. Tiến trình cũng có thể kết thúc qua yêu cầu thoát tường minh, lỗi không khôi phục được hoặc bị chấm dứt từ bên ngoài.

Không thể suy ra rằng mọi thủ tục dọn dẹp sẽ chạy khi tiến trình bị kết thúc cưỡng bức, mất nguồn hoặc môi trường bị hủy.

## 5. Một số định dạng tạo tác và cách biểu diễn điểm vào

Không có một định dạng nhị phân thực thi phổ quát cho mọi hệ thống. Bảng sau đưa ra những ví dụ đại diện, tập trung vào **ý nghĩa metadata**, không yêu cầu người học ghi nhớ offset byte của các header.

| Môi trường/tạo tác | Cách biểu diễn điểm vào hoặc điều kiện bắt đầu | Thông tin nạp liên quan |
| --- | --- | --- |
| **ELF** trên nhiều hệ thống tương tự Unix | Header có trường `e_entry` biểu diễn địa chỉ điểm vào theo quy tắc ELF; khi có bộ thông dịch động, hệ thống có thể chuyển quyền trước cho nó. | Program headers, các đoạn `PT_LOAD`, thông tin trình thông dịch `PT_INTERP` (nếu có), thông tin động và tái định vị. |
| **PE** trong môi trường Windows thông dụng | `AddressOfEntryPoint` là RVA đến điểm vào của ảnh theo quy tắc PE; địa chỉ thực tế phụ thuộc cơ sở nạp. | PE headers, section table, imports, base relocations, yêu cầu subsystem, v.v. |
| **Mach-O** trên các hệ thống dùng định dạng này | Các load command, chẳng hạn `LC_MAIN` ở một số tệp thực thi, mô tả thông tin bắt đầu theo quy tắc nền tảng. | Segments, load commands, dynamic linker và thư viện phụ thuộc. |
| **Firmware/ảnh bare-metal** | Có thể dựa vào bảng vector, địa chỉ reset hoặc quy ước cố định của bộ xử lý/bo mạch. | Bản đồ bộ nhớ, vùng khởi động, quy tắc khởi tạo phần cứng. |
| **Mô-đun của máy ảo hoặc WebAssembly** | Có thể có hàm khởi tạo, quy tắc thực thi lúc khởi tạo hoặc các hàm được host gọi. | Metadata cấp môi trường ảo, imports/exports, kiểu, bộ nhớ và bảng chức năng. |
| **Script được giao cho bộ thông dịch** | Điểm bắt đầu của chương trình được xác định qua quy tắc của trình thông dịch/host, không phải địa chỉ chỉ thị native ngay trong script. | Tệp script, cấu hình bộ thông dịch và cơ chế gọi. |

**Lưu ý về ELF:** Khi phân tích quá trình thực thi, cần tách `e_entry` của ảnh chương trình khỏi điểm bắt đầu thực tế của bộ thông dịch/liên kết động nếu cơ chế đó được dùng. `PT_LOAD` mô tả những vùng cần nạp. Các **program header** phục vụ việc thực thi trực tiếp hơn so với **section header**; section header có thể chủ yếu dành cho công cụ liên kết, phân tích và có trường hợp không cần thiết cho nạp lúc chạy.

**Lưu ý về PE:** `AddressOfEntryPoint` không phải file offset. Đây là giá trị tương đối theo quy ước PE và phải được diễn giải cùng cơ sở ảnh. Entry point có thể trỏ vào mã khởi động do công cụ xây dựng cung cấp.

**Lưu ý về Mach-O:** Các load command mới là nơi trình bày những mô tả quan trọng cho việc nạp, liên kết và điểm bắt đầu; không nên áp quy tắc trường header của ELF hay PE sang Mach-O.

**Lưu ý về firmware:** Một số CPU khởi động từ vị trí hoặc vector do kiến trúc/firmware quy định. Vì thế điểm bắt đầu có thể do **phần cứng và bố trí bộ nhớ** quyết định, thay vì một trường entry point của tệp thực thi kiểu hệ điều hành.

### 5.1. Thư viện chia sẻ không giống chương trình chạy độc lập

Một thư viện động có thể chứa nhiều hàm được xuất (*exports*) và các thủ tục khởi tạo. Nhưng điều đó không có nghĩa người dùng có thể khởi chạy thư viện như một chương trình độc lập, hay mọi hàm xuất đều là điểm vào của tiến trình.

Cần phân biệt:

- **Điểm vào nhị phân của chương trình:** nơi chuỗi khởi chạy của ảnh chương trình bắt đầu.
- **Điểm khởi tạo mô-đun:** mã được gọi khi mô-đun được nạp/khởi tạo theo quy tắc môi trường.
- **Hàm được xuất:** giao diện để một thành phần khác gọi khi cần.
- **Callback/handler:** mã được host hay bộ điều phối gọi khi xảy ra sự kiện.

Một plugin có thể không có “hàm chính” mà chờ ứng dụng chủ gọi các điểm đăng ký. Một thư viện có thể được nạp thành công nhưng chưa có hàm xử lý nào của nó được gọi.

### 5.2. Lệnh khởi chạy trong container cũng là một loại điểm vào khác

Trong môi trường container, một trường cấu hình thường được gọi là `ENTRYPOINT` có thể chỉ định **lệnh và đối số** để chạy khi container bắt đầu. Đây là quy ước của công cụ quản lý container, không phải địa chỉ chỉ thị mà CPU sẽ nhận trong thanh ghi chương trình.

Đường đi khái niệm:

```text
Cấu hình container: chạy chương trình X với tham số Y
    -> cơ chế container tạo tiến trình phù hợp
    -> hệ điều hành xử lý tệp X theo định dạng và quyền
    -> bộ nạp chuẩn bị ảnh thực thi
    -> CPU chạy mã máy tại điểm vào thích hợp
```

Những tầng “điểm vào” này cùng tồn tại nhưng **khác cấp trừu tượng**. Đây cũng là lý do không nên dùng cùng một thuật ngữ để suy ra chi tiết thấp hơn khi chưa xác định tầng đang nói tới.

## 6. Vai trò của công cụ xây dựng và bộ liên kết

Một tạo tác có thể được tạo từ nhiều thành phần mã và dữ liệu. Công cụ xây dựng cùng **bộ liên kết** (*linker*) có thể sắp xếp các phần, giải quyết tham chiếu đã biết, chọn điểm vào nhị phân và tạo ra metadata để bộ nạp thực hiện phần việc còn lại.

Có thể xem ba thời điểm:

| Thời điểm | Ví dụ công việc | Kết quả |
| --- | --- | --- |
| **Tạo bản dựng** | Tạo mã máy, sắp xếp các phần, tạo bảng ký hiệu/tái định vị, đặt trường điểm vào. | Tạo tác có thể được bộ nạp nhận diện. |
| **Nạp** | Chọn địa chỉ, ánh xạ vùng nhớ, nạp thư viện, giải quyết phụ thuộc cần thiết, thiết lập ngữ cảnh. | Ảnh chương trình sẵn sàng để chuyển điều khiển trong điều kiện đã xác định. |
| **Đang chạy** | Thực thi mã khởi động, khởi tạo runtime, gọi logic ứng dụng, có thể nạp thêm mô-đun theo nhu cầu. | Hành vi ứng dụng và tương tác với môi trường. |

Không phải mọi liên kết đều hoàn tất trước khi chạy. Khi chương trình tải plugin hoặc thư viện trong lúc hoạt động, một phần công việc nạp và liên kết xảy ra muộn hơn.

### 6.1. Ký hiệu và điểm vào

**Ký hiệu** (*symbol*) là tên hoặc định danh để mô tả vị trí của hàm, dữ liệu hoặc thực thể phục vụ liên kết và công cụ. Một số hệ thống có tên ký hiệu đặc biệt cho mã khởi động, nhưng **CPU không chạy chương trình bằng cách tra cứu tên ký hiệu**. CPU thực thi theo trạng thái địa chỉ và chỉ thị máy.

Điểm vào nhị phân có thể được tạo từ tên ký hiệu trong giai đoạn liên kết, rồi được ghi thành địa chỉ theo quy ước định dạng. Khi chạy, bộ nạp có thể không cần tên ký hiệu gốc đó.

Việc tên hàm chính xuất hiện trong mã nguồn, thư viện hay bảng ký hiệu **không đủ** để xác định địa chỉ chỉ thị đầu tiên mà CPU sẽ thực hiện.

### 6.2. Liên kết tĩnh và liên kết động

- **Liên kết tĩnh:** nhiều thành phần phụ thuộc được đưa vào tạo tác cuối cùng trong giai đoạn xây dựng. Điều này có thể giảm một số yêu cầu phụ thuộc ngoài lúc chạy, nhưng bản thân chương trình vẫn cần môi trường thực thi phù hợp.
- **Liên kết động:** tạo tác giữ những tham chiếu phải được môi trường nạp hoặc runtime giải quyết bằng mô-đun khác. Nó có thể giảm sao chép mã và cho phép chia sẻ/cập nhật phụ thuộc theo chính sách hệ thống, nhưng phát sinh các yêu cầu tương thích và tìm kiếm thư viện.

Không phải “có liên kết tĩnh” đồng nghĩa không cần bộ nạp; cũng không phải “có liên kết động” đồng nghĩa mọi liên kết phải xảy ra trước khi CPU thực thi bất kỳ chỉ thị nào. Chuỗi chính xác phụ thuộc định dạng và nền tảng.

## 7. Mã khởi động thường làm gì trước khi ứng dụng chạy?

Trong nhiều nền tảng, mã khởi động ở tầng nhị phân và runtime thực hiện các công việc mà mã nghiệp vụ không thể mặc nhiên giả định đã hoàn tất. Ví dụ:

1. Nhận hoặc xử lý đối số khởi chạy và thông tin môi trường được hệ thống cung cấp.
2. Thiết lập trạng thái mà ABI và runtime yêu cầu.
3. Chuẩn bị trạng thái của thư viện, bộ cấp phát hoặc các dịch vụ hỗ trợ nếu có.
4. Khởi tạo dữ liệu hoặc thành phần có quy tắc khởi tạo trước điểm logic của ứng dụng.
5. Chuẩn bị cơ chế xử lý lỗi, vòng lặp sự kiện hoặc đăng ký callback theo hợp đồng.
6. Gọi điểm chính của ứng dụng, hoặc chuyển quyền cho môi trường host.
7. Nhận kết quả, chạy thủ tục kết thúc phù hợp và chuyển trạng thái thoát.

**Không phải mọi runtime đều thực hiện toàn bộ công việc này**, và thứ tự một số công đoạn do ABI, nền tảng hoặc thiết kế chương trình quyết định. Đặc biệt, các thủ tục khởi tạo thư viện có thể chạy trước khi điểm vào nghiệp vụ được gọi; cần tránh đặt giả định tùy tiện về thứ tự giữa những mô-đun không được hợp đồng quy định.

### 7.1. Khi ứng dụng không có một điểm vào đơn nhất

Một số kiểu thực thi có nhiều điểm được gọi bởi host:

- **Ứng dụng có vòng lặp sự kiện:** sau khởi tạo, hành vi chính được kích hoạt bằng sự kiện người dùng hoặc I/O.
- **Dịch vụ xử lý yêu cầu:** có mã khởi động, sau đó nhiều handler được gọi cho từng yêu cầu.
- **Plugin:** phụ thuộc vào hợp đồng của ứng dụng chủ và các hàm callback.
- **Tác vụ ngắn hạn được quản lý:** host có thể tìm và gọi một handler khi có công việc.
- **Mô-đun được nạp động:** chỉ bắt đầu thực hiện logic khi nhận lệnh gọi theo giao diện đã thỏa thuận.

Như vậy, “điểm vào của chương trình” cần được diễn đạt đúng cấp: **khởi đầu tiến trình**, **khởi đầu một mô-đun** hay **khởi đầu một yêu cầu**.

## 8. Bộ nạp và yêu cầu an toàn

Metadata không chỉ là hướng dẫn bố trí dữ liệu; việc tin tưởng và diễn giải sai nó có thể ảnh hưởng trực tiếp tới khả năng chạy an toàn. Một hệ thống nạp cần áp dụng các quy tắc kiểm tra phù hợp với định dạng và môi trường.

### 8.1. Xác thực cấu trúc

Một số câu hỏi cần được kiểm tra trong bộ nạp và công cụ liên quan:

- Header có đúng định dạng và phiên bản được hỗ trợ?
- Các offset, kích thước, bảng tham chiếu có nằm trong phạm vi hợp lệ, không tràn số?
- Các đoạn yêu cầu ánh xạ có kích thước, căn chỉnh và quyền phù hợp?
- Địa chỉ điểm vào sau diễn giải có hợp lệ theo quy tắc định dạng?
- Thư viện và cơ chế liên kết có đáp ứng yêu cầu của ảnh chương trình?
- Chính sách tin cậy, xác thực chữ ký hoặc quyền thực thi **nếu được triển khai** có cho phép chạy?

Việc một tệp có “magic bytes” nhận dạng định dạng **không đủ** để chứng minh toàn bộ nội dung hợp lệ hay an toàn. Ngược lại, có nền tảng cho phép chạy các loại tạo tác không dùng header tệp thực thi truyền thống nhờ cơ chế diễn giải hoặc quy ước firmware.

### 8.2. Quyền bộ nhớ và địa chỉ điểm vào

Bộ nạp có thể áp dụng các quyền bộ nhớ tách biệt giữa vùng mã và dữ liệu. Các chính sách như không cho thực thi trên trang dữ liệu (*NX/DEP*) hoặc hạn chế trang vừa ghi vừa thực thi (*W^X*) giúp giảm một số đường khai thác lỗi. Tính hiệu lực tùy phần cứng, hệ điều hành và cấu hình.

Một địa chỉ điểm vào “đúng phép tính” nhưng nằm trong vùng không được phép thực thi vẫn không bảo đảm chương trình bắt đầu thành công. Tương tự, quá trình giải quyết phụ thuộc động có thể thay đổi chuỗi thực thi hoặc bề mặt tấn công nếu đường dẫn tìm thư viện không được quản lý đúng.

### 8.3. Metadata là dữ liệu đầu vào, không phải bằng chứng tin cậy

Bộ nạp phải xem những thông tin đọc từ tệp là dữ liệu cần được kiểm tra. Chữ ký số hay cơ chế xác minh nguồn gốc có thể được áp dụng tùy nền tảng, nhưng **sự tồn tại của một trường mô tả chữ ký không đồng nghĩa tệp đã được hệ thống xác minh**.

Việc định rõ ai cung cấp tạo tác, ai được quyền thay đổi nó và chính sách nào quyết định cho chạy là một phần của hợp đồng triển khai, nằm ngoài ý nghĩa đơn thuần của địa chỉ điểm vào.

## 9. Chẩn đoán lỗi: chương trình đã tới điểm vào hay chưa?

Khi không thấy chương trình tạo kết quả, câu hỏi đầu tiên nên là **việc thực thi đã đi tới giai đoạn nào**. Đừng mặc định lỗi nằm trong hàm chính.

| Hiện tượng | Khả năng liên quan | Cách kiểm tra ở mức khái niệm |
| --- | --- | --- |
| Tệp không được hệ thống nhận là chương trình thực thi. | Sai định dạng, sai kiến trúc, thiếu quyền hoặc điều kiện khởi chạy. | Kiểm tra loại tệp, kiến trúc, chính sách hệ thống và lỗi từ lệnh khởi chạy. |
| Báo thiếu mô-đun hoặc thư viện phụ thuộc. | Bộ nạp động không tìm được thành phần hoặc phiên bản phù hợp. | Kiểm tra phụ thuộc, quy tắc tìm kiếm và tính tương thích. |
| Lỗi xảy ra ngay khi khởi chạy, không có log ứng dụng. | Bị từ chối lúc nạp, lỗi tái định vị, khởi tạo runtime hoặc callback. | Phân biệt log của hệ thống/bộ nạp với log của ứng dụng; xác định sự kiện sớm nhất. |
| Lỗi chỉ thị không hợp lệ. | CPU không hỗ trợ tính năng ISA; luồng điều khiển nhảy sai; mã bị hỏng. | Kiểm tra bản dựng, tính năng CPU và địa chỉ xảy ra lỗi. |
| Vi phạm truy cập bộ nhớ tại giai đoạn khởi động. | Ánh xạ, quyền, địa chỉ hoặc mã khởi tạo không hợp lệ. | Xác định vùng nhớ và vị trí lệnh đang chạy. |
| Tiến trình đã tồn tại nhưng chưa phục vụ yêu cầu. | Đang khởi tạo, chờ phụ thuộc, kẹt trong một bước hoặc chưa báo sẵn sàng. | Kiểm tra trạng thái khởi tạo và tín hiệu readiness. |
| Chạy được trên máy A nhưng không trên máy B. | Khác kiến trúc, ABI, loader, thư viện, cấu hình hoặc chính sách an toàn. | So sánh hợp đồng tương thích của tạo tác với hai môi trường. |
| Có thể gọi plugin nhưng không có hoạt động ngay lúc nạp. | Plugin chỉ chạy khi host gọi callback, không có điểm vào nghiệp vụ tự động. | Xem hợp đồng khởi tạo và các điểm gọi của host. |

Một lỗi có thể xảy ra ở nhiều lớp. Ví dụ, “không tìm thấy entry point” có thể nói về **một ký hiệu/hàm xuất mà host muốn tìm**, khác với lỗi **địa chỉ entry point của ảnh thực thi**. Nội dung thông báo và nguồn phát ra rất quan trọng.

### 9.1. Quy trình kiểm tra từng lớp

```mermaid
flowchart TD
    A["Không thấy hành vi ứng dụng"] --> B{"Hệ thống chấp nhận tạo tác?"}
    B -->|Không| C["Kiểm tra định dạng, ISA, quyền, chính sách"]
    B -->|Có| D{"Ánh xạ và liên kết thành công?"}
    D -->|Không| E["Kiểm tra vùng nạp, thư viện, tái định vị"]
    D -->|Có| F{"Khởi tạo runtime thành công?"}
    F -->|Không| G["Kiểm tra mã startup, constructor, cấu hình"]
    F -->|Có| H{"Logic ứng dụng đã nhận điều khiển?"}
    H -->|Không| I["Kiểm tra điều kiện kích hoạt/handler/host"]
    H -->|Có| J["Kiểm tra xử lý nghiệp vụ và phụ thuộc khi chạy"]
```

Quy trình này giúp chọn đúng nguồn bằng chứng. Nếu bộ nạp từ chối tệp, việc đặt thêm log trong hàm chính có thể không đem lại thông tin nào vì đường thực thi chưa đi tới đó.

## 10. Ví dụ xuyên suốt: một chương trình xử lý tệp

Giả sử một tạo tác được thiết kế để nhận đường dẫn đầu vào, kiểm tra dữ liệu rồi xuất báo cáo. Công cụ xây dựng tạo tệp thực thi và gắn metadata để bộ nạp nhận diện. Trên hệ điều hành hỗ trợ định dạng đó, một lượt chạy điển hình diễn ra:

1. Người dùng yêu cầu khởi chạy, kèm đường dẫn tệp đầu vào.
2. Cơ chế hệ thống kiểm tra tệp thực thi và các điều kiện khởi chạy.
3. Bộ nạp đọc mô tả các đoạn, ánh xạ mã và dữ liệu, chuẩn bị phụ thuộc.
4. Hệ thống thiết lập ngữ cảnh chạy và chuyển quyền theo quy tắc điểm vào.
5. Mã khởi động và runtime thiết lập trạng thái cần thiết rồi gọi logic xử lý.
6. Ứng dụng kiểm tra dữ liệu, tính toán và tạo báo cáo qua dịch vụ hệ thống.
7. Ứng dụng hoặc runtime chuyển trạng thái kết thúc cho môi trường gọi.

Ba biến thể cho thấy ranh giới lỗi khác nhau:

**Biến thể A: sai kiến trúc.** Người dùng mang tệp tạo cho một ISA sang máy chỉ hỗ trợ ISA khác. Hệ thống có thể từ chối ảnh từ bước nhận diện/nạp hoặc chọn cơ chế tương thích nếu môi trường có hỗ trợ. Mã nghiệp vụ không tự sửa được vấn đề sai kiến trúc khi chưa chạy.

**Biến thể B: thiếu thư viện bắt buộc.** Ảnh chính đúng kiến trúc nhưng tham chiếu đến mô-đun động không có trong môi trường. Lỗi có thể xuất hiện trong giai đoạn nạp/liên kết trước khi logic xử lý được gọi. Việc sửa đường dẫn tệp dữ liệu đầu vào sẽ không giải quyết lỗi liên kết đó.

**Biến thể C: quyền đọc dữ liệu bị từ chối.** Bộ nạp nạp ảnh thành công, mã khởi động và logic ứng dụng đã chạy. Khi mở tệp đầu vào, hệ thống trả lỗi quyền truy cập. Đây là lỗi **trong quá trình xử lý yêu cầu**, không phải lỗi điểm vào hoặc metadata nhị phân.

| Điều kiện | Bộ nạp thành công? | Có thể tới mã ứng dụng? | Trọng tâm khắc phục |
| --- | --- | --- | --- |
| Ảnh không phù hợp ISA, không có cơ chế tương thích | Thường không | Không | Tạo bản dựng phù hợp hoặc chọn môi trường hỗ trợ. |
| Phụ thuộc động bắt buộc không thể giải quyết trước khởi chạy | Không hoàn tất | Thường không | Bảo đảm phụ thuộc/ABI và chính sách tìm kiếm phù hợp. |
| Tệp đầu vào ứng dụng không có quyền đọc | Có thể có | Có thể có | Kiểm tra quyền và xử lý lỗi I/O của ứng dụng. |
| Ứng dụng còn đang khởi tạo | Có thể có | Mã startup đã chạy | Xác định điều kiện sẵn sàng và mốc khởi tạo. |

Khi nói “bộ nạp thành công”, cần xác định mức: đọc header, ánh xạ ảnh, hoàn tất liên kết hay đã chuyển quyền. Các hệ thống khác nhau có thể báo lỗi ở thời điểm khác nhau.

## 11. Hướng dẫn đặc tả và kiểm thử điểm vào

Một mô tả triển khai tốt nên cung cấp đủ thông tin để người khác biết cách chạy tạo tác và hiểu kết quả thất bại. Các câu hỏi thực tế:

1. **Tạo tác là loại nào?** Chương trình thực thi, thư viện, mô-đun của máy ảo, firmware, script hay cấu hình lệnh chạy?
2. **Ai khởi chạy?** Hệ điều hành, firmware, host, công cụ điều phối hay người dùng?
3. **Yêu cầu tương thích là gì?** ISA, ABI, phiên bản hệ thống, thư viện, quyền, tính năng phần cứng.
4. **Điểm vào ở tầng nào?** Địa chỉ nhị phân, hàm xử lý chính, callback hay lệnh chạy?
5. **Ai làm khởi tạo và khi nào coi là sẵn sàng?** Runtime, liên kết động, host hay ứng dụng?
6. **Hệ thống báo lỗi ở đâu trước và sau điểm vào?** Mã lỗi, thông báo loader, log startup, trạng thái dịch vụ.
7. **Đâu là tín hiệu thành công?** Đã tạo tiến trình, đã khởi tạo xong, đã xử lý xong yêu cầu hay đã ghi dữ liệu bền vững?

### 11.1. Các trường hợp kiểm thử cơ bản

| Kịch bản | Điều cần quan sát |
| --- | --- |
| Tạo tác đúng định dạng, đúng kiến trúc, đủ phụ thuộc | Hệ thống chuyển quyền thành công và chương trình chạy theo hợp đồng. |
| Tạo tác sai kiến trúc | Lỗi tương thích được nhận diện hoặc cơ chế tương thích được kích hoạt theo chính sách, không diễn giải tùy tiện byte lạ. |
| Tệp thiếu/méo metadata quan trọng | Bộ nạp từ chối an toàn, báo lỗi phù hợp. |
| Thiếu thư viện bắt buộc | Báo lỗi từ giai đoạn liên kết/nạp tương ứng. |
| Điểm vào hoặc vùng nhớ không hợp lệ | Không thực thi ngoài phạm vi được phép; lỗi được báo theo cơ chế nền tảng. |
| Tạo tác cần relocation nhưng không được nạp ở vị trí dự tính | Bộ nạp thực hiện relocation hợp lệ hoặc từ chối theo hợp đồng. |
| Runtime khởi tạo thất bại | Không đánh dấu ứng dụng sẵn sàng khi khởi tạo chưa thành công. |
| Plugin chỉ có callback | Hành vi kích hoạt khi host gọi đúng giao diện, không tự giả định tự chạy. |

Các tình huống trên nhằm kiểm tra hợp đồng của hệ thống đang học, không yêu cầu thử chạy tệp bị hỏng trên môi trường sản xuất. Việc kiểm thử bộ nạp hay metadata không tin cậy nên thực hiện trong môi trường cô lập phù hợp.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Điểm vào luôn là hàm `main`.” | Điểm vào nhị phân thường là startup code; logic ứng dụng được gọi ở giai đoạn phù hợp và có thể không có một hàm chính duy nhất. |
| “Byte đầu tiên của tệp là chỉ thị đầu tiên.” | File có header và dữ liệu phụ; bộ nạp dùng metadata để biết đoạn nào cần ánh xạ, bắt đầu ở đâu. |
| “Địa chỉ entry point là số byte tính từ đầu file.” | Tùy định dạng: có thể là VA, RVA, offset theo một vùng hay quy ước khác. |
| “CPU tự đọc tệp thực thi và biết thư viện phụ thuộc.” | CPU thực thi chỉ thị; cơ chế phần mềm hệ thống/firmware thực hiện nạp, liên kết và thiết lập trạng thái. |
| “Một lần có tiến trình là dịch vụ đã sẵn sàng.” | Tiến trình có thể còn trong giai đoạn startup hoặc đang chờ phụ thuộc. |
| “Mọi dữ liệu trong tệp đều phải được đọc hết vào RAM trước khi chạy.” | Có môi trường dùng ánh xạ theo nhu cầu và chỉ đưa trang vào RAM khi sử dụng. |
| “Có định dạng ELF/PE/Mach-O là đủ để chạy trên mọi hệ điều hành.” | Tính tương thích còn phụ thuộc ISA, ABI, loader, phụ thuộc, quyền và cấu hình. |
| “Thư viện nào cũng có entry point giống chương trình độc lập.” | Thư viện có thể có mã khởi tạo và nhiều hàm xuất, được gọi theo hợp đồng của môi trường chủ. |
| “Container `ENTRYPOINT` chính là địa chỉ lệnh đầu tiên của CPU.” | Đây thường là cấu hình lệnh khởi chạy ở cấp container; điểm vào nhị phân nằm ở cấp tệp thực thi. |
| “Tạo tác có chữ ký nghĩa là đã được xác minh.” | Việc xác minh phụ thuộc chính sách và cơ chế xác thực thực tế của nền tảng. |

## 13. Bài tập thực hành tư duy

**Tình huống 1.** Một tệp thực thi được tạo cho cùng họ CPU với máy đích, nhưng khi chạy báo không tìm thấy thư viện. Người học khẳng định CPU không hiểu mã máy.

- Hãy xác định bước nào có khả năng thất bại và những bằng chứng cần thu thập.
- Giải thích vì sao tính tương thích ISA chưa bảo đảm khả năng khởi chạy.

**Gợi ý:** Kiểm tra thông báo từ môi trường nạp, tên và phiên bản thư viện, quy tắc tìm kiếm, ABI. Lỗi có thể xảy ra ở nạp/liên kết động dù CPU hỗ trợ ISA của mã máy chính.

**Tình huống 2.** Một bảng mô tả ảnh ghi điểm vào là RVA `0x1800` và ảnh được nạp ở địa chỉ cơ sở `0x500000`. Một người cho rằng CPU bắt đầu chạy tại địa chỉ `0x1800`.

- Nếu định dạng sử dụng RVA, hãy tính VA tương ứng.
- Nêu điều kiện khiến số tính ra chưa đủ để khẳng định chương trình chạy thành công.

**Gợi ý:** VA bằng `0x501800`. Còn cần ánh xạ đúng, quyền thực thi, kiến trúc phù hợp, liên kết/khởi tạo và cơ chế chuyển điều khiển đúng. Đây không phải mặc định cho các định dạng không dùng RVA.

**Tình huống 3.** Một dịch vụ đã được tạo tiến trình nhưng kiểm tra readiness vẫn báo chưa sẵn sàng.

- Chỉ ra vì sao đây không nhất thiết là lỗi điểm vào.
- Đề xuất những mốc cần phân biệt trong quan sát.

**Gợi ý:** Phân biệt tiến trình được tạo, bộ nạp hoàn tất, mã startup đã chạy, runtime/ứng dụng khởi tạo, phụ thuộc đã sẵn sàng và dịch vụ bắt đầu nhận công việc.

**Tình huống 4.** Một plugin có ba hàm được xuất nhưng không có mã chạy ngay khi nạp. Người dùng kết luận tạo tác thiếu điểm vào.

**Gợi ý:** Cần biết hợp đồng của host. Các hàm xuất có thể là điểm gọi hợp lệ khi host kích hoạt. Không nhất thiết phải có một điểm vào tiến trình giống tệp thực thi độc lập.

## Ghi nhớ

- **Điểm vào** là quy tắc xác định nơi một thành phần bắt đầu thực thi; phải nói rõ cấp nhị phân, runtime, ứng dụng, mô-đun hay host.
- **Bộ nạp** sử dụng thông tin của tạo tác để nhận diện, ánh xạ, liên kết, thiết lập điều kiện chạy và chuyển quyền phù hợp.
- **Metadata nhị phân** có thể chứa ISA, bố trí vùng nhớ, quyền, phụ thuộc, tái định vị và điểm vào; mỗi định dạng có quy tắc riêng.
- **File offset, RVA và VA khác nhau**; địa chỉ CPU dùng khi chạy phải được diễn giải theo cơ chế ánh xạ thực tế.
- **Điểm vào nhị phân không đồng nhất với hàm xử lý chính**, và cũng không đồng nghĩa ứng dụng đã sẵn sàng phục vụ.
- **Lỗi có thể xuất hiện trước khi logic ứng dụng bắt đầu**: hãy chẩn đoán theo thứ tự nhận dạng tạo tác, nạp, liên kết, khởi tạo và xử lý nghiệp vụ.
- Kiến thức này thuộc **runtime của chương trình và phần mềm nói chung**, không bị ràng buộc bởi một ngôn ngữ lập trình riêng lẻ.
