# Dùng bookmark và nút điều hướng để đặt lại lựa chọn

## 1. Mục tiêu của nút Reset trong báo cáo Power BI

Trong báo cáo Power BI, người xem thường thay đổi slicer, chọn một cột trên biểu đồ, drill-down vào một cấp dữ liệu hoặc chuyển trang để tìm câu trả lời. Sau một lúc khám phá, họ có thể không nhớ mình đã bật những bộ lọc nào. Khi đó, một nút **Đặt lại lựa chọn** giúp quay về trạng thái mặc định đã thiết kế và tạo điểm bắt đầu nhất quán cho lần phân tích tiếp theo.

Bookmark lưu trạng thái của báo cáo tại một thời điểm. Kết hợp bookmark với Button, người thiết kế có thể tạo nút Reset bộ lọc, nút mở/đóng panel, nút chuyển chế độ xem và nút điều hướng. Bài này tập trung vào cách cấu hình các trạng thái đó để người xem hiểu nút sẽ làm gì và không vô tình mất lựa chọn đang dùng.

Trong chương **Thiết kế báo cáo Power BI** của module **BUSINESS_INTELLIGENCE**, bài học hướng dẫn:

- Phân biệt bookmark lưu dữ liệu, hiển thị và trang hiện tại.
- Tạo bookmark trạng thái mặc định và gắn vào nút Reset.
- Chọn phạm vi All visuals hoặc Selected visuals.
- Tạo nút đặt lại một slicer, toàn bộ slicer trên trang hoặc trạng thái panel.
- Dùng Page navigator và Bookmark navigator đúng mục đích.
- Xử lý slicer đồng bộ giữa các trang và trạng thái lưu của Power BI Service.
- Kiểm thử bookmark để tránh đặt lại sai bộ lọc hoặc điều hướng ngoài ý muốn.

## 2. Tình huống thực hành

Giả sử báo cáo bán hàng có ba trang:

| Trang | Mục đích | Bộ lọc chính |
|---|---|---|
| Tổng quan | Theo dõi KPI và xu hướng | Kỳ, khu vực, kênh |
| Hiệu suất | Phân tích doanh thu theo vùng/tháng | Kỳ, khu vực, kênh |
| Sản phẩm | Phân tích Category và SKU | Kỳ, Category, khu vực |

Trên trang Tổng quan có các slicer:

- Kỳ báo cáo: mặc định Q1/2026.
- Khu vực: mặc định Tất cả.
- Kênh bán: mặc định Tất cả.

Người xem có thể chọn Region = North, Channel = Online, drill vào tháng 2 và chuyển sang trang Sản phẩm. Khi muốn bắt đầu lại, họ nhấn **Đặt lại lựa chọn** để trở về trạng thái mặc định đã công bố.

### 2.1. Xác định chính xác trạng thái cần khôi phục

Trước khi tạo bookmark, viết rõ trạng thái mặc định:

| Thành phần | Trạng thái mặc định |
|---|---|
| Trang | Tổng quan |
| Kỳ | Q1/2026 |
| Khu vực | Tất cả |
| Kênh bán | Tất cả |
| Drill state | Cấp tổng hợp, không drill sâu |
| Cross-highlight | Không có điểm dữ liệu đang chọn |
| Panel bộ lọc tùy chỉnh | Đóng |

Không gọi một bookmark là Reset all nếu nó chỉ khôi phục một slicer. Tên nút phải mô tả đúng phạm vi tác động.

### 2.2. Phân biệt các hành động

| Hành động | Kết quả |
|---|---|
| Reset filters | Khôi phục các bộ lọc/slicer đã lưu trong bookmark |
| Page navigation | Chuyển sang trang báo cáo khác |
| Bookmark navigation | Chuyển giữa các trạng thái bookmark hoặc chế độ xem |
| Drill-down | Đi sâu vào cấp tiếp theo trong hierarchy của visual |
| Drill-through | Mở trang chi tiết với ngữ cảnh của điểm dữ liệu |
| Back | Quay lại bước điều hướng trước đó trong luồng hỗ trợ |

Page navigator không tự đặt lại slicer. Một nút chuyển trang và một nút Reset là hai hành động riêng, trừ khi thiết kế có chủ ý kết hợp cả hai trong cùng bookmark.

## 3. Chuẩn bị báo cáo trước khi tạo bookmark

