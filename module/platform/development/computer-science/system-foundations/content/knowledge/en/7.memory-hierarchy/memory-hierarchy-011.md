# NUMA: vị trí cấp phát, truy cập bộ nhớ từ xa và gắn luồng với CPU

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, bài học về phân cấp bộ nhớ kết nối cách CPU truy cập dữ liệu với cách hệ điều hành cấp phát trang và lập lịch luồng. Trên máy chủ nhiều socket, hiệu năng còn phụ thuộc vào vị trí vật lý của trang RAM so với CPU đang chạy luồng. NUMA (Non-Uniform Memory Access) mô tả đặc điểm này: thời gian và băng thông truy cập bộ nhớ thay đổi theo vị trí của CPU và bộ nhớ.

Khi chương trình có nhiều luồng, chỉ tăng số luồng hoặc số lõi chưa chắc làm chương trình nhanh hơn. Nếu các luồng thường xuyên đọc dữ liệu nằm ở node bộ nhớ khác, chúng phải đi qua liên kết giữa các node. Hiểu NUMA giúp ta tổ chức dữ liệu, đặt luồng và đo hiệu năng sao cho CPU có thể sử dụng bộ nhớ gần nó.

## 1. NUMA là gì?

Trong hệ thống UMA (Uniform Memory Access), các CPU thường truy cập một vùng bộ nhớ chung với chi phí tương đối đồng đều. Trong hệ thống NUMA, máy được chia thành nhiều **NUMA node**. Mỗi node thường có một hoặc nhiều CPU, bộ điều khiển bộ nhớ và một phần RAM gắn trực tiếp với node đó. Các node vẫn có thể truy cập RAM của nhau thông qua liên kết liên node, nhưng truy cập bộ nhớ thuộc node khác thường có độ trễ cao hơn và băng thông thấp hơn so với truy cập RAM cục bộ.

Sơ đồ khái quát dưới đây minh họa hai node. Cấu trúc thực tế có thể phức tạp hơn: một socket có thể chứa nhiều node, và một node có thể có nhiều nhóm lõi hoặc kênh bộ nhớ.

```mermaid
flowchart LR
  subgraph N0["NUMA node 0"]
    C0["CPU / các lõi 0"] --> MC0["Bộ điều khiển bộ nhớ 0"]
    MC0 --> M0["RAM cục bộ 0"]
  end
  subgraph N1["NUMA node 1"]
    C1["CPU / các lõi 1"] --> MC1["Bộ điều khiển bộ nhớ 1"]
    MC1 --> M1["RAM cục bộ 1"]
  end
  C0 <-->|"Liên kết liên node"| M1
  C1 <-->|"Liên kết liên node"| M0
```

CPU trong node 0 truy cập RAM node 0 theo đường cục bộ. Nếu CPU đó cần dữ liệu ở RAM node 1, yêu cầu phải đi qua liên kết liên node và bộ điều khiển bộ nhớ của node 1. Vì vậy:

- **Bộ nhớ cục bộ (local memory):** trang RAM được đặt trên node chứa CPU đang truy cập.
- **Bộ nhớ từ xa (remote memory):** trang RAM nằm trên node khác với CPU đang truy cập.
- **Khoảng cách NUMA (NUMA distance):** giá trị tương đối mô tả chi phí truy cập giữa các node. Khoảng cách có thể khác nhau giữa các cặp node; không nên giả định mọi node từ xa có cùng chi phí.

RAM từ xa vẫn là RAM chính của máy, không phải swap hay ổ đĩa. Điểm khác biệt là đường đi của yêu cầu bộ nhớ và chi phí truy cập.

## 2. Vì sao vị trí bộ nhớ ảnh hưởng hiệu năng?

Một lần truy cập dữ liệu có thể được phục vụ từ thanh ghi hoặc cache của lõi CPU, từ cache dùng chung, hoặc từ DRAM. Khi cache miss và CPU phải lấy dữ liệu từ DRAM, vị trí của trang vật lý trở nên quan trọng. Truy cập DRAM cục bộ thường có đường đi ngắn hơn. Truy cập DRAM từ xa cần thêm bước truyền qua liên kết giữa các node.

Hệ quả thường gặp:

1. **Độ trễ tăng:** một lần đọc hoặc ghi từ xa có thể mất nhiều thời gian hơn truy cập cục bộ.
2. **Băng thông bị chia sẻ:** các luồng cùng đi qua liên kết liên node có thể tranh chấp băng thông.
3. **Hiệu năng khó mở rộng tuyến tính:** thêm CPU hoặc luồng có thể làm tăng lưu lượng truy cập từ xa, khiến phần tính toán nhanh hơn nhưng phần chờ dữ liệu lâu hơn.
4. **Độ trễ không ổn định:** khi tải tăng, tranh chấp trên liên kết hoặc bộ điều khiển bộ nhớ có thể làm thời gian truy cập biến động.

