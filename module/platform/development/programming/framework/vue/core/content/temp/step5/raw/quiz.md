Trong Single-File Component `.vue`, khu vực nào mô tả cây giao diện được render?
A. Đặt cấu trúc giao diện trong thẻ <template>
B. Đặt cấu trúc giao diện trong thẻ <script setup>
C. Đặt cấu trúc giao diện trong thẻ <style scoped>
D. Đặt cấu trúc giao diện trong defineOptions()
Đáp án đúng: A

Trong `<script setup>`, biến và hàm khai báo ở top-level được dùng trong template như thế nào?
A. Phải được return qua hàm setup() thủ công
B. Phải được liệt kê trong defineExpose() trước
C. Được truy cập trực tiếp mà không cần return
D. Phải export riêng thành một module JavaScript
Đáp án đúng: C

Khi dùng `<style scoped>` trong Vue SFC, cơ chế chính giúp giới hạn CSS là gì?
A. Biên dịch selector kèm thuộc tính scope
B. Tạo Shadow DOM riêng cho mọi component
C. Chỉ chèn CSS khi component đang focus
D. Chỉ cho phép selector theo tên class cục bộ
Đáp án đúng: A

Một component Vue 3 cần trả nhiều phần tử ngang cấp ở template; nhận định nào đúng?
A. Template bắt buộc bọc bằng đúng một div
B. Template cho phép nhiều node gốc cùng cấp
C. Template bắt buộc dùng thêm một slot gốc
D. Template chỉ được có đúng một thẻ con trực tiếp
Đáp án đúng: B

Component con nhận `title` từ cha và cần khai báo giao diện props trong `<script setup>`; dùng gì?
A. Dùng defineEmits khai báo các props đầu vào
B. Dùng defineExpose khai báo các props đầu vào
C. Dùng defineSlots khai báo các props đầu vào
D. Dùng defineProps khai báo các props đầu vào
Đáp án đúng: D

Component con muốn đổi tên do cha truyền qua prop `name`; cách giao tiếp nào giữ luồng dữ liệu một chiều?
A. Gán thẳng props.name rồi chờ cha đồng bộ
B. Đổi props.name trong callback onMounted
C. Emit sự kiện để cha cập nhật giá trị prop
D. Dùng delete props.name khi input thay đổi
Đáp án đúng: C

Một prop TypeScript tùy chọn cần có giá trị mặc định khi dùng `defineProps` trong `<script setup>`; API nào phù hợp?
A. Kết hợp defineEmits với defineProps theo kiểu
B. Kết hợp defineExpose với defineProps theo kiểu
C. Kết hợp defineSlots với defineProps theo kiểu
D. Kết hợp withDefaults với defineProps theo kiểu
Đáp án đúng: D

Nút lưu bên trong component con cần báo cho cha biết ID vừa được lưu; khai báo và phát sự kiện bằng gì?
A. Khai báo defineEmits rồi gọi hàm emit
B. Khai báo defineProps rồi gán lại props.id
C. Khai báo defineExpose rồi gọi hàm expose
D. Khai báo provide rồi sửa trực tiếp injection
Đáp án đúng: A

Component con emit sự kiện `saved` nhưng component ông không nhận dù cha có lắng nghe; lý do nào đúng?
A. Custom component events tự lan đến document
B. Custom component events chỉ phát từ DOM element
C. Custom component events luôn đi xuyên mọi slot
D. Custom component events không tự nổi bọt lên ông
Đáp án đúng: D

Trên phần tử button, cú pháp rút gọn nào bind trạng thái `disabled` từ biến reactive?
A. Dùng @disabled="isSaving" trên button
B. Dùng #disabled="isSaving" trên button
C. Dùng :disabled="isSaving" trên button
D. Dùng v-on:disabled="isSaving" trên button
Đáp án đúng: C

Một form đăng ký không được reload trang khi người dùng submit; modifier Vue nào phù hợp?
A. Dùng @submit.prevent trên thẻ form
B. Dùng @submit.stop trên thẻ form
C. Dùng @submit.once trên thẻ form
D. Dùng @submit.self trên thẻ form
Đáp án đúng: A

Một component Input tự viết phải hỗ trợ `v-model` theo hợp đồng mặc định truyền thống; cặp nào đúng?
A. Prop value và event update:value mặc định
B. Prop checked và event update:checked mặc định
C. Prop modelValue và event update:modelValue
D. Prop inputValue và event change mặc định
Đáp án đúng: C

Trong Vue hỗ trợ `defineModel`, mục đích của macro này ở component con là gì?
A. Tạo liên kết model hai chiều cho component
B. Khai báo các sự kiện DOM nổi bọt lên cha
C. Tạo global store dùng chung mọi component
D. Đăng ký lifecycle hook chạy lúc ứng dụng mở
Đáp án đúng: A

Component Card có `<slot>Nội dung mặc định</slot>`; khi nào phần nội dung mặc định được hiển thị?
A. Khi cha truyền một named slot bất kỳ vào Card
B. Khi component con gọi defineEmits sau mount
C. Khi cha không truyền nội dung cho slot đó
D. Khi Card đã render xong ít nhất hai lần
Đáp án đúng: C