Bookmark lưu trạng thái hiện tại, vì vậy cần chuẩn bị trang và các visual trước:

1. Hoàn tất các slicer, filter và visual cần đưa vào trạng thái mặc định.
2. Chốt kỳ mặc định và lựa chọn ban đầu của từng slicer.
3. Xác định trang nào cần nút Reset.
4. Đặt tên visual rõ ràng trong Selection pane.
5. Xác định slicer nào được đồng bộ giữa các trang.
6. Tắt các tương tác không cần thiết để tránh người xem hiểu nhầm.

Mở các cửa sổ cần thiết:

- **View → Bookmarks pane** để tạo và quản lý bookmark.
- **View → Selection pane** để chọn, nhóm và ẩn/hiện visual.
- **View → Sync slicers** để xem slicer nào đang đồng bộ qua các trang.

### 3.1. Đặt tên có quy ước

Tên rõ ràng giúp quản lý khi báo cáo có nhiều bookmark:

| Tên bookmark | Mục đích |
|---|---|
| BM_Reset_Overview | Khôi phục trạng thái mặc định trang Tổng quan |
| BM_Reset_Performance | Khôi phục trạng thái mặc định trang Hiệu suất |
| BM_Reset_Product | Khôi phục trạng thái mặc định trang Sản phẩm |
| BM_FilterPanel_Open | Hiển thị panel bộ lọc |
| BM_FilterPanel_Closed | Ẩn panel bộ lọc |
| BM_View_Revenue | Hiển thị chế độ Doanh thu |
| BM_View_Margin | Hiển thị chế độ Biên lợi nhuận |

Có thể dùng tiền tố BM_ để phân biệt bookmark chức năng với bookmark do người dùng tạo cho các chế độ phân tích.

## 4. Bookmark lưu những gì?

Bookmark trong Power BI có các tùy chọn quan trọng:

| Tùy chọn | Ý nghĩa | Dùng khi |
|---|---|---|
| Data | Lưu trạng thái dữ liệu như slicer, filter, drill state và lựa chọn dữ liệu | Reset bộ lọc hoặc lưu một trạng thái phân tích |
| Display | Lưu trạng thái hiển thị như visual đang hiện/ẩn và một số trạng thái trình bày | Mở/đóng panel hoặc chuyển chế độ xem |
| Current page | Lưu trang hiện tại và có thể điều hướng về trang đó | Bookmark có nhiệm vụ quay về một trang cụ thể |
| All visuals | Áp dụng bookmark cho toàn bộ visual trong phạm vi trang | Reset toàn bộ lựa chọn của trang |
| Selected visuals | Chỉ áp dụng cho các visual đã chọn | Reset một slicer hoặc điều khiển một nhóm visual cụ thể |

Data, Display và Current page là các thành phần trạng thái khác nhau. Không bật tất cả theo thói quen; hãy chọn đúng thành phần mà hành động cần khôi phục.

### 4.1. Ví dụ chọn tùy chọn

| Nhu cầu | Data | Display | Current page | Phạm vi |
|---|---|---|---|---|
| Reset toàn bộ slicer và trạng thái dữ liệu trên trang | Bật | Tắt nếu không đổi hiển thị | Tắt nếu muốn ở lại trang hiện tại | All visuals |
| Reset một slicer | Bật | Tắt | Tắt | Selected visuals |
| Mở/đóng panel lọc tùy chỉnh | Tắt | Bật | Tắt | Selected visuals hoặc nhóm panel |
| Nút về trang Tổng quan kèm trạng thái mặc định | Bật | Theo nhu cầu | Bật | All visuals |
| Chuyển chế độ Revenue/Margin bằng cách ẩn hiện visual | Tắt nếu chỉ đổi hiển thị | Bật | Tắt | Selected visuals |

Một bookmark Reset được tạo trên trang Tổng quan có thể đưa người xem về trang đó nếu Current page được bật. Nếu muốn nút Reset trên trang Hiệu suất chỉ đặt lại bộ lọc và vẫn ở trang Hiệu suất, tắt Current page hoặc tạo bookmark riêng cho trang đó.

## 5. Tạo bookmark trạng thái mặc định

Thực hiện trên trang Tổng quan:

1. Chọn trang Tổng quan.
2. Đặt Date slicer về Q1/2026.
3. Đặt Region và Channel về Tất cả.
4. Đưa các hierarchy về cấp đầu tiên; bỏ chọn điểm dữ liệu đang highlight.
5. Đặt panel bộ lọc tùy chỉnh về trạng thái mặc định.
6. Mở Bookmarks pane.
7. Chọn **Add** để tạo bookmark mới.
8. Đổi tên thành BM_Reset_Overview.
9. Mở menu dấu ba chấm của bookmark và kiểm tra Data, Display, Current page, All visuals.
10. Chọn **Update** sau khi đã xác nhận đúng trạng thái cần lưu.

Với nút Reset chỉ khôi phục dữ liệu trên trang hiện tại, cấu hình thường dùng là:

- Data: bật.
- Display: tắt nếu không cần khôi phục trạng thái ẩn/hiện.
- Current page: tắt nếu không muốn điều hướng về trang Tổng quan từ trang khác.
- Scope: All visuals nếu muốn đặt lại tất cả visual trên trang.

Nếu nút Reset cần quay về trang Tổng quan, bật Current page và kiểm tra trạng thái hiển thị có phù hợp hay không.

### 5.1. Kiểm tra bookmark trước khi gắn nút

Sau khi tạo bookmark:

1. Thay đổi Date, Region và Channel.
2. Drill xuống một cấp trong biểu đồ.
3. Chọn một cột để tạo cross-highlight.
4. Chọn bookmark BM_Reset_Overview trong Bookmarks pane.
5. Xác nhận tất cả thành phần cần khôi phục đều trở về mặc định.
6. Nếu có thành phần không thay đổi, kiểm tra scope và tùy chọn Data/Display/Current page.

Đừng chỉ nhìn tên bookmark rồi giả định nó đã lưu đúng trạng thái. Hãy thử thay đổi trạng thái sau khi lưu và gọi bookmark để xác nhận.

~~~mermaid
flowchart TD
    A["Đặt slicer và visual về mặc định"] --> B["Add bookmark"]
    B --> C["Chọn Data / Display / Current page"]
    C --> D["Chọn All visuals hoặc Selected visuals"]
    D --> E["Update bookmark"]
    E --> F["Thay đổi slicer và drill state"]
    F --> G["Gọi bookmark để kiểm tra"]
    G --> H{"Trạng thái đã đúng?"}
    H -->|"Chưa"| C
    H -->|"Đúng"| I["Gắn bookmark vào Button"]
~~~

## 6. Tạo nút Đặt lại lựa chọn

Sau khi bookmark đã được kiểm tra:

1. Chọn **Insert → Buttons** và thêm nút Blank hoặc nút phù hợp.
2. Đặt nhãn nút là **Đặt lại lựa chọn**.
3. Trong Format button, bật Action.
4. Chọn Type = **Bookmark**.
5. Chọn Bookmark = **BM_Reset_Overview**.
6. Chỉnh kiểu chữ, nền, viền, icon và trạng thái hover/pressed.
7. Đặt nút ở vị trí dễ thấy, gần khu vực slicer hoặc thanh điều hướng.
8. Kiểm tra nút ở chế độ đọc và trên Power BI Service.

Trong Power BI Desktop, thường cần giữ Ctrl khi nhấp nút để kích hoạt action. Trong Power BI Service, người xem nhấp bình thường.

### 6.1. Nhãn nút nên mô tả hành động

| Nhãn | Khi nào phù hợp |
|---|---|
| Đặt lại lựa chọn | Khôi phục trạng thái mặc định của trang |
| Xóa bộ lọc | Xóa các lựa chọn filter/slicer trong phạm vi đã định |
| Về mặc định | Trở về trạng thái mặc định đã công bố |
| Mở bộ lọc | Hiện panel bộ lọc |
| Đóng bộ lọc | Ẩn panel bộ lọc |
| Về Tổng quan | Điều hướng đến trang Tổng quan |

Tránh dùng nhãn chung như “Click here” hoặc “Reset” nếu người dùng chưa biết nút sẽ tác động tới trang nào.

## 7. Reset toàn bộ trang hay chỉ một slicer?

Không phải lúc nào người dùng cũng muốn xóa mọi lựa chọn. Có thể tạo nút riêng để đặt lại một slicer quan trọng, ví dụ chỉ đưa Region về Tất cả nhưng giữ nguyên Date và Channel.

### 7.1. Tạo bookmark reset một slicer