Không có một hệ số chậm cố định áp dụng cho mọi máy. Chênh lệch phụ thuộc vào kiến trúc CPU, tốc độ liên kết, cấu hình firmware, tải của hệ thống, loại truy cập và mức độ tranh chấp. Vì vậy, cần đo trên chính máy đích thay vì suy ra hiệu năng chỉ từ số lượng node.

## 3. Hệ điều hành đặt trang bộ nhớ ở đâu?

CPU nhìn thấy địa chỉ ảo của tiến trình. Hệ điều hành và phần cứng bộ nhớ ảo ánh xạ các trang ảo sang khung trang vật lý. Trong hệ thống NUMA, khung trang vật lý còn thuộc về một node cụ thể. Chính sách NUMA quyết định node nào được ưu tiên khi cấp phát trang.

### Chính sách first-touch

Trên Linux, cách cấp phát mặc định thường được mô tả bằng nguyên tắc **first-touch** đối với bộ nhớ ẩn danh: trang vật lý thường được cấp trên node của CPU đang xử lý lần chạm đầu tiên làm phát sinh lỗi trang, nếu chính sách và tài nguyên cho phép. Vì thế, thời điểm và CPU khởi tạo dữ liệu có thể quyết định vị trí của trang trong suốt thời gian sử dụng.

Ví dụ, luồng chính chạy trên node 0 cấp phát một mảng lớn rồi ghi giá trị 0 vào toàn bộ mảng. Việc ghi đầu tiên làm các trang được cấp trên node 0. Sau đó, các luồng trên node 1 xử lý một nửa mảng đó có thể phải đọc và ghi RAM từ xa, dù mỗi luồng chỉ làm việc trên phần dữ liệu riêng.

First-touch là nguyên tắc thực hành hữu ích, nhưng không phải lời bảo đảm tuyệt đối. Kết quả còn phụ thuộc vào loại vùng nhớ, chính sách đã đặt, giới hạn node được phép dùng, áp lực bộ nhớ, trang lớn và cơ chế cân bằng NUMA tự động của hệ điều hành.

### Các chính sách đặt bộ nhớ phổ biến

| Chính sách | Cách hoạt động | Khi nào hữu ích |
|---|---|---|
| Mặc định / local | Ưu tiên cấp phát trên node gần CPU đang thực hiện cấp phát, theo chính sách mặc định của hệ thống | Hành vi thông thường khi luồng và dữ liệu có quan hệ gần nhau |
| Bind | Giới hạn cấp phát vào một hoặc một nhóm node được chỉ định | Khi cần kiểm soát chặt vị trí dữ liệu hoặc chạy thí nghiệm có thể lặp lại |
| Preferred | Ưu tiên một node; có thể dùng node khác khi node ưu tiên không đáp ứng được | Khi muốn giữ locality nhưng vẫn cần khả năng dự phòng |
| Interleave | Phân phối các trang lần lượt qua nhiều node trong tập được chọn | Khi nhiều luồng cùng đọc ghi một vùng dữ liệu lớn và cần tận dụng băng thông tổng hợp |

Bind và preferred có hành vi khác nhau khi node ưu tiên hết tài nguyên. Bind có thể khiến cấp phát thất bại nếu không có trang phù hợp trong các node bị ràng buộc; preferred cho phép hệ thống tìm nơi khác khi cần. Interleave phân phối trang qua các node, nhưng không tự động bảo đảm mỗi luồng sẽ truy cập dữ liệu cục bộ. Chính sách phải phù hợp với cách chương trình phân chia dữ liệu.

Trên Linux, các chính sách có thể được đặt ở cấp tiến trình hoặc vùng nhớ thông qua công cụ như `numactl`, hoặc API như `set_mempolicy()` và `mbind()`. Chi tiết lựa chọn phụ thuộc vào hệ điều hành và quyền mà tiến trình được cấp.

## 4. Gắn luồng với CPU và đặt dữ liệu cùng node

**CPU affinity** là ràng buộc xác định CPU hoặc tập CPU mà một luồng được phép chạy. Gắn luồng vào một tập lõi có thể giảm việc luồng di chuyển giữa các node và giúp giữ tính cục bộ của cache. Tuy nhiên, CPU affinity không tự đặt các trang RAM lên node tương ứng. Muốn giữ locality, cần phối hợp cả vị trí chạy luồng và vị trí cấp phát dữ liệu.

Một cách tổ chức thường hiệu quả là:

1. Xác định các CPU thuộc từng NUMA node.
2. Chia dữ liệu thành các vùng, mỗi vùng do nhóm luồng trên một node phụ trách.
3. Gắn nhóm luồng vào CPU thuộc node tương ứng.
4. Để các luồng đó khởi tạo hoặc chạm lần đầu vào các trang dữ liệu mà chúng sẽ xử lý.
5. Giữ quyền sở hữu dữ liệu ổn định trong các giai đoạn xử lý tiếp theo, hạn chế để luồng của node khác truy cập chéo thường xuyên.

Ví dụ với hai node: nhóm luồng ở node 0 xử lý nửa đầu mảng và nhóm luồng ở node 1 xử lý nửa sau. Nếu mỗi nhóm tự khởi tạo phần dữ liệu của mình sau khi được gắn vào CPU đúng node, first-touch có cơ hội đặt trang ở gần nhóm sử dụng. Cách làm này thường tốt hơn việc để một luồng duy nhất khởi tạo toàn bộ mảng trước khi phân việc cho các nhóm.

Có thể dùng các API như `pthread_setaffinity_np()` hoặc `sched_setaffinity()` để đặt affinity cho luồng trên Linux. Công cụ `taskset` hỗ trợ giới hạn CPU cho tiến trình hoặc lệnh. Khi dùng affinity, hãy kiểm tra danh sách CPU thực tế của từng node; không nên giả định số CPU liên tiếp luôn thuộc cùng một socket hoặc node.

### Ví dụ chạy thử với numactl

Trước tiên, xem topology và các node mà hệ thống công bố:

```bash
lscpu -e=CPU,NODE,SOCKET
numactl --hardware
```

Giả sử máy có node 0 và node 1. Các lệnh sau minh họa những cách chạy khác nhau:

```bash
# Giới hạn CPU và bộ nhớ vào node 0
numactl --cpunodebind=0 --membind=0 ./app

# Phân phối trang bộ nhớ qua các node được phép
numactl --interleave=all ./app

# Thí nghiệm có chủ đích: chạy CPU ở node 0, ưu tiên bộ nhớ node 1
numactl --cpunodebind=0 --membind=1 ./app
```

Lệnh cuối tạo tình huống truy cập từ xa để so sánh, nếu topology và quyền cấp phát của máy cho phép. Nó không phải cấu hình mặc định nên dùng cho ứng dụng thực tế. Các số node trong ví dụ chỉ mang tính minh họa; hãy thay bằng node ID mà `numactl --hardware` báo trên máy đang chạy.

## 5. Quan sát và chẩn đoán NUMA

Khi một ứng dụng mở rộng kém trên máy nhiều socket, hãy kiểm tra cả CPU affinity lẫn phân bố trang bộ nhớ. Một số công cụ hữu ích trên Linux:

| Công cụ / thông tin | Mục đích |
|---|---|
| `lscpu -e=CPU,NODE,SOCKET` | Xem CPU thuộc node và socket nào |
| `numactl --hardware` | Xem danh sách node, dung lượng bộ nhớ và khoảng cách NUMA |
| `numastat` | Xem thống kê cấp phát và truy cập NUMA của hệ thống |
| `numastat -p <PID>` | Xem phân bố bộ nhớ NUMA của một tiến trình |
| `/proc/<PID>/numa_maps` | Kiểm tra ánh xạ vùng nhớ và phân bố trang theo node của tiến trình |
| `taskset -pc <PID>` | Xem affinity CPU hiện tại của tiến trình |

Một quy trình chẩn đoán có thể bắt đầu bằng việc xác nhận topology, sau đó kiểm tra luồng có chạy trên node dự kiến hay không, rồi xem trang bộ nhớ tập trung ở node nào. Nếu CPU của một nhóm luồng nằm trên node 1 nhưng phần lớn trang dữ liệu lại nằm ở node 0, đó là dấu hiệu cần xem lại cách khởi tạo, chính sách cấp phát hoặc quá trình di chuyển luồng.

Khi đo hiệu năng, nên so sánh các cấu hình trên cùng máy với cùng dữ liệu đầu vào, số luồng, thời gian chạy và mức tải nền tương đương. Chạy lặp lại, bỏ qua lần khởi động nếu nó làm sai lệch kết quả, và quan sát cả thông lượng lẫn độ trễ. Một phép đo đơn lẻ không đủ để kết luận rằng truy cập từ xa là nguyên nhân duy nhất.

## 6. Những lỗi thiết kế thường gặp