Component Layout khai báo slot tên `header`; cha đưa nội dung vào slot đó bằng cú pháp nào?
A. Dùng <template #default> cho phần header
B. Dùng <template v-if:header> trong cha
C. Dùng <template #header> trong component cha
D. Dùng <template :header> cho phần header
Đáp án đúng: C

Một List component muốn cha quyết định cách render mỗi item nhưng dữ liệu item ở phía con; nên dùng gì?
A. Scoped slot truyền item từ con sang cha
B. Named slot không cho phép truyền dữ liệu
C. Provide chỉ truyền item đến mọi component
D. Custom event thay thế nội dung render từng item
Đáp án đúng: A

Component InputWrapper có một phần tử input cần nhận thuộc tính aria-label không khai báo trong props; cơ chế nào hỗ trợ?
A. Chuyển toàn bộ props của cha thành emits
B. Chuyển thuộc tính $attrs xuống input con
C. Đưa thuộc tính aria-label vào computed chung
D. Ghi nhãn vào slot nhưng bỏ thuộc tính input
Đáp án đúng: B

Một giá trị `const count = ref(0)` trong `<script setup>` cần tăng ở JavaScript; biểu thức nào đúng?
A. Dùng count++ trong mã script
B. Dùng count.setValue(1) trong script
C. Dùng count.value++ trong mã script
D. Dùng count.current++ trong script
Đáp án đúng: C

Bạn dùng `reactive({ count: 0 })`; trong JavaScript nên tăng count theo cách nào để được theo dõi?
A. Gán state.value.count++ như với ref
B. Gán state.count++ trên đối tượng reactive
C. Gán state.get('count')++ trên proxy
D. Gán trực tiếp count++ từ biến chưa khai báo
Đáp án đúng: B

Sau `const { count } = reactiveState`, biến count không còn cập nhật khi state đổi; cách giữ liên kết nào phù hợp?
A. Dùng toRefs(reactiveState) trước khi destructure
B. Dùng structuredClone(reactiveState) rồi destructure
C. Dùng JSON.parse(JSON.stringify(reactiveState))
D. Dùng Object.freeze(reactiveState) rồi destructure
Đáp án đúng: A

Giá tiền sau giảm giá chỉ phụ thuộc vào price và discount, không có side effect; nên tính bằng gì?
A. Dùng watch để ghi lại giá vào prop của cha
B. Dùng computed để cache theo reactive dependencies
C. Dùng onUpdated để gán giá sau mọi DOM update
D. Dùng onMounted để cố định giá suốt vòng đời
Đáp án đúng: B

Một `computed(() => total.value * 2)` được gán trực tiếp giá trị mới nhưng không có setter; điều gì đúng?
A. Computed tự ghi ngược vào total khi gán
B. Computed này chỉ đọc và không có setter
C. Computed đổi thành ref thường khi gán giá trị
D. Computed lưu giá mới mà bỏ các dependency
Đáp án đúng: B

Một yêu cầu API chỉ cần chạy khi `userId` thay đổi chứ không phải trong mỗi lần render; công cụ nào phù hợp?
A. Dùng computed có side effect gọi API mới
B. Dùng onUpdated gọi API mỗi lần DOM cập nhật
C. Dùng onMounted gọi API sau mọi lần gõ phím
D. Dùng watch theo dõi ref userId và gọi API
Đáp án đúng: D

Để theo dõi thay đổi `state.count` của đối tượng reactive, nguồn truyền vào watch nào đúng?
A. Truyền state.count trực tiếp làm watch source
B. Truyền String(state.count) làm watch source
C. Truyền () => state.count làm watch source
D. Truyền Boolean(state.count) làm watch source
Đáp án đúng: C

Khi callback cần chạy ngay và tự nhận diện các reactive value đã đọc, nên dùng công cụ nào?
A. Dùng computed nhưng trả về Promise không await
B. Dùng watch với nguồn là một giá trị số tĩnh
C. Dùng watchEffect để tự theo dõi dependency
D. Dùng onMounted để tự theo dõi mọi biến reactive
Đáp án đúng: C

Một watcher phải chạy ngay với giá trị hiện tại của ref thay vì chờ lần thay đổi đầu tiên; cấu hình nào đúng?
A. Đặt flush: 'post' trong watch options
B. Đặt once: true trong watch options
C. Đặt deep: false trong watch options
D. Đặt immediate: true trong watch options
Đáp án đúng: D

Bạn watch `() => state.profile` nhưng cần bắt thay đổi sâu ở `profile.address.city`; tùy chọn nào phù hợp?
A. Bật immediate: false cho watcher của object
B. Bật flush: 'sync' để tự bật deep mode
C. Bật once: true để lắng nghe mọi cấp lồng
D. Bật deep: true cho watcher của object
Đáp án đúng: D