1. Chọn slicer Region trong Selection pane.
2. Đặt Region về Tất cả.
3. Trong Bookmarks pane, Add bookmark mới và đặt tên BM_Reset_Region.
4. Trong menu bookmark, bật Data và chọn Selected visuals.
5. Đảm bảo chỉ slicer Region được chọn khi cập nhật bookmark.
6. Chọn Update.
7. Thêm nút “Đặt lại khu vực”, Action = Bookmark, Bookmark = BM_Reset_Region.

Khi gọi bookmark này, slicer Region trở về Tất cả; Date và Channel vẫn giữ lựa chọn hiện tại. Kiểm tra lại hành vi trên báo cáo thực tế vì scope Selected visuals phụ thuộc đúng các visual được chọn tại thời điểm cập nhật.

### 7.2. Chọn All visuals hay Selected visuals?

| Scope | Ưu điểm | Rủi ro cần kiểm tra |
|---|---|---|
| All visuals | Dễ tạo nút Reset toàn trang, ít bỏ sót slicer | Có thể khôi phục cả drill state và lựa chọn dữ liệu khác trên trang |
| Selected visuals | Kiểm soát phạm vi hẹp, phù hợp reset riêng slicer | Dễ quên chọn một visual hoặc vô tình đưa visual khác vào scope |

Đặt tên bookmark theo đúng phạm vi. Nếu bookmark chỉ reset Region, không đặt tên Reset All. Khi sửa trang và thêm slicer mới, kiểm tra lại bookmark All visuals và Selected visuals để quyết định slicer mới có được đưa vào trạng thái reset hay không.

## 8. Dùng bookmark mở và đóng panel bộ lọc

Một số báo cáo có panel bộ lọc tùy chỉnh để tiết kiệm diện tích. Có thể tạo hai bookmark chỉ lưu Display:

- BM_FilterPanel_Open: panel đang hiện.
- BM_FilterPanel_Closed: panel đang ẩn.

### 8.1. Tạo panel

1. Thêm shape làm nền panel.
2. Đặt các slicer cần thiết lên panel.
3. Mở Selection pane, chọn nền và slicer rồi Group thành FilterPanel.
4. Đặt tên group rõ ràng.
5. Tạo bookmark BM_FilterPanel_Open khi group đang hiện.
6. Ẩn group trong Selection pane, tạo bookmark BM_FilterPanel_Closed.
7. Với cả hai bookmark, tắt Data và Current page; bật Display.
8. Dùng Selected visuals nếu muốn bookmark chỉ điều khiển panel và nút liên quan.

Tạo hai nút:

- Nút Bộ lọc: Action = Bookmark, BM_FilterPanel_Open.
- Nút Đóng: Action = Bookmark, BM_FilterPanel_Closed.

### 8.2. Vì sao phải tắt Data?

Nếu bookmark mở/đóng panel lưu cả Data, khi người dùng thay đổi slicer rồi đóng panel, bookmark có thể khôi phục lựa chọn dữ liệu cũ đã lưu. Tắt Data giúp thao tác chỉ thay đổi trạng thái hiển thị. Sau khi tạo, hãy thay đổi một slicer, đóng panel rồi mở lại để chắc chắn lựa chọn vẫn được giữ.

## 9. Điều hướng trang bằng Page navigator và Button

Page navigator tạo thanh điều hướng dựa trên các trang báo cáo. Khi thêm hoặc đổi tên trang, navigator có thể cập nhật theo cấu trúc trang. Dùng nó khi người xem cần chuyển qua lại giữa các trang chính.

### 9.1. Tạo Page navigator

1. Chọn **Insert → Buttons → Navigator → Page navigator**.
2. Đặt navigator ở đầu hoặc cuối trang.
3. Định dạng trạng thái mặc định, hover và selected.
4. Đổi tên trang để người xem hiểu nội dung, ví dụ Tổng quan, Hiệu suất, Sản phẩm, Chi tiết.
5. Ẩn các trang kỹ thuật hoặc trang tooltip khỏi luồng điều hướng nếu phù hợp.
6. Kiểm tra thứ tự và trạng thái trang đang chọn.

Page navigator chỉ điều hướng trang. Nếu cần khi chuyển trang cũng đưa slicer về mặc định, phải thiết kế hành vi đó riêng bằng bookmark hoặc quy trình trạng thái phù hợp.

