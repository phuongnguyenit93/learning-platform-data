# Chi phí năng lượng, lưu trữ và lựa chọn sử dụng tài nguyên phù hợp

Một chương trình chạy đúng chức năng vẫn có thể sử dụng quá nhiều bộ nhớ, khiến máy chủ hoạt động liên tục, lưu dữ liệu lâu hơn cần thiết hoặc truyền cùng một nội dung hàng nghìn lần. Những lựa chọn ấy ảnh hưởng đến chi phí vận hành, khả năng phục vụ người dùng, độ tin cậy, quyền riêng tư và tác động môi trường. Vì vậy, **sử dụng tài nguyên phù hợp là một phần của trách nhiệm nghề nghiệp của người làm công nghệ**.

Trong nền tảng khoa học máy tính, tư duy tính toán, biểu diễn thông tin, thuật toán, cấu trúc dữ liệu và độ phức tạp giúp ta hiểu **vì sao một chương trình tiêu thụ tài nguyên**. Kiến thức về hệ điều hành, mạng và cơ sở dữ liệu giúp ta xác định **tài nguyên được sử dụng ở đâu**. Bài học này kết nối các khái niệm ấy với những quyết định thiết kế và vận hành thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **công suất**, **điện năng**, **dung lượng lưu trữ**, **lưu lượng mạng**, **chi phí tiền** và **phát thải ước tính**.
2. Giải thích vì sao chương trình hoặc dịch vụ cần CPU/GPU, RAM, ổ đĩa, mạng và điện.
3. Tính thử điện năng, dung lượng vật lý, chi phí lưu trữ với các giả định và đơn vị rõ ràng.
4. So sánh thuật toán, chính sách lưu dữ liệu, sao lưu, bộ nhớ đệm và phương án triển khai cùng các đánh đổi về hiệu năng, bảo mật, tính sẵn sàng.
5. Đề xuất quy trình đo lường và cải thiện hiệu quả tài nguyên trong khi duy trì những yêu cầu của người dùng.

## 1. Tài nguyên của một hệ thống đến từ đâu?

Một yêu cầu tải ảnh sản phẩm có thể liên quan đến thiết bị người dùng, mạng truyền dữ liệu, máy chủ ứng dụng, cơ sở dữ liệu, kho lưu trữ và hệ thống sao lưu.