Người dùng gõ nhanh khiến request tìm kiếm cũ trả kết quả sau request mới; callback watcher nên làm gì?
A. Giữ toàn bộ request rồi luôn lấy kết quả đầu
B. Đăng ký cleanup để hủy request tìm kiếm cũ
C. Chỉ dùng computed để thay thế mọi request
D. Chuyển toàn bộ request sang onUpdated của DOM
Đáp án đúng: B

Một watcher cần đọc kích thước DOM sau khi Vue cập nhật theo dữ liệu mới; cấu hình flush nào phù hợp?
A. Dùng flush: 'pre' cho callback watcher
B. Dùng flush: 'sync' để chờ DOM render xong
C. Dùng immediate: true để chờ DOM render xong
D. Dùng flush: 'post' cho callback watcher
Đáp án đúng: D

Sau `isOpen.value = true`, mã cần truy cập DOM mới được Vue render từ trạng thái này; bước nào phù hợp?
A. Await nextTick trước khi truy cập DOM mới
B. Gọi computed để kích hoạt DOM cập nhật ngay
C. Gọi watchEffect rồi truy cập DOM đồng bộ
D. Gọi defineExpose để buộc DOM cập nhật ngay
Đáp án đúng: A

Component muốn đo chiều cao phần tử khi nó đã được gắn vào DOM; lifecycle hook nào phù hợp?
A. Dùng onBeforeMount để đo node đã tồn tại
B. Dùng onMounted để đọc phần tử DOM hiện hữu
C. Dùng onUnmounted để đo node lúc mới xuất hiện
D. Dùng onBeforeUpdate chỉ cho lần mount đầu tiên
Đáp án đúng: B

Component cài setInterval để polling, nhưng rời trang rồi timer vẫn chạy; cần dọn ở đâu?
A. Clear interval trong onMounted ngay lúc tạo
B. Clear interval trong computed khi không đổi
C. Clear interval trong defineProps sau mỗi render
D. Clear interval trong onUnmounted của component
Đáp án đúng: D

Nhiều component đều cần logic theo dõi kích thước cửa sổ; cách tái sử dụng Composition API nào phù hợp?
A. Sao chép watch và event listener vào từng file
B. Tách logic thành composable như useWindowSize
C. Đặt toàn bộ logic vào phần template của component
D. Dùng mixin global để bắt buộc mọi component chạy
Đáp án đúng: B

Mỗi lần gọi `useCounter()` cần có bộ đếm riêng cho component, không chia sẻ qua mọi nơi; đặt ref ở đâu?
A. Tạo ref ở module scope ngoài hàm useCounter
B. Tạo ref trong biến toàn cục trên window
C. Tạo ref trong đối tượng singleton export sẵn
D. Tạo ref bên trong hàm composable useCounter
Đáp án đúng: D

Composable dùng event listener của window khi component mount; cách nào tránh rò rỉ listener khi bỏ component?
A. Gắn lại listener trong onUpdated của mỗi component
B. Gỡ listener bằng onUnmounted trong composable
C. Chỉ tắt hiển thị DOM còn listener giữ nguyên
D. Chuyển listener sang computed không có cleanup
Đáp án đúng: B

Component cha provide một `ref` và con inject đúng key; trạng thái trong con có đặc điểm nào?
A. Giá trị inject luôn thành bản sao số tĩnh riêng
B. Provide tự chuyển ref thành chuỗi khi gửi xuống
C. Con có thể quan sát thay đổi của ref được provide
D. Inject buộc con tự gọi lại mỗi khi cha render
Đáp án đúng: C

Trong `<script setup>`, component cha dùng template ref để gọi hàm do component con công khai; con dùng gì?
A. Dùng defineProps để mở toàn bộ phương thức
B. Dùng defineEmits để mở biến cục bộ của con
C. Dùng defineSlots để mở lifecycle hook của con
D. Dùng defineExpose để mở các phương thức cần gọi
Đáp án đúng: D

Một vùng giao diện bật/tắt liên tục nhưng cần giữ component và trạng thái DOM; nên chọn directive nào?
A. Dùng v-show để đổi CSS display của vùng
B. Dùng v-if để luôn giữ nguyên cây DOM của vùng
C. Dùng v-for để ẩn vùng mỗi khi không cần
D. Dùng v-once để đổi hiển thị sau từng click
Đáp án đúng: A

Danh sách có thể sắp xếp, xóa và thêm hàng; `:key` của `v-for` nên chọn giá trị nào?
A. Dùng chỉ số index hiện tại của mọi item
B. Dùng ID ổn định và duy nhất của từng item
C. Dùng Math.random() cho từng lần render
D. Dùng timestamp hiện tại cho mọi item
Đáp án đúng: B

Một nút nằm trong thẻ cha cũng có handler click; cần ngăn click nút kích hoạt handler cha bằng gì?
A. Dùng @click.stop trên nút bên trong
B. Dùng @click.prevent trên nút bên trong
C. Dùng @click.once trên nút bên trong
D. Dùng @click.self trên nút bên trong
Đáp án đúng: A