### 9.2. Button điều hướng riêng

Với nút tùy chỉnh, chọn Insert → Buttons, bật Action và chọn Type = Page navigation. Chọn Destination là trang đích. Dùng nút riêng khi cần kiểm soát nhãn, icon hoặc luồng đi tiếp.

Không dùng bookmark chỉ để thay thế Page navigator nếu báo cáo có nhiều trang thường xuyên thay đổi. Bookmark phù hợp với trạng thái dữ liệu/hiển thị; Page navigator phù hợp với điều hướng trang.

## 10. Bookmark navigator cho các chế độ xem

Bookmark navigator tự tạo các nút từ một nhóm bookmark. Nó hữu ích khi người xem cần chuyển giữa các chế độ như Doanh thu, Biên lợi nhuận hoặc Theo số lượng.

### 10.1. Tạo nhóm bookmark

1. Trong Bookmarks pane, tạo các bookmark BM_View_Revenue và BM_View_Margin.
2. Thiết lập trạng thái hiển thị tương ứng của các visual hoặc measure cần xem.
3. Nếu chỉ đổi visual hiển thị, tắt Data và bật Display.
4. Chọn menu nhóm và tạo group, ví dụ ViewMode.
5. Đưa các bookmark chế độ vào group.
6. Chọn **Insert → Buttons → Navigator → Bookmark navigator**.
7. Trong Format, chọn group ViewMode làm nguồn.
8. Định dạng trạng thái selected để người xem biết chế độ đang dùng.

Nếu chuyển chế độ cần thay đổi slicer hoặc filter, có thể bật Data nhưng phải kiểm tra rõ lựa chọn nào được lưu. Không để nút chuyển Doanh thu/Lợi nhuận vô tình đưa kỳ báo cáo về một tháng cũ.

### 10.2. Phân biệt Page navigator và Bookmark navigator

| Thành phần | Điều hướng theo | Tình huống |
|---|---|---|
| Page navigator | Các trang trong báo cáo | Tổng quan, Hiệu suất, Sản phẩm |
| Bookmark navigator | Các bookmark trong một nhóm | Doanh thu, Lợi nhuận, Số lượng |
| Button với Bookmark action | Một bookmark cụ thể | Reset, mở/đóng panel |
| Button với Page navigation | Một trang cụ thể | Về Tổng quan, mở Chi tiết |

## 11. Slicer đồng bộ giữa nhiều trang

Sync slicers cho phép cùng một lựa chọn được áp dụng ở nhiều trang. Ví dụ Date slicer trên trang Tổng quan đồng bộ với trang Hiệu suất và Sản phẩm. Khi người xem chọn Q1/2026 ở trang đầu, trang khác cũng nhận cùng kỳ nếu được cấu hình đồng bộ.

### 11.1. Kiểm tra Sync slicers

1. Chọn slicer Date.
2. Mở **View → Sync slicers**.
3. Xác định trang nào có slicer được đồng bộ.
4. Kiểm tra tùy chọn Sync và Visible riêng cho từng trang.
5. Thay đổi Date ở trang Tổng quan và chuyển sang trang khác để xác nhận.

Visible quyết định slicer có hiện trên trang; Sync quyết định lựa chọn có được chia sẻ. Một slicer có thể được đồng bộ nhưng ẩn trên một trang.

### 11.2. Reset với slicer đồng bộ

Nếu một bookmark Reset được lưu trên một trang nhưng slicer đồng bộ xuất hiện ở nhiều trang, hãy kiểm thử lựa chọn sau khi reset rồi chuyển qua các trang còn lại. Không giả định một bookmark cục bộ sẽ khôi phục mọi trạng thái của mọi trang trong tất cả trường hợp.

Với báo cáo có yêu cầu reset toàn bộ trải nghiệm:

- Quyết định slicer nào thực sự phải đồng bộ.
- Tạo và kiểm thử bookmark Reset riêng cho từng trang nếu cần.
- Đảm bảo mỗi trang có trạng thái mặc định nhất quán.
- Ghi rõ nút reset là “Đặt lại trang này” hay “Đặt lại lựa chọn báo cáo”.

Đối với lựa chọn đồng bộ, xác nhận trạng thái sau khi gọi bookmark trên Power BI Desktop và Power BI Service, vì người dùng có thể truy cập báo cáo qua App, bookmark cá nhân hoặc trạng thái lưu riêng.

