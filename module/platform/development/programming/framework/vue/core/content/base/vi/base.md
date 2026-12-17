# Vue Core — Xây dựng Component và Composition API

Vue Core tập trung vào cách xây dựng giao diện web theo hướng component bằng Single-File Component (`.vue`) và Composition API trong Vue 3. Thay vì tách rời mã đánh dấu, logic xử lý và kiểu dáng một cách rời rạc, mỗi tệp `.vue` đóng gói `<template>`, `<script setup>` và `<style>` thành một đơn vị độc lập, dễ đọc và dễ bảo trì. Tư duy cốt lõi của module xoay quanh hệ thống phản ứng (reactivity), luồng dữ liệu một chiều giữa các component và khả năng tách biệt logic trạng thái khỏi giao diện.

Trong phạm vi học phần này, người học đi từ cấu trúc tệp `.vue`, cú pháp template và các directive thiết yếu đến việc khai báo trạng thái với `ref`, `reactive` cùng giá trị dẫn xuất `computed`. Tiếp theo, module giải quyết bài toán tổ chức hệ thống component thông qua giao tiếp `props` và `emit`, tùy biến bố cục linh hoạt bằng `slot`, kiểm soát vòng đời và tác vụ phụ với `lifecycle hooks`, `watch`/`watchEffect`, cũng như tái sử dụng logic trạng thái giữa nhiều component qua `composable`.

Module phù hợp với lập trình viên đã có nền tảng HTML, CSS và JavaScript (ES6+) muốn làm chủ tư duy phát triển ứng dụng bằng Vue hiện đại. Sau khi hoàn thành, bạn có thể tự thiết kế cấu trúc component rõ ràng, quản lý trạng thái và tác vụ bất đồng bộ có kiểm soát, đồng thời xây dựng các hàm composable gọn nhẹ để dùng lại xuyên suốt dự án thực tế.