- **Khởi tạo toàn bộ dữ liệu trên một node:** luồng chính chạm vào mọi trang trước khi công việc được chia cho các node khác, khiến phần lớn dữ liệu nằm gần luồng chính.
- **Chỉ gắn CPU mà quên bộ nhớ:** affinity giữ luồng ở đúng node nhưng trang dữ liệu vẫn nằm ở node khác.
- **Chỉ bind bộ nhớ mà không kiểm soát luồng:** trang được đặt đúng node nhưng luồng liên tục chạy ở node khác.
- **Chia luồng và dữ liệu không khớp:** nhiều nhóm luồng cùng truy cập chéo vào dữ liệu của nhau, làm tăng lưu lượng liên node.
- **Giả định node ID tương ứng với socket:** một socket có thể được chia thành nhiều NUMA node; luôn kiểm tra topology thực tế.
- **Bỏ qua giới hạn môi trường:** máy ảo, container, cpuset hoặc cấu hình của bộ điều phối có thể chỉ cho tiến trình thấy một phần topology hay một tập node được phép dùng.
- **Áp dụng bind quá chặt:** một node thiếu RAM có thể khiến cấp phát thất bại hoặc làm ứng dụng không khởi chạy được.
- **Bỏ qua cơ chế tự cân bằng:** Linux có thể theo dõi truy cập và di chuyển trang hoặc luồng để cải thiện locality; kết quả đo có thể thay đổi theo cấu hình và thời gian chạy.

NUMA cũng không phải lúc nào là nút thắt. Với tác vụ nhỏ, ứng dụng bị giới hạn bởi tính toán, I/O hoặc mạng, lợi ích từ việc điều chỉnh locality có thể không đáng kể. Hãy đo trước, xác định vùng dữ liệu nóng và tối ưu phần có ảnh hưởng rõ ràng.

## 7. Bài toán minh họa

Một máy chủ có hai NUMA node. Chương trình xử lý mảng lớn bằng 16 luồng, chia đều 8 luồng cho mỗi node. Ban đầu, luồng chính trên node 0 cấp phát và khởi tạo toàn bộ mảng. Sau đó, 8 luồng node 0 xử lý nửa đầu và 8 luồng node 1 xử lý nửa sau.

**Vấn đề:** phần lớn trang có thể đã được first-touch trên node 0. Các luồng node 1 khi xử lý nửa sau phải truy cập nhiều trang từ xa.

**Điều chỉnh:** chia mảng thành hai vùng theo node. Gắn nhóm luồng thứ nhất vào CPU node 0 và nhóm thứ hai vào CPU node 1. Mỗi nhóm tự khởi tạo vùng dữ liệu mà nó sẽ xử lý sau khi được gắn affinity. Tiếp tục giữ phân vùng công việc ổn định để hạn chế truy cập chéo.

**Cách kiểm chứng:** dùng `numastat -p <PID>` hoặc `/proc/<PID>/numa_maps` để xem phân bố trang trước và sau điều chỉnh; đo lại thời gian chạy và thông lượng trong cùng điều kiện. Nếu trang đã được đặt đúng node nhưng hiệu năng không cải thiện, cần kiểm tra các nguyên nhân khác như băng thông DRAM, tranh chấp cache, đồng bộ giữa luồng hoặc giới hạn tính toán.

## 8. Ghi nhớ

NUMA đưa vị trí vật lý của RAM vào bài toán thiết kế chương trình đa luồng. Để tận dụng locality, cần phối hợp ba quyết định: **luồng chạy trên CPU nào, trang bộ nhớ được cấp ở node nào, và dữ liệu được chia cho các luồng ra sao**. First-touch giải thích vì sao bước khởi tạo có thể quyết định vị trí dữ liệu; CPU affinity giúp kiểm soát nơi luồng chạy; các chính sách bind, preferred và interleave giúp điều khiển hoặc định hướng nơi cấp phát.

Khi phân tích một ứng dụng NUMA, hãy kiểm tra topology, phân bố trang và affinity trước khi thay đổi cấu hình. Sau đó đo lại bằng tải thực tế để xác nhận việc tăng tính cục bộ có cải thiện độ trễ hoặc thông lượng hay không.

## Câu hỏi tự kiểm tra

1. Vì sao CPU truy cập RAM thuộc node khác thường tốn chi phí cao hơn RAM cục bộ?
2. Với first-touch, điều gì có thể xảy ra nếu luồng chính khởi tạo toàn bộ mảng trước khi các luồng ở node khác xử lý?
3. CPU affinity và memory binding kiểm soát hai khía cạnh nào khác nhau?
4. Khi nào interleave có thể hữu ích, và vì sao nó không tự bảo đảm mọi lần truy cập đều là cục bộ?
5. Bạn sẽ dùng những công cụ Linux nào để xem topology, affinity và phân bố trang của một tiến trình?