## 12. Trạng thái mặc định, persistent filters và bookmark cá nhân

Power BI Service có thể lưu lựa chọn bộ lọc của người dùng giữa các lần mở báo cáo. Người dùng cũng có thể tạo personal bookmark để lưu chế độ xem riêng. Vì vậy, trạng thái người dùng nhìn thấy khi mở báo cáo có thể khác trạng thái mặc định do tác giả phát hành.

### 12.1. Phân biệt các loại trạng thái

| Trạng thái | Ai tạo | Phạm vi |
|---|---|---|
| Bookmark của tác giả | Người thiết kế báo cáo | Được phát hành cùng báo cáo |
| Persistent filters | Power BI Service theo lựa chọn người dùng | Có thể lưu bộ lọc người dùng giữa các phiên |
| Personal bookmark | Người dùng báo cáo | Chế độ xem cá nhân |
| Reset to default | Người dùng gọi trong Service | Trở về trạng thái mặc định đã phát hành, theo quyền và cấu hình báo cáo |

Nút Reset do tác giả tạo là một hành động trong báo cáo. Lệnh Reset to default của Power BI Service là chức năng của nền tảng. Hãy hướng dẫn người dùng cách sử dụng cả hai nếu quy trình yêu cầu.

### 12.2. Kiểm thử trạng thái khi mở lại báo cáo

Sau khi publish:

1. Mở báo cáo bằng tài khoản người xem thử nghiệm.
2. Thay đổi slicer và đóng/mở lại báo cáo.
3. Kiểm tra lựa chọn có được giữ theo persistent filters hay không.
4. Nhấn nút Reset của báo cáo.
5. Nếu cần, dùng Reset to default của Service và so sánh kết quả.
6. Kiểm tra personal bookmark có đang được chọn làm chế độ xem ban đầu không.

Không cam kết nút Reset trong báo cáo thay thế mọi cơ chế lưu trạng thái cá nhân của Service. Ghi hướng dẫn ngắn trong phần mô tả báo cáo hoặc trang trợ giúp.

## 13. Thiết kế nút dễ hiểu và dễ sử dụng

Nút điều hướng là thành phần tương tác chính, nên cần có nhãn, trạng thái và vị trí nhất quán.

- Dùng động từ rõ: Đặt lại, Mở, Đóng, Về Tổng quan, Xem chi tiết.
- Đặt nút Reset gần slicer hoặc thanh điều hướng.
- Dùng icon phù hợp nhưng luôn có nhãn hoặc tooltip.
- Tạo trạng thái hover, pressed và disabled dễ nhận biết.
- Giữ kích thước vùng bấm đủ lớn, đặc biệt với mobile.
- Không dùng màu sắc làm tín hiệu duy nhất.
- Dùng Alt text/tooltip mô tả hành động của nút.
- Kiểm tra Tab order để người dùng bàn phím có thể truy cập.

### 13.1. Xác nhận trước khi đặt lại?

Reset lựa chọn thường là hành động có thể đảo ngược bằng cách chọn lại slicer, nên không nhất thiết cần hộp thoại xác nhận. Tuy nhiên, nếu bookmark cũng thay đổi nhiều trạng thái hiển thị hoặc đưa người xem sang trang khác, nhãn phải nói rõ điều đó.

Ví dụ:

- “Đặt lại bộ lọc trang này” — chỉ khôi phục slicer/filter trên trang.
- “Về Tổng quan mặc định” — đặt lại trạng thái và điều hướng về Tổng quan.
- “Đóng bộ lọc” — chỉ ẩn panel, không xóa lựa chọn.

### 13.2. Lưu ý thao tác trong Desktop và Service

Trong Power BI Desktop khi đang chỉnh sửa, người tạo thường dùng Ctrl+click để chạy button action. Trong Reading view/Power BI Service, người xem kích hoạt nút bằng click thông thường. Kiểm thử cả hai môi trường để tránh nhầm nút không hoạt động.

## 14. Ma trận kiểm thử và xử lý lỗi

Kiểm thử bookmark theo trạng thái trước/sau, không chỉ kiểm tra nút có phản hồi khi nhấn.

### 14.1. Ma trận kiểm thử