~~~mermaid
flowchart LR
    A["Thiết bị người dùng"] -->|"Yêu cầu và dữ liệu"| B["Mạng / CDN"]
    B --> C["Máy chủ ứng dụng"]
    C --> D[("Cơ sở dữ liệu")]
    C --> E[("Kho lưu trữ")]
    E --> F[("Sao lưu / lưu trữ dài hạn")]
    G["Điện, làm mát, thiết bị vật lý"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    G -.-> F
~~~

| Tài nguyên | Đơn vị hoặc chỉ báo thường gặp | Nhu cầu phát sinh khi nào? |
|---|---|---|
| **CPU/GPU** | Thời gian xử lý, mức sử dụng, số phép tính | Tính toán, giải mã, học máy, xử lý ảnh, truy vấn phức tạp |
| **RAM** | MB, GB; mức sử dụng cực đại | Giữ cấu trúc dữ liệu, tiến trình, cache, bộ đệm |
| **Ổ lưu trữ** | GB, TB; lượt đọc/ghi, IOPS | Lưu tệp, dữ liệu, nhật ký, bản sao, chỉ mục |
| **Mạng** | GB truyền tải, băng thông, độ trễ | Gửi ảnh/video, gọi API, đồng bộ dữ liệu |
| **Điện và làm mát** | W, kW, kWh; hiệu quả hạ tầng | Vận hành máy tính, thiết bị mạng và hạ tầng |
| **Thiết bị và vật liệu** | Số máy, vòng đời, linh kiện | Sản xuất, sửa chữa, nâng cấp và thải bỏ phần cứng |

Những đại lượng này **liên quan nhưng không thể thay thế cho nhau**. Ví dụ, giảm RAM không tự động đồng nghĩa giảm điện năng; nén dữ liệu có thể giảm số byte truyền đi nhưng cần thêm thời gian CPU; máy chủ chạy rảnh vẫn có thể tiêu thụ điện.

### Chi phí theo vòng đời

Nên xem xét tác động của công nghệ qua ba giai đoạn:

1. **Sản xuất hạ tầng:** chế tạo chip, ổ đĩa, máy chủ và thiết bị mạng cần vật liệu, năng lượng và vận chuyển.
2. **Vận hành:** sử dụng điện, làm mát, bảo trì, kết nối mạng và một số trường hợp sử dụng nước trong hạ tầng.
3. **Nâng cấp, tái sử dụng, thải bỏ:** kéo dài tuổi thọ, sửa chữa, thay thế và tái chế thiết bị.

Không nên chỉ xét điện năng lúc chạy phần mềm mà bỏ qua nhu cầu mua thêm thiết bị. Nhưng cũng không thể khẳng định giữ thiết bị cũ lâu hơn luôn tốt: thiết bị cũ có thể kém hiệu quả, không đáp ứng yêu cầu bảo mật hoặc độ tin cậy.

## 2. Công suất, điện năng và chi phí: tránh nhầm đơn vị

**Công suất điện (power)** là tốc độ sử dụng năng lượng, đo bằng **watt (W)** hoặc **kilowatt (kW)**. **Điện năng (energy)** là lượng năng lượng sử dụng trong một khoảng thời gian, thường đo bằng **watt-giờ (Wh)** hoặc **kilowatt-giờ (kWh)**.

\[
1\,\text{kW}=1\,000\,\text{W},\qquad
1\,\text{kWh}=1\,000\,\text{Wh}.
\]

Nếu công suất gần như không đổi:

\[
E_{\text{kWh}}=\frac{P_{\text{W}}\times t_{\text{giờ}}}{1\,000}.
\]

Nếu công suất thay đổi theo thời gian, phải cộng các phần điện năng theo từng khoảng đo hoặc tích phân \(E=\int P(t)\,dt\).

**Ví dụ:** thiết bị dùng trung bình **200 W**, chạy **24 giờ/ngày trong 30 ngày**:

\[
t=24\times30=720\ \text{giờ},\quad
E=\frac{200\times720}{1\,000}=144\ \text{kWh}.
\]

Nếu giá điện **giả định** là **2.000 đồng/kWh**, chi phí điện của thiết bị tương ứng:

\[
C=144\times2\,000=288\,000\ \text{đồng}.
\]

Giá thực tế tùy hợp đồng, biểu giá, thời điểm và địa điểm. Đây là **phép tính minh họa**, không phải báo giá cho một máy chủ cụ thể.

### PUE: điện của cả trung tâm dữ liệu

Trung tâm dữ liệu còn dùng điện cho làm mát và hạ tầng phân phối. Chỉ số **PUE (Power Usage Effectiveness)** được định nghĩa theo cùng phạm vi và thời kỳ đo:

\[
\mathrm{PUE}=
\frac{\text{Tổng điện năng cơ sở}}
{\text{Điện năng của thiết bị CNTT}}.
\]

Nếu toàn bộ thiết bị CNTT trong phạm vi xét dùng **144 kWh** và PUE **giả định bằng 1,4**, điện năng cơ sở là:

\[
E_{\text{cơ sở}}=144\times1{,}4=201{,}6\ \text{kWh}.
\]

Nếu phân bổ chi phí theo cùng giá điện giả định, kết quả là \(201{,}6\times2\,000=403\,200\) đồng.

**Giới hạn:** PUE là thước đo ở cấp cơ sở hoặc phạm vi đo xác định. Dùng PUE của toàn cơ sở để nhân với điện năng riêng một ứng dụng chỉ là **cách phân bổ gần đúng**, không nhất thiết phản ánh lượng điện tiết kiệm thực sự nếu tắt một tiến trình. Công suất lúc rảnh, thiết bị chia sẻ và hành vi làm mát có thể làm mức tiết kiệm thực tế khác kết quả phân bổ.

### Điện năng không đồng nghĩa với phát thải

Để ước lượng phát thải liên quan tới điện có thể dùng:

\[
M_{\mathrm{CO_2e}}=E_{\text{kWh}}\times
f_{\mathrm{kgCO_2e/kWh}}.
\]

Giả sử hệ số phát thải điện là **0,45 kg CO₂e/kWh**, với điện năng cơ sở \(201{,}6\) kWh:

\[
M=201{,}6\times0{,}45=90{,}72\ \text{kg CO₂e}.
\]

**0,45 chỉ là hệ số giả định**. Phát thải thực tế phụ thuộc nguồn điện, vùng, thời điểm và phương pháp hạch toán. Phép tính này **chưa bao gồm toàn bộ vòng đời**, như sản xuất phần cứng, xây dựng hạ tầng hoặc xử lý rác điện tử. Chi phí tiền, số kWh và số kg CO₂e phải được báo cáo riêng.

## 3. Thuật toán và cấu trúc dữ liệu ảnh hưởng thế nào?

**Độ phức tạp thuật toán** mô tả lượng công việc tăng theo kích thước đầu vào. Nó không trực tiếp cho biết kWh, nhưng giúp phát hiện thao tác thừa.

### Ví dụ: tìm phần tử trùng lặp

Giả sử cần kiểm tra một danh sách mã có phần tử trùng hay không. Cách đầu so sánh từng cặp; cách sau dùng cấu trúc dữ liệu **set** để ghi nhớ các phần tử đã thấy.

~~~python
def co_trung_lap_so_sanh_doi(ds):
    for i in range(len(ds)):
        for j in range(i + 1, len(ds)):
            if ds[i] == ds[j]:
                return True
    return False

def co_trung_lap_dung_set(ds):
    da_thay = set()
    for phan_tu in ds:
        if phan_tu in da_thay:
            return True
        da_thay.add(phan_tu)
    return False

ma_so = ["A12", "B03", "C07", "B03"]
print(co_trung_lap_so_sanh_doi(ma_so))  # True
print(co_trung_lap_dung_set(ma_so))      # True
~~~

| Cách làm | Thời gian khi đầu vào lớn | Bộ nhớ phụ | Đánh đổi |
|---|---|---|---|
| So sánh từng cặp | \(O(n^2)\) trường hợp xấu | \(O(1)\) | Ít RAM phụ, nhưng số phép so sánh có thể tăng nhanh |
| Dùng set | \(O(n)\) **trung bình** với phép băm kỳ vọng hằng số | \(O(n)\) | Tốn thêm RAM, cần phần tử có thể băm; trường hợp xấu có thể chậm hơn |

Với danh sách nhỏ, tạo bảng băm cũng có chi phí; set chưa chắc tiết kiệm điện đáng kể. Với danh sách rất lớn, giảm số phép so sánh có thể tiết kiệm thời gian CPU nhưng tăng nhu cầu bộ nhớ. **Hãy đo trên đầu vào và phần cứng đại diện**: Big-O mô tả xu hướng tăng trưởng, không phải số điện năng thực.

### Những nguồn xử lý dư thừa

- **Truy vấn lặp lại:** màn hình gọi cơ sở dữ liệu nhiều lần thay vì truy vấn theo lô; truy vấn thiếu chỉ mục phải quét nhiều hàng.
- **Tính lại kết quả:** một phép tính giống nhau được thực hiện nhiều lần dù kết quả có thể cache đúng thời hạn.
- **Polling quá thường xuyên:** hỏi máy chủ liên tục dù dữ liệu ít thay đổi; có thể cân nhắc push event hoặc giãn chu kỳ kiểm tra.
- **Tác vụ xử lý không cần thiết:** chạy lại toàn bộ pipeline khi dữ liệu không đổi, hoặc dùng mô hình AI lớn cho một quy tắc đơn giản.
- **Cấu hình quá lớn:** dành GPU, máy chủ hay bộ nhớ vượt nhu cầu thực mà không có lý do dự phòng rõ ràng.

Giảm số phép tính chưa chắc giảm tổng chi phí. Cache có thể giảm CPU và băng thông nhưng tốn RAM, tăng độ phức tạp đồng bộ và nguy cơ trả dữ liệu cũ. Quyết định phải tính đến **toàn hệ thống**, cả thời gian đáp ứng, lỗi và tài nguyên của thiết bị người dùng.

## 4. Lưu trữ: dung lượng phù hợp với vòng đời dữ liệu

Số byte của nội dung gốc chỉ là một phần dung lượng cần thiết. Hệ thống có thể giữ thêm chỉ mục, metadata, bản sao phân tán, phiên bản cũ, snapshot, backup và dung lượng dự phòng.

- **Dung lượng logic:** số byte ứng dụng coi là dữ liệu cần lưu, ví dụ 4 TB ảnh gốc.
- **Dung lượng vật lý:** tổng không gian phần cứng thực tế tiêu thụ, chịu ảnh hưởng của sao chép, mã hóa lưu trữ, nén, khử trùng lặp và cấu trúc hệ thống.
- **Dung lượng tính phí:** cách nhà cung cấp quy định trong hợp đồng; có thể tính theo dữ liệu logic, lượng dùng, dung lượng cấp phát hoặc lớp lưu trữ.

**Ví dụ:** lưu **4 TB dữ liệu logic**, có **3 bản sao đầy đủ**, không nén và chưa tính metadata:

\[
S_{\text{vật lý}}\approx4\times3=12\ \text{TB}.
\]

Nếu giả sử tính phí **400 đồng/GB vật lý/tháng**, quy ước \(1\text{ TB}=1.000\text{ GB}\), thì:

\[
C_{\text{tháng}}=12\,000\times400=4\,800\,000\ \text{đồng}.
\]

**Đây chỉ là đơn giá giả định**. Trong thực tế, dịch vụ có thể tính theo GB-tháng **logic** dù đã bao gồm bản sao, cộng thêm phí truy vấn, phục hồi, xuất dữ liệu hoặc thời gian lưu tối thiểu. Ngoài nhân bản đầy đủ còn có mã xóa (erasure coding), snapshot chỉ lưu thay đổi và các cơ chế khác, nên công thức nhân 3 không áp dụng cho mọi nơi.

### Lập chính sách vòng đời trước khi lưu

1. **Mục đích:** lưu dữ liệu để phục vụ tính năng hay yêu cầu nào?
2. **Thời gian:** cần giữ bao lâu cho hoạt động, kiểm toán hoặc nghĩa vụ pháp lý?
3. **Mức truy cập:** cần truy xuất mỗi phút, mỗi tháng hay gần như không bao giờ?
4. **Bảo vệ:** có thông tin nhạy cảm cần mã hóa, giới hạn truy cập hoặc khử định danh không?
5. **Phục hồi:** chấp nhận mất dữ liệu tối đa bao nhiêu (RPO) và chấp nhận gián đoạn bao lâu (RTO)?
6. **Kết thúc vòng đời:** khi hết mục đích và không còn nghĩa vụ giữ, xóa theo quy trình nào?

| Loại dữ liệu | Hướng xử lý phù hợp để cân nhắc | Điểm cần kiểm soát |
|---|---|---|
| Giao dịch đang hoạt động | Lưu ở hệ thống truy cập thường xuyên | Đúng đắn, độ trễ, sao lưu |
| Ảnh người dùng | Giữ bản gốc khi cần, tạo phiên bản hiển thị | Quyền riêng tư, quyền xóa, quản lý phiên bản |
| Log kỹ thuật | Đặt thời gian giữ theo nhu cầu vận hành và nghĩa vụ | Tránh ghi dữ liệu nhạy cảm không cần thiết |
| Báo cáo ít truy cập | Chuyển lớp lưu trữ truy cập thưa khi phù hợp | Phí và thời gian lấy lại dữ liệu |
| Bản sao lưu | Lập lịch theo RPO/RTO, thử phục hồi định kỳ | Cách ly lỗi, phiên bản, bảo vệ khỏi xóa nhầm |

**Nhân bản (replication) và sao lưu (backup) có mục đích khác nhau.** Bản sao đồng bộ hỗ trợ tính sẵn sàng khi một nút hỏng, nhưng cũng có thể đồng bộ cả lỗi xóa nhầm. Backup cần phiên bản, khả năng cách ly và thử khôi phục để đối phó những sự cố như vậy. Không nên xóa bớt bản sao lưu chỉ vì muốn giảm dung lượng khi chưa đánh giá rủi ro mất dữ liệu.

### Những lựa chọn giảm lưu trữ và đánh đổi

- **Nén:** giảm byte lưu và truyền nhưng dùng thêm CPU, thời gian giải nén; mức giảm tùy loại dữ liệu.
- **Khử trùng lặp:** tránh lưu nội dung giống nhau nhiều lần, nhưng cần xem bảo mật, quyền truy cập và quản lý tham chiếu.
- **Phân tầng (tiering):** chuyển dữ liệu ít dùng sang lớp phù hợp, chấp nhận khác biệt về phí, tốc độ phục hồi và tính sẵn sàng.
- **Xóa theo chính sách:** giải phóng thông tin không còn mục đích hợp lệ, phải tôn trọng thời hạn bắt buộc và khả năng phục hồi.

Lưu dữ liệu vừa đủ theo mục đích có thể vừa giảm tài nguyên, vừa giảm phạm vi thông tin nhạy cảm bị ảnh hưởng khi xảy ra sự cố.

## 5. Mạng: dữ liệu truyền đi cũng có giá

Một ứng dụng có thể xử lý nhẹ nhưng truyền quá nhiều dữ liệu. Điều này ảnh hưởng băng thông, thời gian tải, pin thiết bị của người dùng và đôi khi có phí dữ liệu hoặc phí truyền dữ liệu ra ngoài từ dịch vụ đám mây.

### Ví dụ tối ưu ảnh sản phẩm

Giả sử ảnh gốc nặng **8 MB**, phiên bản phù hợp màn hình nặng **0,3 MB**, ảnh được tải **10.000 lần/ngày**. Dùng quy ước minh họa \(1\text{ GB}=1.000\text{ MB}\):

| Phương án | Dữ liệu mỗi lượt | Tổng mỗi ngày |
|---|---:|---:|
| Gửi ảnh gốc cho mọi lượt xem | 8 MB | \(8\times10\,000=80\,000\) MB = **80 GB** |
| Gửi ảnh đúng kích thước hiển thị | 0,3 MB | \(0{,}3\times10\,000=3\,000\) MB = **3 GB** |
| **Chênh lệch** | **7,7 MB** | **77 GB/ngày**, giảm **96,25% số byte** |

Lượng byte truyền giảm mạnh trong giả định này; trang cũng có thể tải nhanh hơn trên kết nối chậm. Tuy nhiên, **không thể suy ra điện năng toàn mạng giảm đúng 96,25%**: một phần công suất thiết bị mạng tồn tại cả khi ít lưu lượng, còn nén và lưu phiên bản ảnh tạo chi phí CPU/lưu trữ.

Những biện pháp có thể cân nhắc là hình ảnh theo kích thước màn hình, định dạng phù hợp, phân trang, lazy loading, chỉ trả trường dữ liệu cần thiết, nén phản hồi API và cache đúng thời hạn. Phải thử chất lượng hình ảnh hoặc âm thanh để không ảnh hưởng trải nghiệm, đặc biệt khi người dùng cần khả năng tiếp cận.

### Vị trí xử lý và truyền dữ liệu giữa hệ thống

- **Đưa phép tính gần nơi lưu dữ liệu:** có thể giảm việc tải bảng lớn qua mạng; cần xem chi phí xử lý tại kho dữ liệu và giới hạn quyền truy cập.
- **CDN hoặc cache tại biên:** có thể giảm truy cập máy chủ gốc, nhưng tạo bản sao cần đồng bộ và vô hiệu hóa đúng lúc.
- **Đồng bộ theo phần thay đổi:** có thể tiết kiệm truyền tải so với sao chép toàn bộ tệp khi chỉ ít byte đổi.
- **Xử lý tại thiết bị:** có thể tránh gửi dữ liệu nhạy cảm và giảm lưu lượng lên máy chủ, nhưng tăng yêu cầu RAM, CPU và pin trên điện thoại hoặc máy tính.

Vị trí triển khai cũng phải tính đến độ trễ, độ tin cậy mạng, khả năng phục vụ người dùng và yêu cầu về nơi lưu trữ dữ liệu. Không có một địa điểm chạy dịch vụ luôn tốt nhất cho mọi trường hợp.

## 6. Hệ điều hành và hạ tầng: cấp phát vừa đủ, chạy khi cần

Hệ điều hành quản lý CPU, bộ nhớ và thiết bị cho các tiến trình; hạ tầng máy chủ hoặc đám mây có thể đặt hạn mức, tự mở rộng và thu hẹp tài nguyên. Những cơ chế này chỉ hữu ích khi được cấu hình theo nhu cầu thật.

| Lựa chọn | Lợi ích tiềm năng | Đánh đổi phải đánh giá |
|---|---|---|
| **Giới hạn CPU/RAM** | Tránh một tiến trình chiếm hết tài nguyên chung | Giới hạn thấp có thể gây trễ, thiếu bộ nhớ, lỗi |
| **Tự động co giãn (autoscaling)** | Giảm số máy hoạt động khi tải thấp | Thời gian khởi động, dao động, dự phòng |
| **Dừng môi trường thử nghiệm ngoài giờ** | Tránh máy không cần thiết chạy lâu | Ảnh hưởng lịch làm việc và tiến trình dài |
| **Xử lý theo lô (batch)** | Gom việc, tận dụng thời gian và phần cứng | Độ trễ cao hơn, cần quản lý hàng đợi và lỗi |
| **Cache hoặc tiền tính toán** | Giảm truy vấn và phép tính lặp | Dùng RAM/đĩa, nguy cơ dữ liệu cũ |
| **Mô hình AI gọn hơn** | Có thể giảm RAM, điện và độ trễ suy luận | Phải đánh giá lại chất lượng và công bằng giữa nhóm người dùng |
| **Nâng cấp phần cứng** | Có thể cải thiện hiệu suất trên mỗi đơn vị công việc | Tiền mua sắm, tác động sản xuất và thải bỏ thiết bị |

Khi đặt nhiều công việc lên cùng máy, ta có thể tận dụng tài nguyên tốt hơn so với nhiều máy thường xuyên rảnh. Nhưng chia sẻ quá mức có thể làm các tiến trình tranh chấp RAM/CPU, tăng độ trễ hoặc giảm khả năng chịu lỗi. **Hiệu suất tài nguyên chỉ có ý nghĩa nếu dịch vụ vẫn đáp ứng mục tiêu vận hành.**

Máy chủ có thể dùng điện đáng kể khi CPU rảnh. Vì vậy, tỷ lệ “CPU 10%” hoặc “RAM dùng 40%” **không tự cho biết kWh**. Khi có thể, hãy dùng công tơ, bộ đếm năng lượng thiết bị hoặc số liệu từ hạ tầng; nếu chỉ ước lượng theo thời gian và công suất thì phải ghi rõ giả định.

## 7. Trách nhiệm nghề nghiệp: hiệu quả không được đánh đổi tùy tiện

“Dùng ít tài nguyên nhất” không phải mục tiêu tuyệt đối. Người phát triển phải cân bằng với những trách nhiệm khác:

1. **Bảo mật:** không bỏ mã hóa, xác thực, kiểm soát truy cập hay cập nhật phần mềm để tiết kiệm CPU.
2. **Độ tin cậy:** không xóa bản sao lưu hoặc dự phòng thiết yếu khi chưa đánh giá và chấp nhận rủi ro mất dữ liệu, ngừng dịch vụ.
3. **Quyền riêng tư:** không giữ log chứa dữ liệu cá nhân vô hạn chỉ vì dung lượng rẻ; cũng không xóa dữ liệu trước thời hạn có nghĩa vụ phải giữ.
4. **Khả năng tiếp cận:** ứng dụng tối ưu cho máy yếu vẫn cần hoạt động với những hỗ trợ người dùng cần; chất lượng nội dung không nên suy giảm vượt giới hạn chấp nhận.
5. **Minh bạch:** phân biệt số liệu đã đo với số liệu ước lượng, ghi phạm vi và hệ số sử dụng; không tuyên bố giảm phát thải theo cùng tỷ lệ với giảm chi phí đám mây khi thiếu bằng chứng.
6. **Công bằng về gánh nặng:** việc giảm chi phí máy chủ có thể chuyển điện năng, dữ liệu di động và công sức xử lý sang phía người dùng.

**Ví dụ:** chuyển toàn bộ xử lý ảnh từ máy chủ xuống điện thoại có thể giảm tải trung tâm dữ liệu và hạn chế truyền ảnh riêng tư, nhưng với thiết bị yếu sẽ gây nóng, hao pin hoặc thời gian phản hồi dài. Quyết định phù hợp phải đánh giá **toàn hệ thống và nhóm người dùng chịu ảnh hưởng**.

### Cách trình bày đánh đổi minh bạch

| Tiêu chí | Phương án A: luôn chạy ba máy | Phương án B: co giãn một đến ba máy |
|---|---|---|
| Khi tải thấp | Ba máy tiếp tục hoạt động | Có thể giảm còn một máy |
| Khi tải cao | Đã có sẵn ba máy | Cần thời gian mở rộng |
| Điện năng | Phải đo công suất và thời gian | Phải đo cả khởi động và tải chuyển tiếp |
| Độ trễ | Có dung lượng dự phòng | Phải thử tăng tải đột ngột |
| Độ sẵn sàng | Phụ thuộc kiến trúc phân tán lỗi | Phải giữ số bản sao tối thiểu và cơ chế phục hồi |
| Kết luận | Dựa trên SLA, tải, điện và giá | Dựa trên SLA, tải, điện và giá |

Không thể kết luận B tiết kiệm điện hơn chỉ từ bảng trên. Bảng mới chỉ chỉ ra **giả thuyết có thể kiểm tra**; cần đo trên cấu hình và lưu lượng thực.

## 8. Quy trình đo lường và cải thiện tài nguyên

Một chu trình thực hành có thể gồm bảy bước.

### Bước 1: Xác định mục tiêu dịch vụ

Viết rõ chức năng và chất lượng bắt buộc, ví dụ “95% yêu cầu trả lời trong 300 ms”, tỷ lệ lỗi dưới mức đã thống nhất, dữ liệu lưu đúng chính sách và đủ khả năng khôi phục khi xảy ra sự cố.

### Bước 2: Chọn đơn vị công việc và phạm vi đo

Đơn vị có thể là **một lượt xem trang**, **1.000 yêu cầu API**, **một ảnh đã xử lý**, **một báo cáo hoàn thành** hoặc **một ngày vận hành**. Xác định phạm vi gồm máy chủ, thiết bị người dùng, mạng, lưu trữ, backup và làm mát đến đâu. Chỉ so sánh kết quả có **đơn vị và phạm vi tương ứng**.

### Bước 3: Đo đường cơ sở (baseline)

Ghi lại:

- Số yêu cầu, kiểu tải, độ trễ trung vị và p95/p99, tỷ lệ lỗi.
- CPU/GPU time, RAM cực đại, số thao tác đọc/ghi và GB truyền tải.
- Dung lượng logic, vật lý, các bản sao và tốc độ tăng dữ liệu.
- Điện năng đo được nếu có; nếu chỉ ước lượng thì lưu thông tin công suất, thời gian, PUE và cách phân bổ.
- Chi phí hóa đơn theo từng nhóm tài nguyên và cơ chế tính phí.

**Giá trị cực đại quan trọng:** tối ưu theo trung bình mà bỏ qua đỉnh tải có thể gây hết RAM hoặc dừng dịch vụ vào thời điểm người dùng cần nhất.

### Bước 4: Tìm nguyên nhân tiêu thụ chính

Sử dụng profiling, phân tích truy vấn, biểu đồ tải và log phù hợp với yêu cầu bảo mật để tìm truy vấn N+1, tệp ảnh quá lớn, cache không hiệu quả, log giữ quá lâu hoặc máy ảo hoạt động không cần thiết.

### Bước 5: Thay đổi có kiểm soát

Chọn biện pháp có thể giải thích và đo lại: thêm chỉ mục phù hợp, thay thuật toán, giảm kích thước phản hồi, gom yêu cầu, đặt thời gian lưu hoặc điều chỉnh autoscaling. Kiểm tra tác động đến độ tin cậy, bảo mật, quyền riêng tư và tính dễ tiếp cận.

### Bước 6: Đo lại trên tải đại diện

So sánh với baseline khi đầu vào, lưu lượng, điều kiện và chất lượng đầu ra tương đương. Một thay đổi giảm CPU 30% nhưng làm tăng tỷ lệ lỗi hoặc chậm trên điện thoại yếu chưa thể được công bố là thành công toàn diện.

### Bước 7: Theo dõi sau triển khai

Khi tải tăng, hành vi thay đổi hoặc dữ liệu phình ra, kết quả tối ưu ban đầu có thể không còn. Duy trì theo dõi chi phí, mức sử dụng, dung lượng, lỗi, độ trễ và chính sách lưu giữ. Khi thiếu phép đo điện đáng tin cậy, **báo đúng các chỉ số đã đo** như CPU time, GB lưu/truyền hoặc tiền, không tùy tiện quy đổi thành kWh hay CO₂e.

~~~mermaid
flowchart TD
    A["Mục tiêu chức năng và giới hạn bắt buộc"] --> B["Chọn đơn vị, phạm vi và metric"]
    B --> C["Đo baseline trên tải đại diện"]
    C --> D["Phân tích nguyên nhân tiêu thụ"]
    D --> E["Đề xuất thay đổi và đánh giá đánh đổi"]
    E --> F["Đo lại tài nguyên, hiệu năng và lỗi"]
    F --> G{"Đạt yêu cầu chất lượng?"}
    G -->|Không| D
    G -->|Có| H["Triển khai và giám sát"]
    H --> C
~~~

## 9. Ví dụ Python: ước lượng có giả định rõ ràng

Chương trình sau sử dụng **công suất trung bình được giả định**, thời gian, PUE và hệ số phát thải để tính các giá trị ước lượng. Nó không tự đo điện từ CPU hoặc mạng.

~~~python
def uoc_tinh_dien_nang(
    cong_suat_w,
    so_gio,
    pue,
    gia_dong_moi_kwh,
    he_so_phat_thai_kg_moi_kwh,
):
    if cong_suat_w < 0 or so_gio < 0:
        raise ValueError("Công suất và thời gian phải không âm")
    if pue < 1:
        raise ValueError("PUE hợp lệ không nhỏ hơn 1")
    if gia_dong_moi_kwh < 0 or he_so_phat_thai_kg_moi_kwh < 0:
        raise ValueError("Giá điện và hệ số phát thải không được âm")

    dien_nang_it = cong_suat_w * so_gio / 1000
    dien_nang_co_so = dien_nang_it * pue
    tien_dien = dien_nang_co_so * gia_dong_moi_kwh
    co2e = dien_nang_co_so * he_so_phat_thai_kg_moi_kwh
    return dien_nang_it, dien_nang_co_so, tien_dien, co2e


dien_it, dien_co_so, chi_phi, co2e = uoc_tinh_dien_nang(
    cong_suat_w=200,
    so_gio=24 * 30,
    pue=1.4,
    gia_dong_moi_kwh=2000,
    he_so_phat_thai_kg_moi_kwh=0.45,
)

print(f"Điện thiết bị CNTT: {dien_it:.1f} kWh")
print(f"Điện cơ sở phân bổ: {dien_co_so:.1f} kWh")
print(f"Chi phí điện ước tính: {chi_phi:,.0f} đồng")
print(f"Phát thải theo hệ số giả định: {co2e:.2f} kg CO2e")
~~~

Kết quả với đúng các giả định trong mã:

~~~text
Điện thiết bị CNTT: 144.0 kWh
Điện cơ sở phân bổ: 201.6 kWh
Chi phí điện ước tính: 403,200 đồng
Phát thải theo hệ số giả định: 90.72 kg CO2e
~~~

Nếu công suất thực không ổn định, phải cộng điện năng theo từng khoảng đo. Thay giá điện, PUE, hệ số phát thải hoặc phạm vi tính toán sẽ thay kết quả. Không nên công bố kết quả ước lượng như số liệu đo trực tiếp.

## 10. Tình huống ra quyết định trong sản phẩm thực tế

### Tình huống A: log kỹ thuật ngày càng phình to

Một dịch vụ tạo **2 GB log/ngày**. Nếu giữ chi tiết cả **365 ngày**, không nén và chưa tính bản sao, dung lượng là:

\[
S_{365}=2\times365=730\ \text{GB}.
\]

Nếu chỉ giữ bản ghi chi tiết **30 ngày**, ở trạng thái ổn định dung lượng tương ứng khoảng:

\[
S_{30}=2\times30=60\ \text{GB}.
\]

Chênh lệch là **670 GB**, trước khi tính metadata, sao lưu và chỉ mục. Nhưng không thể quyết định xóa 335 ngày còn lại chỉ từ phép nhân: cần hỏi yêu cầu kiểm toán, điều tra sự cố, nghĩa vụ lưu giữ, thông tin nhạy cảm và thời hạn dữ liệu có giá trị. Có thể giữ **báo cáo tổng hợp ít chi tiết**, đã xử lý thông tin nhạy cảm, lâu hơn trong khi xóa log chi tiết theo chính sách đã được phê duyệt.

### Tình huống B: truy vấn bảng dữ liệu lớn

Hệ thống A đọc toàn bộ bảng dữ liệu về máy chủ ứng dụng rồi lọc bằng mã chương trình. Hệ thống B đưa điều kiện lọc vào truy vấn cơ sở dữ liệu và dùng chỉ mục phù hợp. B **có thể** giảm byte qua mạng, bộ nhớ ứng dụng và thời gian đáp ứng.

Nhưng chỉ mục chiếm dung lượng, tăng công việc ghi khi cập nhật và có thể không mang lại lợi ích cho truy vấn ít chọn lọc. Cần đo **số bản ghi quét, kế hoạch truy vấn, thời gian, RAM, byte truyền và chi phí cập nhật** trước khi quyết định. “Thêm chỉ mục” không phải câu trả lời đúng trong mọi trường hợp.

### Tình huống C: chạy mô hình AI ở máy chủ hay trên điện thoại

| Yếu tố | Xử lý trên máy chủ | Xử lý trên thiết bị |
|---|---|---|
| Dữ liệu truyền qua mạng | Có thể cần gửi đầu vào lên dịch vụ | Có thể giữ dữ liệu tại thiết bị |
| Nguồn lực tính toán | Dùng hạ tầng máy chủ và có thể cần GPU | Dùng CPU/GPU/NPU, RAM và pin thiết bị |
| Cập nhật mô hình | Thường triển khai tập trung | Cần quản lý cập nhật trên nhiều loại thiết bị |
| Độ trễ | Phụ thuộc mạng và tải máy chủ | Phụ thuộc thiết bị, kích thước mô hình |
| Quyền riêng tư | Phải bảo vệ dữ liệu khi truyền và lưu | Có thể giảm việc truyền nhưng vẫn phải bảo vệ dữ liệu trên thiết bị |

Quyết định cần đánh giá chất lượng mô hình, khả năng chạy trên thiết bị cấu hình thấp, pin, giới hạn kết nối, quyền riêng tư và tổng chi phí. Không có cơ sở để tuyên bố một cách triển khai luôn ít tốn năng lượng hơn khi thiếu số đo.

### Tình huống D: ảnh nén làm giảm chất lượng

Một ứng dụng giao thông tối ưu ảnh chụp biển báo để truyền tải nhanh hơn. Việc nén mạnh có thể giảm lưu lượng mạng nhưng làm mất những chi tiết mà người dùng hoặc hệ thống nhận dạng cần. Khi lợi ích giảm byte gây rủi ro về an toàn, giải pháp có thể là:

- Chỉ dùng ảnh nén thấp cho **xem trước**, giữ bản đủ chất lượng khi nhận dạng hoặc khi cần đối chiếu.
- Đánh giá chất lượng **trên nhiệm vụ thực tế**, không chỉ đo kích thước file.
- Cấp quyền truy xuất bản gốc có kiểm soát cho trường hợp cần độ chính xác cao.

Điều này minh họa nguyên tắc: **cải thiện một metric tài nguyên không được tự động đánh đổi các yêu cầu về chất lượng và an toàn**.

## 11. Bài tập tự kiểm tra

**Bài 1 — Điện năng:** máy tính tiêu thụ công suất trung bình **120 W** trong **5 giờ**. Tính điện năng và tiền điện nếu giá giả định là **2.000 đồng/kWh**.

<details>
<summary>Gợi ý lời giải</summary>

\(E=120\times5/1.000=0{,}6\) kWh. Tiền điện \(=0{,}6\times2.000=1.200\) đồng. Đơn vị W không thể dùng thay cho kWh.

</details>

**Bài 2 — Dung lượng:** kho lưu **3 TB dữ liệu logic**, có **2 bản sao đầy đủ**, chưa tính nén và metadata. Dung lượng vật lý gần đúng là bao nhiêu?

<details>
<summary>Gợi ý lời giải</summary>

\(3\times2=6\) TB. Đây là mô hình hai bản sao đầy đủ; cơ chế lưu bằng mã xóa, snapshot theo phần thay đổi hoặc nén sẽ cần cách tính khác.

</details>

**Bài 3 — Thuật toán:** một thuật toán mới giảm độ phức tạp thời gian từ \(O(n^2)\) xuống \(O(n)\) trung bình nhưng RAM tăng gấp ba. Có thể kết luận nó ít tốn điện hơn không?

<details>
<summary>Gợi ý lời giải</summary>

Chưa. Độ phức tạp không xác định công suất và điện năng. Cần đo trên đầu vào đại diện, kiểm tra mức RAM cực đại, thời gian xử lý, phần cứng, điện năng nếu có công cụ và chất lượng kết quả.

</details>

**Bài 4 — Sao lưu:** một nhóm muốn xóa toàn bộ backup để giảm chi phí lưu trữ. Trước khi quyết định cần hỏi gì?

<details>
<summary>Gợi ý lời giải</summary>

Phải xét yêu cầu khôi phục (RPO/RTO), khả năng xóa nhầm hoặc tấn công, nghĩa vụ giữ dữ liệu, độ tin cậy, việc thử phục hồi và tác động tới người dùng. Có thể tối ưu chính sách phiên bản, lớp lưu và thời hạn giữ; không nên xóa toàn bộ cơ chế bảo vệ chỉ để tiết kiệm.

</details>

**Bài 5 — Mạng:** giảm số byte truyền đi 50% có đồng nghĩa giảm điện năng của dịch vụ 50% không?

<details>
<summary>Gợi ý lời giải</summary>

Không. Thiết bị mạng và máy chủ có công suất khi rảnh; nén có thể tăng CPU, cache có thể tăng lưu trữ. Cần đo đầy đủ các thành phần trong phạm vi phân tích.

</details>

**Bài 6 — PUE:** một máy chủ dùng trung bình **150 W**, chạy **12 giờ/ngày trong 20 ngày**. Tính điện năng của máy và phần điện năng cơ sở phân bổ nếu PUE giả định bằng **1,3**.

<details>
<summary>Gợi ý lời giải</summary>

\(E_{\text{máy}}=150\times12\times20/1.000=36\) kWh. Phần điện năng cơ sở phân bổ gần đúng \(=36\times1{,}3=46{,}8\) kWh. Con số thứ hai không khẳng định đó là điện năng tiết kiệm thực sự nếu tắt máy.

</details>

## 12. Checklist trước khi triển khai một thay đổi tối ưu tài nguyên

- [ ] Đã ghi rõ **chức năng bắt buộc**, nhóm người dùng và các mục tiêu về độ trễ, lỗi, bảo mật, truy cập, phục hồi?
- [ ] Đã chọn **đơn vị công việc**, phạm vi và đơn vị đo chính xác (W, kWh, GB, GB-tháng, đồng)?
- [ ] Đã có baseline và xác định tài nguyên hoặc thao tác nào tạo chi phí lớn?
- [ ] Đã đo CPU, RAM, mạng, lưu trữ và các tác động liên quan đến thiết bị người dùng?
- [ ] Đã xét **bản sao, snapshot, backup, thời hạn lưu, quyền riêng tư** và phí truy xuất/xuất dữ liệu?
- [ ] Đã so sánh phương án trên tải đại diện, gồm tải đỉnh, lỗi và chất lượng đầu ra?
- [ ] Nếu báo điện năng hoặc phát thải, đã ghi rõ **số đo hay ước lượng**, phạm vi, hệ số và giả định?
- [ ] Đã xác định người chịu trách nhiệm theo dõi và điều chỉnh nếu tải, dữ liệu hoặc quy định thay đổi?

**Kết luận:** sử dụng tài nguyên phù hợp là một bài toán kỹ thuật gắn liền với trách nhiệm đối với con người và môi trường. Cách tiếp cận đáng tin cậy là **xác định nhu cầu thực, hiểu thuật toán và hệ thống, đo tài nguyên, so sánh các đánh đổi rồi duy trì những yêu cầu an toàn cần thiết**. Mục tiêu là tránh tính toán, lưu trữ và truyền tải không mang lại giá trị, đồng thời bảo đảm hệ thống vẫn phục vụ đúng, an toàn và bền vững.