| Test | Trạng thái trước khi nhấn | Hành động | Kết quả mong đợi |
|---|---|---|---|
| T01 — Reset all | Date = Feb, Region = North, Channel = Online | Nhấn Đặt lại lựa chọn | Date = Q1/2026; Region/Channel = Tất cả |
| T02 — Reset Region | Date = Feb, Region = South, Channel = Online | Nhấn Đặt lại khu vực | Region = Tất cả; Date và Channel giữ nguyên |
| T03 — Drill state | Biểu đồ đang drill tới tháng | Nhấn Reset | Trở về cấp tổng hợp đã lưu nếu Data được bật |
| T04 — Cross-highlight | Một cột đang được chọn | Nhấn Reset | Bỏ lựa chọn nếu bookmark lưu Data cho visual đó |
| T05 — Panel | Panel đang mở, slicer đã thay đổi | Đóng rồi mở panel | Panel ẩn/hiện; slicer giữ nguyên nếu bookmark panel tắt Data |
| T06 — Page navigation | Đang ở trang Sản phẩm | Chọn Page navigator Tổng quan | Chuyển trang theo cấu hình; không tự reset filter nếu không có bookmark reset |
| T07 — Bookmark navigator | Đang ở chế độ Doanh thu | Chọn Biên lợi nhuận | Chế độ visual thay đổi; slicer giữ nguyên nếu bookmark tắt Data |
| T08 — Sync slicer | Date đã chọn trên Tổng quan | Reset và chuyển sang Hiệu suất | Trạng thái Date đúng với thiết kế đồng bộ |
| T09 — Service persistence | Người dùng đã lưu lựa chọn cá nhân | Mở lại, nhấn Reset, thử Reset to default | Phân biệt rõ bookmark tác giả và trạng thái Service |
| T10 — Mobile | Mở báo cáo trên điện thoại | Nhấn Reset và điều hướng | Nút đủ lớn, không bị che, trạng thái khôi phục đúng |
| T11 — Keyboard | Dùng Tab để tới nút | Kích hoạt button | Focus nhìn thấy được và hành động đúng |
| T12 — Update bookmark | Thay đổi trạng thái mặc định có chủ đích | Update bookmark | Nút Reset dùng trạng thái mới đã được kiểm duyệt |

### 14.2. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Nhấn Reset nhưng slicer không đổi | Bookmark tắt Data hoặc scope không chứa slicer | Bật Data; chọn All visuals hoặc đưa slicer vào Selected visuals; Update bookmark. |
| Nhấn Reset bị chuyển sang trang khác | Current page được bật trong bookmark | Tắt Current page nếu muốn ở lại trang hiện tại; hoặc đổi nhãn nút cho đúng. |
| Đóng panel làm slicer trở về cũ | Bookmark panel đã lưu Data | Tắt Data, chỉ lưu Display cho bookmark mở/đóng panel. |
| Một slicer không được reset | Slicer chưa nằm trong Selected visuals hoặc chưa có trong bookmark | Kiểm tra Selection pane và cập nhật scope. |
| Bookmark reset cả drill state ngoài ý muốn | Data lưu trạng thái visual và drill | Quyết định có cần khôi phục drill state; kiểm thử sau khi Update. |
| Page navigator đổi trang nhưng filter còn nguyên | Page navigation không phải reset | Dùng nút Reset riêng hoặc bookmark có chủ đích. |
| Slicer trang khác không đồng bộ | Chưa bật Sync hoặc đang kiểm tra nhầm slicer | Mở Sync slicers và kiểm tra từng trang. |
| Reset trong Service khác Desktop | Persistent filters hoặc personal bookmark | Kiểm tra Reset to default và trạng thái lưu của người dùng. |
| Nút không chạy trong Desktop | Chưa Ctrl+click khi đang edit | Dùng Ctrl+click trong Desktop; thử click thường ở Reading view. |

### 14.3. Quy trình cập nhật bookmark an toàn

Khi thay đổi trang hoặc thêm slicer:

1. Ghi lại trạng thái mặc định mới đã được chủ sở hữu báo cáo duyệt.
2. Đặt các slicer và visual về trạng thái đó.
3. Mở Bookmarks pane và chọn đúng bookmark.
4. Kiểm tra Data, Display, Current page và scope.
5. Chọn Update.
6. Thử một trạng thái khác rồi gọi bookmark.
7. Chạy lại các test liên quan, nhất là reset slicer, panel và sync slicer.

Không cập nhật bookmark khi trang đang ở trạng thái phân tích tạm thời. Một lần Update nhầm có thể biến lựa chọn cá nhân thành trạng thái mặc định cho mọi người.

## 15. Bài tập thực hành và checklist

### 15.1. Bài tập

Bạn có báo cáo bán hàng với ba trang Tổng quan, Hiệu suất và Sản phẩm. Trang Tổng quan có slicer Date, Region và Channel. Date được đồng bộ với hai trang còn lại; Region chỉ hiển thị trên Tổng quan và Hiệu suất; Category chỉ có trên trang Sản phẩm.

**Yêu cầu:**

1. Xác định trạng thái mặc định cho từng trang.
2. Tạo bookmark BM_Reset_Overview để khôi phục Date, Region, Channel và drill state.
3. Tạo bookmark BM_Reset_Region chỉ đặt Region về Tất cả, giữ nguyên Date và Channel.
4. Tạo hai bookmark mở/đóng panel bộ lọc, không làm thay đổi slicer.
5. Tạo Page navigator cho ba trang.
6. Tạo Bookmark navigator cho chế độ Doanh thu và Biên lợi nhuận.
7. Quyết định bookmark nào bật Data, Display, Current page và All/Selected visuals.
8. Viết test để xác nhận Date slicer đồng bộ sau khi reset.
9. Giải thích sự khác nhau giữa nút Reset và Reset to default trong Power BI Service.
10. Thực hiện kiểm thử trên Desktop, Service và Mobile layout.

### Đáp án gợi ý

| Thành phần | Cấu hình gợi ý |
|---|---|
| BM_Reset_Overview | Data bật; Display theo yêu cầu; Current page tùy nút có quay về Tổng quan hay không; All visuals trên trang Tổng quan |
| BM_Reset_Region | Data bật; Display tắt; Current page tắt; Selected visuals chỉ gồm Region slicer |
| BM_FilterPanel_Open/Closed | Data tắt; Display bật; Current page tắt; scope gồm group panel và nút liên quan |
| Page navigator | Điều hướng trang; không tự reset slicer |
| Bookmark navigator | Chọn group bookmark chế độ Doanh thu/Biên lợi nhuận |
| Date đồng bộ | Kiểm tra Sync slicers trên cả ba trang sau khi gọi reset |
| Reset to default | Dùng chức năng của Power BI Service để trở về trạng thái mặc định đã publish; khác bookmark Reset do tác giả gắn vào nút |

### 15.2. Checklist trước khi phát hành

- [ ] Đã xác định chính xác trạng thái mặc định của từng trang.
- [ ] Tên bookmark mô tả đúng phạm vi và mục đích.
- [ ] Đã chọn Data, Display và Current page theo đúng hành động.
- [ ] Đã xác định scope All visuals hay Selected visuals.
- [ ] Nút Reset có nhãn rõ và gắn đúng bookmark.
- [ ] Reset riêng một slicer không làm mất các lựa chọn khác.
- [ ] Bookmark panel chỉ đổi hiển thị, không vô tình khôi phục dữ liệu.
- [ ] Page navigator và Bookmark navigator được dùng đúng mục đích.
- [ ] Slicer đồng bộ được kiểm tra trên tất cả trang liên quan.
- [ ] Đã kiểm tra persistent filters, personal bookmarks và Reset to default trong Service.
- [ ] Nút hoạt động trên Desktop, Reading view, Service và Mobile layout.
- [ ] Đã kiểm tra Tab order, Alt text, tooltip và trạng thái hover/pressed.
- [ ] Đã thử thay đổi slicer/drill state rồi gọi bookmark để xác nhận.
- [ ] Bookmark được Update sau khi trạng thái mặc định thay đổi có kiểm duyệt.

Bookmark lưu trạng thái; Button gọi bookmark; Page navigator chuyển trang; Bookmark navigator chuyển giữa các chế độ xem. Muốn tạo nút Reset đáng tin cậy, hãy xác định trước trạng thái cần khôi phục, chọn đúng Data/Display/Current page và scope, rồi kiểm thử sau khi thay đổi slicer, drill state và lựa chọn visual. Với slicer đồng bộ và Power BI Service, cần kiểm tra thêm trạng thái giữa các trang, persistent filters và personal bookmarks để người dùng luôn hiểu nút đang đặt lại phần nào của báo cáo.
